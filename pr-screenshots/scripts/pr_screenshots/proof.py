"""Before/after Proof capture using isolated demo stacks."""

import os
import subprocess
import sys
from pathlib import Path

from pr_screenshots.demo_stack import DemoStack
from pr_screenshots.profile import Profile


class ProofRun:
    def __init__(self, profile: Profile, args, cli: Path) -> None:
        self.profile = profile
        self.args = args
        self.cli = cli
        self.repo = profile.root
        self.out = Path(args.out).resolve()
        self.before_dir = Path("/tmp/pr-screenshots-before") / self.repo.name
        self.stacks = []

    def run(self) -> None:
        self.out.mkdir(parents=True, exist_ok=True)
        before = DemoStack(self.profile, self._before_root(), f"{self.repo.name}-proof-before")
        after = DemoStack(self.profile, self.repo, f"{self.repo.name}-proof-after")
        self.stacks = [before, after]
        try:
            self._capture_pair(before, after)
            self._write_manifest()
            if self.args.attach:
                self._attach()
        finally:
            if not self.args.keep:
                self._teardown()

    def _capture_pair(self, before: DemoStack, after: DemoStack) -> None:
        before_meta = before.up({}, self._flags(self.args.before_shots or self.args.shots))
        after_meta = after.up({}, self._flags(self.args.shots))
        shots = self.args.before_shots or self.args.shots
        self._capture("before", before_meta, shots, self.args.before_steps)
        self._capture("after", after_meta, self.args.shots, self.args.steps)

    def _flags(self, shots: str) -> list:
        names = {item.strip() for item in shots.split(",") if item.strip()}
        flags = []
        for name in names:
            flag = self.profile.shot(name).get("stack_flag")
            if flag:
                flags.append(str(flag))
        return flags

    def _capture(self, label: str, meta: dict, shots: str, steps: list) -> None:
        for layout in self._layouts():
            env = os.environ.copy()
            env.update(meta.get("exports") or {})
            env["AGENT_BROWSER_SESSION"] = f"proof-{label}-{layout}-{os.getpid()}"
            command = self._command(label, shots, steps, layout)
            print(" ".join(command))
            subprocess.check_call(command, cwd=self.repo, env=env)

    def _command(self, label: str, shots: str, steps: list, layout: str) -> list:
        command = [
            sys.executable,
            str(self.cli),
            "--root",
            str(self.repo),
            "capture",
            str(self.out),
            "--shots",
            shots,
            "--themes",
            *self._themes(),
            "--label",
            label,
            "--locale",
            self.args.locale,
            "--layout",
            layout,
        ]
        for extra in self.args.extra:
            command.extend(["--extra", extra])
        for kind, value in steps:
            command.extend([f"--{kind}", value])
        if getattr(self.args, "crop", ""):
            command.extend(["--crop", self.args.crop])
        return command

    def _themes(self) -> list:
        raw = self.args.themes.replace(",", " ")
        themes = [item for item in raw.split() if item]
        if themes:
            return themes
        declared = self.profile.section("theme").get("default") or ["light"]
        if isinstance(declared, str):
            return [declared]
        return [str(declared[0])]

    def _layouts(self) -> list:
        raw = self.args.layouts
        if not raw:
            declared = self.profile.section("capture").get("proof_layouts") or ["desktop"]
            return [str(item) for item in declared]
        layouts = [item for item in raw.replace(",", " ").split() if item]
        if not layouts:
            raise SystemExit("--layouts needs desktop, tablet, and/or mobile")
        return layouts

    def _write_manifest(self) -> None:
        lines = []
        for path in sorted(self.out.glob("*.png")):
            lines.append(f"{path}#{self._caption(path.name)}")
        manifest = self.out / "manifest.txt"
        manifest.write_text("\n".join(lines) + ("\n" if lines else ""), encoding="utf-8")
        print(f"wrote {manifest}")

    def _caption(self, name: str) -> str:
        stem = name[:-4] if name.endswith(".png") else name
        label = ""
        rest = stem
        if stem.startswith("before-") or stem.startswith("after-"):
            label, rest = stem.split("-", 1)
        pretty = rest.replace("-", " ")
        if label:
            return f"{label.capitalize()} — {pretty}"
        return pretty

    def _attach(self) -> None:
        manifest = self.out / "manifest.txt"
        subprocess.check_call(
            [
                sys.executable,
                str(self.cli),
                "attach",
                self.args.attach,
                "--manifest",
                str(manifest),
            ],
            cwd=self.repo,
        )

    def _teardown(self) -> None:
        for stack in self.stacks:
            stack.down()
        self._remove_before()

    def _before_root(self) -> Path:
        sha = self._before_sha()
        head = self._git(["rev-parse", "HEAD"])
        if sha == head:
            return self.repo
        self._ensure_before(sha)
        return self.before_dir

    def _before_sha(self) -> str:
        if self.args.before:
            return self._git(["rev-parse", self.args.before])
        try:
            return self._git(["merge-base", "HEAD", "origin/main"])
        except subprocess.CalledProcessError:
            return self._git(["rev-parse", "origin/main"])

    def _ensure_before(self, sha: str) -> None:
        if self.before_dir.exists():
            current = subprocess.check_output(
                ["git", "-C", str(self.before_dir), "rev-parse", "HEAD"],
                text=True,
            ).strip()
            if current == sha:
                return
            self._remove_before()
        self.before_dir.parent.mkdir(parents=True, exist_ok=True)
        subprocess.check_call(
            ["git", "-C", str(self.repo), "worktree", "add", "--detach", str(self.before_dir), sha]
        )

    def _remove_before(self) -> None:
        if not self.before_dir.exists():
            return
        subprocess.call(
            ["git", "-C", str(self.repo), "worktree", "remove", "--force", str(self.before_dir)]
        )

    def _git(self, args: list) -> str:
        return subprocess.check_output(["git", "-C", str(self.repo), *args], text=True).strip()
