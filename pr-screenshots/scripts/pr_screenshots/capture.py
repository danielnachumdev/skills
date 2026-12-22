"""Capture selected SPA shots from a profile and a running local UI."""

import os
import time
from pathlib import Path

from pr_screenshots.agent_browser import AgentBrowser
from pr_screenshots.crop import Crop
from pr_screenshots.http_check import HttpCheck
from pr_screenshots.profile import Profile
from pr_screenshots.sqlite_prepare import SqlitePrepare
from pr_screenshots.state_writer import StateWriter
from pr_screenshots.urls import Urls


class Capture:
    def __init__(self, profile: Profile, args) -> None:
        self.profile = profile
        self.args = args
        self.capture = profile.section("capture")
        self.theme = profile.section("theme")
        self.auth = profile.section("auth")
        self.urls = Urls(profile.data, args.web_url, args.api_url)
        self.values = self._values()
        self.browser = None
        self.out = Path(args.out).resolve()

    def run(self) -> None:
        self._locale()
        self._health()
        self.out.mkdir(parents=True, exist_ok=True)
        session = os.environ.get("AGENT_BROWSER_SESSION") or ""
        self.browser = AgentBrowser(session)
        self._viewport()
        shots = self._selected()
        self._guard_alone(shots)
        self._prepare_shots(shots)
        logged_out = [name for name in shots if self._logged_out(name)]
        signed_in = [name for name in shots if name not in logged_out]
        for name in logged_out:
            self._capture_logged_out(name)
        if signed_in:
            self._sign_in()
            self._capture_signed_in(signed_in)
        print("\n".join(sorted(path.name for path in self.out.glob("*.png"))))

    def _locale(self) -> None:
        allowed = self.theme.get("locales") or []
        locale = self.args.locale or "en"
        if allowed and locale not in allowed:
            raise SystemExit(f"unknown locale {locale}")

    def _health(self) -> None:
        hint = "Start the demo stack with the pr-screenshots skill (`demo up`)."
        for url in self.urls.health_urls():
            HttpCheck().require(url, hint)

    def _viewport(self) -> None:
        width, height = self._viewport_size()
        self.browser.run(["set", "viewport", str(width), str(height)])

    def _viewport_size(self) -> tuple:
        if self.args.viewport:
            parts = self.args.viewport.split()
            if len(parts) != 2:
                raise SystemExit("--viewport needs WIDTH HEIGHT")
            return int(parts[0]), int(parts[1])
        layouts = self.capture.get("layouts") or {}
        layout = self.args.layout or "desktop"
        size = layouts.get(layout) or self.capture.get("viewport") or [1440, 900]
        return int(size[0]), int(size[1])

    def _selected(self) -> list:
        raw = self.args.shots or os.environ.get(str(self.capture.get("shots_env") or ""))
        if not raw:
            raise SystemExit("pass --shots name,name and capture only the surfaces this PR changes")
        names = [item.strip() for item in raw.replace(" ", ",").split(",") if item.strip()]
        for extra in self.args.extra:
            self._add_extra(extra)
        for name in names:
            if name not in self.profile.shots() and name not in self._extras():
                self.profile.shot(name)
        return names

    def _add_extra(self, extra: str) -> None:
        name, _, path = extra.partition(":")
        if not name or not path or name == extra:
            raise SystemExit(f"invalid --extra {extra} (want name:/path)")
        self.profile.data.setdefault("shots", {})[name] = {"path": path}

    def _extras(self) -> set:
        return set()

    def _logged_out(self, name: str) -> bool:
        return self.profile.shot(name).get("auth") == "logged_out"

    def _guard_alone(self, shots: list) -> None:
        for name in shots:
            if self.profile.shot(name).get("alone") and len(shots) > 1:
                raise SystemExit(f"capture {name} on its own")

    def _prepare_shots(self, shots: list) -> None:
        demo_dir = self._demo_dir()
        for name in shots:
            for item in self.profile.shot(name).get("prepare") or []:
                if item.get("sqlite"):
                    SqlitePrepare().apply(item["sqlite"], self.values, demo_dir)

    def _demo_dir(self) -> Path:
        state = Path(self.values.get("state") or "")
        if state.is_file():
            return state.parent
        return Path(self.profile.section("stack").get("demo_root") or "/tmp/pr-screenshots")

    def _capture_logged_out(self, name: str) -> None:
        spec = self.profile.shot(name)
        path = self.profile.shot_path(name, self.values)
        themes = self._themes() if spec.get("themes") == "each" else [""]
        for theme in themes:
            self._clear_session()
            self._apply_guest(theme)
            self.browser.run(["open", self.urls.web_url(path)])
            self._wait()
            label = f"{name}-{theme}" if theme else name
            self._shot(label, path, spec)

    def _capture_signed_in(self, names: list) -> None:
        for theme in self._themes():
            self._set_theme(theme)
            for name in names:
                spec = self.profile.shot(name)
                path = self.profile.shot_path(name, self.values)
                self.browser.run(["open", self.urls.web_url(path)])
                self._apply_guest(theme)
                self._apply_storage()
                self._wait()
                self._run_steps(spec.get("steps") or [])
                self._run_steps(self.args.steps)
                self._shot(f"{name}-{theme}", path, spec)
        self._set_theme(self._themes()[0])

    def _sign_in(self) -> None:
        if (self.auth.get("mode") or "none") == "none":
            return
        path = str(self.auth.get("login_path") or "/")
        self.browser.run(["open", self.urls.web_url(path)])
        self._apply_guest(self._themes()[0])
        self.browser.run(["open", self.urls.web_url(path)])
        self._wait()
        password = str(self.auth.get("password_selector") or "input[type=password]")
        if not self.browser.truthy(f"!!document.querySelector({password!r})"):
            return
        email = self._credential("email")
        secret = self._credential("password")
        self.browser.run(["fill", str(self.auth.get("email_selector") or "input[type=email]"), email])
        self.browser.run(["fill", password, secret])
        self.browser.run(["click", str(self.auth.get("submit_selector") or "button[type=submit]")])
        self._wait_login(password, email)

    def _wait_login(self, password: str, email: str) -> None:
        for _ in range(20):
            if not self.browser.truthy(f"!!document.querySelector({password!r})"):
                return
            time.sleep(0.25)
        self.browser.run(["snapshot", "-i"], check=False)
        raise SystemExit(f"login did not leave the password form for {email}")

    def _credential(self, kind: str) -> str:
        env_name = self.auth.get(f"{kind}_env")
        if env_name and os.environ.get(str(env_name)):
            return os.environ[str(env_name)]
        return str(self.auth.get(f"{kind}_default") or "")

    def _themes(self) -> list:
        raw = self.args.themes or self._default_themes()
        if isinstance(raw, str):
            raw = [raw]
        raw = " ".join(str(item) for item in raw).replace(",", " ").split()
        allowed = self.theme.get("allowed") or []
        themes = [str(item) for item in raw]
        if allowed:
            bad = [item for item in themes if item not in allowed]
            if bad:
                raise SystemExit(f"unknown theme {bad[0]}")
        return themes

    def _default_themes(self) -> list:
        declared = self.theme.get("default") or ["light"]
        if isinstance(declared, str):
            return [declared]
        return [str(declared[0])]

    def _set_theme(self, theme: str) -> None:
        self._apply_guest(theme)
        prefs = self.theme.get("preferences") or {}
        if prefs.get("path"):
            self.browser.eval(self._preferences_js(theme, prefs))
        time.sleep(0.4)

    def _preferences_js(self, theme: str, prefs: dict) -> str:
        path = prefs["path"]
        theme_key = prefs.get("theme_field") or "theme"
        locale_key = prefs.get("locale_field") or "locale"
        locale = self.args.locale or "en"
        return (
            "fetch(%r, {method: %r, credentials: 'include', "
            "headers: {'Content-Type': 'application/json'}, "
            "body: JSON.stringify({%r: %r, %r: %r})}).catch(() => {})"
            % (path, prefs.get("method") or "PATCH", theme_key, theme, locale_key, locale)
        )

    def _apply_guest(self, theme: str) -> None:
        locale = self.args.locale or "en"
        lines = []
        if theme and self.theme.get("storage_key"):
            lines.append(f"localStorage.setItem({self.theme['storage_key']!r}, {theme!r});")
        if self.theme.get("locale_key"):
            lines.append(f"localStorage.setItem({self.theme['locale_key']!r}, {locale!r});")
        if theme and self.theme.get("dataset"):
            lines.append(f"document.documentElement.dataset.theme = {theme!r};")
        if theme and self.theme.get("color_scheme"):
            lines.append(f"document.documentElement.style.colorScheme = {theme!r};")
        if lines:
            self.browser.eval("".join(lines))

    def _apply_storage(self) -> None:
        mapping = self.capture.get("storage_from_state") or {}
        for key, state_key in mapping.items():
            value = self.values.get(state_key)
            if value:
                self.browser.eval(f"localStorage.setItem({key!r}, {str(value)!r});")

    def _clear_session(self) -> None:
        self.browser.eval(
            "document.cookie.split(';').forEach(c=>{const n=c.split('=')[0].trim();"
            "document.cookie=n+'=;path=/;max-age=0'})"
        )
        self.browser.eval("localStorage.clear();sessionStorage.clear()")

    def _wait(self) -> None:
        self.browser.run(["wait", "--load", "domcontentloaded"], check=False)
        ready = self.capture.get("ready_js") or (
            "document.readyState !== 'loading' && !!document.body && "
            "document.body.innerText.trim().length > 0"
        )
        attempts = int(self.capture.get("ready_attempts") or 24)
        for _ in range(attempts):
            if self.browser.truthy(ready):
                self.browser.eval("window.scrollTo(0, 0)")
                return
            time.sleep(0.25)
        raise SystemExit("page did not become ready")

    def _run_steps(self, steps: list) -> None:
        for step in steps:
            self._run_step(step)
            time.sleep(0.3)

    def _run_step(self, step) -> None:
        if isinstance(step, tuple):
            kind, value = step
            step = {kind: value}
        if "click" in step:
            self._click(str(step["click"]))
            return
        if "click_any" in step:
            self._click_any(step["click_any"], required=True)
            return
        if "click_any_optional" in step:
            self._click_any(step["click_any_optional"], required=False)
            return
        if "fill" in step:
            self._fill_dialog(str(step["fill"]))
            return
        if "fill_any" in step:
            self._fill_any(step["fill_any"])
            return
        raise SystemExit(f"unknown capture step: {step}")

    def _click(self, text: str) -> None:
        if self._clicked(text):
            return
        raise SystemExit(f"could not click: {text}")

    def _clicked(self, text: str) -> bool:
        if self.browser.ok(["find", "role", "button", "click", "--name", text]):
            return True
        return self.browser.ok(["find", "text", text, "click"])

    def _click_any(self, labels: list, required: bool) -> None:
        for label in labels:
            if self._clicked(str(label)):
                return
        if required:
            raise SystemExit(f"could not click any of: {labels}")

    def _fill_dialog(self, text: str) -> None:
        selectors = ["[role=dialog] input, [role=dialog] textarea", "input[type=text], textarea"]
        for selector in selectors:
            if self.browser.ok(["fill", selector, text]):
                return
        raise SystemExit("could not fill a field")

    def _fill_any(self, spec: dict) -> None:
        text = str(spec.get("text") or "")
        for label in spec.get("labels") or []:
            if self.browser.ok(["find", "role", "textbox", "fill", text, "--name", str(label)]):
                return
        raise SystemExit(f"could not fill any of: {spec.get('labels')}")

    def _shot(self, name: str, path: str, spec: dict) -> None:
        self._hide()
        self._scroll_hash(path)
        dest = self.out / self._filename(name)
        mode = spec.get("capture") or self._default_capture(path)
        args = ["screenshot", str(dest)] if mode == "viewport" else ["screenshot", "--full", str(dest)]
        self.browser.run(args)
        Crop().apply_text(dest, getattr(self.args, "crop", "") or "")
        print(f"wrote {dest}")

    def _default_capture(self, path: str) -> str:
        if "#" in path and (self.capture.get("hash_capture") or "viewport") == "viewport":
            return "viewport"
        return "full"

    def _filename(self, name: str) -> str:
        label = self.args.label
        layout = self.args.layout or "desktop"
        suffix = "" if layout == "desktop" else f"-{layout}"
        stem = f"{label}-{name}" if label else name
        return f"{stem}{suffix}.png"

    def _hide(self) -> None:
        for selector in self.capture.get("hide_selectors") or []:
            self.browser.eval(
                f"document.querySelectorAll({selector!r}).forEach((el) => {{ el.style.display = 'none'; }})"
            )
        script = self.capture.get("before_shot_js")
        if script:
            self.browser.eval(str(script))

    def _scroll_hash(self, path: str) -> None:
        if "#" not in path:
            self.browser.eval("window.scrollTo(0, 0)")
            return
        target = path.split("#", 1)[1]
        self.browser.eval(
            f"document.getElementById({target!r})?.scrollIntoView({{block:'start'}})"
        )
        time.sleep(0.2)

    def _values(self) -> dict:
        values = {}
        state_path = self._state_path()
        values.update(StateWriter().read(state_path))
        values["state"] = str(state_path)
        values["email"] = self._credential("email") if self.auth else ""
        db = values.get("db_path") or values.get("db") or os.environ.get(str(self.capture.get("db_env") or ""))
        if db:
            values["db"] = db
        for key, env_name in (self.capture.get("value_envs") or {}).items():
            if os.environ.get(str(env_name)):
                values[key] = os.environ[str(env_name)]
        return values

    def _state_path(self) -> Path:
        if self.args.state:
            return Path(self.args.state)
        env_name = self.capture.get("state_env")
        if env_name and os.environ.get(str(env_name)):
            return Path(os.environ[str(env_name)])
        default = self.capture.get("state_default") or ""
        return Path(str(default)) if default else Path("/tmp/pr-screenshots/state.json")
