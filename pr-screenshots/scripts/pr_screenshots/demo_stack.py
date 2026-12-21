"""Start and stop an isolated demo stack declared by the repo profile."""

import json
import os
import shutil
import time
from pathlib import Path

from pr_screenshots.commands import Commands
from pr_screenshots.http_check import HttpCheck
from pr_screenshots.node_modules import NodeModules
from pr_screenshots.placeholders import Placeholders
from pr_screenshots.port_picker import PortPicker
from pr_screenshots.process_group import ProcessGroup
from pr_screenshots.profile import Profile
from pr_screenshots.sqlite_prepare import SqlitePrepare
from pr_screenshots.state_writer import StateWriter


class DemoStack:
    def __init__(self, profile: Profile, code_root: Path, name: str) -> None:
        self.profile = profile
        self.code_root = code_root.resolve()
        self.feature_root = profile.root.resolve()
        self.name = name
        self.spec = profile.section("stack")
        self.dir = Path(self.spec.get("demo_root") or "/tmp/pr-screenshots") / name
        self.meta_path = self.dir / "stack.json"
        self.commands = Commands(self.code_root, self.feature_root)
        self.http = HttpCheck()
        self.processes = ProcessGroup()

    def up(self, ports: dict, flags: list) -> dict:
        if self._healthy():
            meta = self._read_meta()
            print(f"reusing demo stack {self.name}")
            self._print_exports(meta)
            return meta
        self.down()
        self._guard()
        self._reset()
        values = self._base_values(ports)
        self._prepare(values)
        if (self.spec.get("seed") or {}).get("when") == "before_start":
            self._seed(values, flags)
        return self._launch(values, flags)

    def down(self) -> None:
        if not self.meta_path.exists():
            return
        meta = self._read_meta()
        for pid in meta.get("pids") or []:
            self.processes.stop(pid)
        self.meta_path.unlink(missing_ok=True)
        print(f"stopped demo stack {self.name}")

    def env(self) -> None:
        self._print_exports(self._read_meta())

    def _launch(self, values: dict, flags: list) -> dict:
        for step in self.spec.get("before_start") or []:
            self.commands.run(step, values)
        pids = []
        for service in self.spec.get("services") or []:
            pids.append(self._start(service, values))
        meta = self._meta(values, pids)
        self.meta_path.write_text(json.dumps(meta, indent=2) + "\n", encoding="utf-8")
        try:
            self._wait_ready(values)
            if (self.spec.get("seed") or {}).get("when") != "before_start":
                self._seed(values, flags)
            elif flags:
                for flag in flags:
                    self._apply_flag(flag, values)
            self._write_state(values)
        except BaseException:
            self.down()
            raise
        self._write_env(meta)
        self._print_exports(meta)
        return meta

    def _base_values(self, ports: dict) -> dict:
        chosen = self._ports(ports)
        values = {
            "code_root": str(self.code_root),
            "feature_root": str(self.feature_root),
            "demo_dir": str(self.dir),
            "state": str(self.dir / "state.json"),
            "home": str(self.dir / "home"),
            "db": str(self.dir / (self.spec.get("db_name") or "demo.db")),
        }
        values.update({f"{key}_port": str(port) for key, port in chosen.items()})
        if "api" in chosen:
            values["api_url"] = f"http://127.0.0.1:{chosen['api']}"
        if "web" in chosen:
            values["web_url"] = f"http://127.0.0.1:{chosen['web']}"
        if "api_url" not in values and "web_url" in values:
            values["api_url"] = values["web_url"]
        if self.spec.get("db"):
            values["db"] = Placeholders().expand(str(self.spec["db"]), values)
        values["email"] = self._email()
        return values

    def _email(self) -> str:
        auth = self.profile.section("auth")
        env_name = auth.get("email_env")
        if env_name and os.environ.get(str(env_name)):
            return os.environ[str(env_name)]
        return str(auth.get("email_default") or "")

    def _ports(self, requested: dict) -> dict:
        declared = self.spec.get("ports") or {}
        picker = PortPicker()
        chosen = {}
        for key, start in declared.items():
            chosen[key] = int(requested.get(key) or 0) or picker.free(int(start))
        return chosen

    def _prepare(self, values: dict) -> None:
        for step in self.spec.get("prepare") or []:
            self._prepare_step(step, values)

    def _prepare_step(self, step: dict, values: dict) -> None:
        if step.get("node_modules"):
            web = self.code_root / str(step["node_modules"])
            NodeModules().ensure(web, step)
            return
        unless = step.get("unless")
        if unless and (self.code_root / str(unless)).exists():
            return
        self.commands.run(step, values)

    def _start(self, service: dict, values: dict) -> int:
        command = self.commands.argv(service.get("command") or [], values)
        cwd = self.commands.cwd(service.get("cwd") or ".", values)
        env = self.commands.env(service.get("env") or {}, values)
        log = self.dir / f"{service.get('name') or 'service'}.log"
        print(f"starting {service.get('name')}: {' '.join(command)}")
        return self.processes.start(command, cwd, env, log)

    def _wait_ready(self, values: dict) -> None:
        timeout = float(self.spec.get("ready_timeout") or 90)
        deadline = time.time() + timeout
        urls = self._health_urls(values)
        while time.time() < deadline:
            if all(self.http.ok(url) for url in urls):
                return
            time.sleep(0.4)
        self._fail_logs("demo stack did not become ready")

    def _health_urls(self, values: dict) -> list:
        urls = []
        for service in self.spec.get("services") or []:
            health = service.get("health")
            if health:
                urls.append(Placeholders().expand(str(health), values))
        if not urls:
            raise SystemExit("stack.services need health URLs")
        return urls

    def _seed(self, values: dict, flags: list) -> None:
        seed = self.spec.get("seed")
        if seed:
            self.commands.run(seed, values)
        for flag in flags:
            self._apply_flag(flag, values)
        for item in self.spec.get("after_seed") or []:
            self._prepare_action(item, values)

    def _apply_flag(self, flag: str, values: dict) -> None:
        declared = (self.spec.get("flags") or {}).get(flag)
        if not declared:
            raise SystemExit(f"profile has no stack flag {flag}")
        for item in declared.get("after_seed") or []:
            self._prepare_action(item, values)

    def _prepare_action(self, item: dict, values: dict) -> None:
        if item.get("sqlite"):
            SqlitePrepare().apply(item["sqlite"], values, self.dir)
            return
        self.commands.run(item, values)

    def _write_state(self, values: dict) -> None:
        spec = self.spec.get("state") or {}
        if not spec:
            return
        StateWriter().write(Path(values["state"]), spec, values)

    def _meta(self, values: dict, pids: list) -> dict:
        meta = dict(values)
        meta["name"] = self.name
        meta["root"] = str(self.code_root)
        meta["pids"] = pids
        meta["exports"] = self._exports(values)
        return meta

    def _exports(self, values: dict) -> dict:
        declared = self.spec.get("exports") or {}
        return {
            str(key): Placeholders().expand(str(value), values)
            for key, value in declared.items()
        }

    def _write_env(self, meta: dict) -> None:
        lines = [f"export {key}={value}" for key, value in meta["exports"].items()]
        (self.dir / "env.sh").write_text("\n".join(lines) + "\n", encoding="utf-8")

    def _print_exports(self, meta: dict) -> None:
        for key, value in (meta.get("exports") or {}).items():
            print(f"{key}={value}")
        print(f"source {self.dir / 'env.sh'}")

    def _healthy(self) -> bool:
        if not self.meta_path.exists():
            return False
        meta = self._read_meta()
        if meta.get("root") != str(self.code_root):
            return False
        urls = self._health_urls(meta)
        return all(self.http.ok(url) for url in urls)

    def _read_meta(self) -> dict:
        if not self.meta_path.exists():
            raise SystemExit(f"no demo stack named {self.name}; run demo up first")
        return json.loads(self.meta_path.read_text(encoding="utf-8"))

    def _reset(self) -> None:
        if self.dir.exists():
            shutil.rmtree(self.dir)
        self.dir.mkdir(parents=True, exist_ok=True)
        for name in self.spec.get("mkdir") or []:
            (self.dir / str(name)).mkdir(parents=True, exist_ok=True)

    def _guard(self) -> None:
        refuse = self.spec.get("refuse_home")
        if not refuse:
            return
        home = (self.dir / "home").resolve()
        banned = (Path.home() / str(refuse)).resolve()
        if home == banned:
            raise SystemExit(f"refusing to use {banned} as a demo home")

    def _fail_logs(self, message: str) -> None:
        for path in sorted(self.dir.glob("*.log")):
            print(f"--- {path} ---")
            print(path.read_text(encoding="utf-8")[-2000:])
        raise SystemExit(message)
