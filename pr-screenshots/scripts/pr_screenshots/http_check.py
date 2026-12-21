"""Loopback HTTP readiness checks for demo stacks and capture."""

import json
import urllib.error
import urllib.request


class HttpCheck:
    def ok(self, url: str) -> bool:
        try:
            with urllib.request.urlopen(url, timeout=2) as resp:
                return 200 <= resp.status < 400
        except (urllib.error.URLError, TimeoutError, ValueError):
            return False

    def json(self, url: str) -> dict:
        with urllib.request.urlopen(url, timeout=5) as resp:
            payload = json.loads(resp.read().decode("utf-8"))
        if not isinstance(payload, dict):
            raise SystemExit(f"expected a JSON object from {url}")
        return payload

    def require(self, url: str, hint: str) -> None:
        if not self.ok(url):
            raise SystemExit(f"not reachable at {url}. {hint}")
