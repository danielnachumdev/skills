"""Resolve a crop alias or pixel box against an image size."""

_REGIONS = {
    "top": "top",
    "top-half": "top",
    "bottom": "bottom",
    "bottom-half": "bottom",
    "left": "left",
    "left-half": "left",
    "right": "right",
    "right-half": "right",
    "center": "center",
    "top-third": "top-third",
    "middle": "middle",
    "bottom-third": "bottom-third",
}


class CropSpec:
    def __init__(self, kind: str, value: str, pad: int = 0) -> None:
        self.kind = kind
        self.value = value
        self.pad = pad

    @classmethod
    def parse(cls, text: str, pad: int = 0) -> "CropSpec":
        spec = (text or "").strip()
        if not spec:
            raise SystemExit("crop needs --region or --box")
        if "," in spec:
            return cls("box", spec, pad)
        if spec not in _REGIONS:
            known = ", ".join(sorted(_REGIONS))
            raise SystemExit(f"unknown crop region {spec}. Use one of: {known}")
        return cls("region", _REGIONS[spec], pad)

    @classmethod
    def region_names(cls) -> list:
        return sorted(_REGIONS)

    def box(self, width: int, height: int) -> tuple:
        if self.kind == "region":
            x, y, w, h = self._region(width, height)
        else:
            x, y, w, h = self._pixels(width, height)
        return self._clamp(x - self.pad, y - self.pad, w + 2 * self.pad, h + 2 * self.pad, width, height)

    def _region(self, width: int, height: int) -> tuple:
        half_w = width // 2
        half_h = height // 2
        third_h = height // 3
        regions = {
            "top": (0, 0, width, half_h),
            "bottom": (0, height - half_h, width, half_h),
            "left": (0, 0, half_w, height),
            "right": (width - half_w, 0, half_w, height),
            "center": (width // 4, height // 4, half_w, half_h),
            "top-third": (0, 0, width, third_h),
            "middle": (0, third_h, width, third_h),
            "bottom-third": (0, height - third_h, width, third_h),
        }
        return regions[self.value]

    def _pixels(self, width: int, height: int) -> tuple:
        parts = [part.strip() for part in self.value.split(",")]
        if len(parts) != 4:
            raise SystemExit("crop box needs x,y,w,h")
        x = self._axis(parts[0], width)
        y = self._axis(parts[1], height)
        w = self._axis(parts[2], width)
        h = self._axis(parts[3], height)
        return x, y, w, h

    @staticmethod
    def _axis(token: str, size: int) -> int:
        if token.endswith("%"):
            return int(round(float(token[:-1]) * size / 100))
        return int(token)

    @staticmethod
    def _clamp(x: int, y: int, w: int, h: int, width: int, height: int) -> tuple:
        left = max(0, x)
        top = max(0, y)
        right = min(width, x + w)
        bottom = min(height, y + h)
        if right <= left or bottom <= top:
            raise SystemExit("crop box is empty")
        return left, top, right - left, bottom - top
