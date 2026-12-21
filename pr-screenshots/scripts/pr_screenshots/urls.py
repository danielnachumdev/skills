"""Resolve web and API URLs from CLI flags, env, and the profile."""

import os


class Urls:
    def __init__(self, profile_data: dict, web: str, api: str) -> None:
        spec = profile_data.get("urls") or {}
        self.web = self._pick(web, spec.get("web_env"), spec.get("web_default"))
        self.api = self._pick(api, spec.get("api_env"), spec.get("api_default")) or self.web
        self.web_health = str(spec.get("web_health") or "/")
        self.api_health = str(spec.get("api_health") or "")

    def web_url(self, path: str) -> str:
        return self.web.rstrip("/") + path

    def health_urls(self) -> list:
        urls = [self.web_url(self.web_health)]
        if self.api_health:
            urls.append(self.api.rstrip("/") + self.api_health)
        return urls

    def _pick(self, explicit: str, env_name: object, default: object) -> str:
        if explicit:
            return explicit.rstrip("/")
        if env_name and os.environ.get(str(env_name)):
            return os.environ[str(env_name)].rstrip("/")
        return str(default or "").rstrip("/")
