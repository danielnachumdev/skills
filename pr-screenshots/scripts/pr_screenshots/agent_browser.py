"""Gateway around the agent-browser CLI."""

import os
import shutil
import subprocess
from pathlib import Path


class AgentBrowser:
    def __init__(self, session: str) -> None:
        self._ensure()
        self.session = session
        self.base = ["agent-browser"]
        if session:
            self.base.extend(["--session", session])

    def run(self, args: list, check: bool = True) -> str:
        proc = self._invoke(args)
        if check and proc.returncode != 0:
            detail = (proc.stderr or proc.stdout or "").strip()
            raise SystemExit(f"agent-browser {' '.join(args)} failed: {detail}")
        return proc.stdout

    def ok(self, args: list) -> bool:
        return self._invoke(args).returncode == 0

    def _invoke(self, args: list):
        return subprocess.run(
            self.base + args,
            text=True,
            capture_output=True,
            check=False,
        )

    def eval(self, script: str) -> str:
        return self.run(["eval", script], check=False)

    def truthy(self, script: str) -> bool:
        return "true" in self.eval(script)

    def _ensure(self) -> None:
        self._runtime_dir()
        current = shutil.which("agent-browser") or ""
        if current and not current.startswith("/mnt/c/") and shutil.which("node"):
            return
        for binary in sorted(Path.home().glob(".nvm/versions/node/v*/bin")):
            browser = binary / "agent-browser"
            node = binary / "node"
            if browser.exists() and node.exists():
                os.environ["PATH"] = f"{binary}:{os.environ.get('PATH', '')}"
                return
        raise SystemExit(
            "agent-browser not found. Install the Linux binary "
            "(npm i -g agent-browser && agent-browser install)."
        )

    def _runtime_dir(self) -> None:
        current = os.environ.get("XDG_RUNTIME_DIR") or ""
        if current and os.path.isdir(current) and os.access(current, os.W_OK):
            return
        fallback = "/tmp/pr-screenshots-ab-runtime"
        os.makedirs(fallback, exist_ok=True)
        os.environ["XDG_RUNTIME_DIR"] = fallback
