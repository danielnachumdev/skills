"""Load and validate a repo-local pr-screenshots YAML profile."""

from pathlib import Path

import yaml

from pr_screenshots.placeholders import Placeholders

_NAMES = ("pr-screenshots.yaml", "scripts/pr-screenshots.yaml")


class Profile:
    def __init__(self, path: Path, data: dict) -> None:
        self.path = path
        self.root = path.parent if path.name == "pr-screenshots.yaml" else path.parent.parent
        self.data = data
        self._check()

    @classmethod
    def load(cls, root: Path, explicit: str) -> "Profile":
        path = Path(explicit).resolve() if explicit else cls._find(root)
        raw = yaml.safe_load(path.read_text(encoding="utf-8"))
        if not isinstance(raw, dict):
            raise SystemExit(f"profile must be a mapping: {path}")
        profile = cls(path, raw)
        profile.root = root.resolve()
        return profile

    def section(self, name: str) -> dict:
        value = self.data.get(name) or {}
        if not isinstance(value, dict):
            raise SystemExit(f"profile.{name} must be a mapping")
        return value

    def shots(self) -> dict:
        shots = self.data.get("shots") or {}
        if not isinstance(shots, dict) or not shots:
            raise SystemExit("profile.shots must be a non-empty mapping")
        return shots

    def shot(self, name: str) -> dict:
        shots = self.shots()
        if name not in shots:
            known = ", ".join(sorted(shots))
            raise SystemExit(f"unknown shot: {name}\nBuilt-ins: {known}")
        spec = dict(shots[name] or {})
        alias = spec.get("alias")
        if alias:
            if alias not in shots:
                raise SystemExit(f"shot {name} aliases missing shot {alias}")
            base = dict(shots[alias] or {})
            base.update({key: value for key, value in spec.items() if key != "alias"})
            spec = base
        spec["name"] = name
        return spec

    def shot_path(self, name: str, values: dict) -> str:
        spec = self.shot(name)
        path = spec.get("path")
        if not path:
            raise SystemExit(f"shot {name} has no path")
        missing = Placeholders().missing(path, values)
        if missing:
            need = ", ".join(missing)
            raise SystemExit(f"shot {name} needs {need}")
        return Placeholders().expand(path, values)

    def catalog_lines(self, values: dict) -> list:
        lines = ["name              path"]
        for name in self.shots():
            spec = self.shot(name)
            path = spec.get("path") or ""
            if path and not Placeholders().missing(path, values):
                path = Placeholders().expand(path, values)
            note = spec.get("note") or ""
            lines.append(f"{name:<18}{path}  {note}".rstrip())
        return lines

    @staticmethod
    def _find(root: Path) -> Path:
        for name in _NAMES:
            candidate = root / name
            if candidate.is_file():
                return candidate
        raise SystemExit(
            "no pr-screenshots.yaml in the repo root or scripts/. "
            "Add a profile and run capa install."
        )

    def _check(self) -> None:
        if not self.data.get("name"):
            raise SystemExit(f"{self.path} needs a name")
        self.shots()
        for name, spec in self.shots().items():
            if spec is None:
                continue
            if not isinstance(spec, dict):
                raise SystemExit(f"shot {name} must be a mapping")
            if not spec.get("alias") and not spec.get("path"):
                raise SystemExit(f"shot {name} needs path or alias")
