"""Start and stop a demo process in its own session."""

import os
import signal
import subprocess
import time
from pathlib import Path


class ProcessGroup:
    def start(self, command: list, cwd: Path, env: dict, log_path: Path) -> int:
        log_path.parent.mkdir(parents=True, exist_ok=True)
        handle = open(log_path, "w", encoding="utf-8")
        proc = subprocess.Popen(
            command,
            cwd=cwd,
            env=env,
            stdout=handle,
            stderr=subprocess.STDOUT,
            start_new_session=True,
        )
        handle.close()
        return proc.pid

    def stop(self, pid: object) -> None:
        if not isinstance(pid, int):
            return
        self._signal(pid, signal.SIGTERM)
        if self._exited(pid):
            return
        self._signal(pid, signal.SIGKILL)

    def _signal(self, pid: int, sig: int) -> None:
        try:
            os.killpg(pid, sig)
        except ProcessLookupError:
            return

    def _exited(self, pid: int) -> bool:
        for _ in range(20):
            try:
                os.killpg(pid, 0)
            except ProcessLookupError:
                return True
            time.sleep(0.1)
        return False
