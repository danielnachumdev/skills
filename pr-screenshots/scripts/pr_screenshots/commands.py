"""Resolve profile commands against the code checkout, then the feature checkout."""

import os
import subprocess
from pathlib import Path

from pr_screenshots.placeholders import Placeholders


class Commands:
    def __init__(self, code_root: Path, feature_root: Path) -> None:
        self.code_root = code_root
        self.feature_root = feature_root
        self.placeholders = Placeholders()

    def run(self, step: dict, values: dict) -> None:
        command = self.argv(step.get("command") or [], values)
        cwd = self.cwd(step.get("cwd") or ".", values)
        env = self.env(step.get("env") or {}, values)
        print(" ".join(command))
        subprocess.check_call(command, cwd=cwd, env=env)

    def argv(self, command: list, values: dict) -> list:
        resolved = []
        for token in command:
            expanded = self.placeholders.expand(str(token), values)
            resolved.append(self._path(expanded))
        if not resolved:
            raise SystemExit("profile command is empty")
        return resolved

    def env(self, extra: dict, values: dict) -> dict:
        env = os.environ.copy()
        for key, value in extra.items():
            env[str(key)] = self.placeholders.expand(str(value), values)
        return env

    def cwd(self, raw: str, values: dict) -> Path:
        expanded = self.placeholders.expand(raw, values)
        path = Path(expanded)
        if path.is_absolute():
            return path
        code = self.code_root / path
        if code.is_dir():
            return code
        return self.feature_root / path

    def _path(self, token: str) -> str:
        if "/" not in token and not token.endswith(".py"):
            return token
        path = Path(token)
        if path.is_absolute():
            return token
        code = self.code_root / token
        if code.exists():
            return str(code)
        feature = self.feature_root / token
        if feature.exists():
            return str(feature)
        return token
