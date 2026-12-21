"""Write demo state JSON, including values looked up from a local API."""

import json
from pathlib import Path

from pr_screenshots.http_check import HttpCheck
from pr_screenshots.placeholders import Placeholders


class StateWriter:
    def write(self, path: Path, spec: dict, values: dict) -> dict:
        payload = {}
        for key, value in (spec.get("static") or {}).items():
            payload[key] = Placeholders().expand(str(value), values)
        for key, lookup in (spec.get("lookup") or {}).items():
            payload[key] = self._lookup(lookup, values)
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(json.dumps(payload, indent=2) + "\n", encoding="utf-8")
        return payload

    def read(self, path: Path) -> dict:
        if not path.is_file():
            return {}
        payload = json.loads(path.read_text(encoding="utf-8"))
        return payload if isinstance(payload, dict) else {}

    def _lookup(self, lookup: dict, values: dict) -> str:
        url = Placeholders().expand(str(lookup["url"]), values)
        payload = HttpCheck().json(url)
        rows = payload.get(lookup.get("list") or "") or []
        suffix = str(lookup.get("name_suffix") or "")
        field = str(lookup.get("field") or "id")
        name_field = str(lookup.get("name_field") or "name")
        for row in rows:
            name = str(row.get(name_field) or "")
            if name == suffix or name.endswith(suffix):
                return str(row.get(field) or "")
        raise SystemExit(f"no {suffix} row in {url}")
