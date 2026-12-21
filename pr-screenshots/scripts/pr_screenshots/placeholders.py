"""Expand `{name}` placeholders without treating CSS or JS braces as fields."""

import re

_TOKEN = re.compile(r"\{([A-Za-z_][A-Za-z0-9_]*)\}")


class Placeholders:
    def expand(self, text: str, values: dict) -> str:
        return _TOKEN.sub(lambda match: self._value(match.group(1), values), text)

    def missing(self, text: str, values: dict) -> list:
        absent = []
        for name in _TOKEN.findall(text):
            if name not in values or values[name] in (None, ""):
                absent.append(name)
        return absent

    def _value(self, name: str, values: dict) -> str:
        if name not in values or values[name] is None:
            raise SystemExit(f"missing placeholder {{{name}}}")
        return str(values[name])
