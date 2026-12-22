"""Load, crop, and save 8-bit non-interlaced PNG screenshots."""

import struct
import zlib
from pathlib import Path

_SIGNATURE = b"\x89PNG\r\n\x1a\n"
_CHANNELS = {0: 1, 2: 3, 4: 2, 6: 4}


class PngImage:
    def __init__(self, width: int, height: int, color: int, rows: list) -> None:
        self.width = width
        self.height = height
        self.color = color
        self.rows = rows

    @classmethod
    def load(cls, path: Path) -> "PngImage":
        data = path.read_bytes()
        if not data.startswith(_SIGNATURE):
            raise SystemExit(f"not a PNG: {path}")
        header, payload = cls._chunks(data)
        width, height, bit, color, _comp, _filt, interlace = header
        cls._supported(path, bit, color, interlace)
        rows = cls._rows(zlib.decompress(payload), width, height, _CHANNELS[color])
        return cls(width, height, color, rows)

    def crop(self, x: int, y: int, width: int, height: int) -> "PngImage":
        bpp = _CHANNELS[self.color]
        rows = []
        for row in self.rows[y : y + height]:
            start = x * bpp
            rows.append(row[start : start + width * bpp])
        return PngImage(width, height, self.color, rows)

    def save(self, path: Path) -> None:
        raw = b"".join(b"\x00" + row for row in self.rows)
        body = self._chunk(b"IHDR", struct.pack(">IIBBBBB", self.width, self.height, 8, self.color, 0, 0, 0))
        body += self._chunk(b"IDAT", zlib.compress(raw, 9))
        body += self._chunk(b"IEND", b"")
        path.write_bytes(_SIGNATURE + body)

    @staticmethod
    def _supported(path: Path, bit: int, color: int, interlace: int) -> None:
        if bit != 8 or color not in _CHANNELS or interlace != 0:
            raise SystemExit(f"unsupported PNG for crop: {path}")

    @classmethod
    def _chunks(cls, data: bytes) -> tuple:
        offset = 8
        header = None
        payload = bytearray()
        while offset + 8 <= len(data):
            length = struct.unpack(">I", data[offset : offset + 4])[0]
            kind = data[offset + 4 : offset + 8]
            start = offset + 8
            chunk = data[start : start + length]
            offset = start + length + 4
            if kind == b"IHDR":
                header = struct.unpack(">IIBBBBB", chunk)
            elif kind == b"IDAT":
                payload.extend(chunk)
            elif kind == b"IEND":
                break
        if header is None or not payload:
            raise SystemExit("PNG is missing image data")
        return header, bytes(payload)

    @classmethod
    def _rows(cls, raw: bytes, width: int, height: int, bpp: int) -> list:
        stride = width * bpp
        rows = []
        previous = bytes(stride)
        offset = 0
        for _ in range(height):
            kind = raw[offset]
            filtered = raw[offset + 1 : offset + 1 + stride]
            offset += 1 + stride
            row = cls._unfilter(kind, filtered, previous, bpp)
            rows.append(row)
            previous = row
        return rows

    @classmethod
    def _unfilter(cls, kind: int, filtered: bytes, previous: bytes, bpp: int) -> bytes:
        out = bytearray(len(filtered))
        for index, value in enumerate(filtered):
            left = out[index - bpp] if index >= bpp else 0
            up = previous[index]
            up_left = previous[index - bpp] if index >= bpp else 0
            out[index] = (value + cls._predict(kind, left, up, up_left)) & 255
        return bytes(out)

    @staticmethod
    def _predict(kind: int, left: int, up: int, up_left: int) -> int:
        if kind == 0:
            return 0
        if kind == 1:
            return left
        if kind == 2:
            return up
        if kind == 3:
            return (left + up) // 2
        if kind == 4:
            return PngImage._paeth(left, up, up_left)
        raise SystemExit(f"unsupported PNG filter {kind}")

    @staticmethod
    def _paeth(left: int, up: int, up_left: int) -> int:
        estimate = left + up - up_left
        distances = (abs(estimate - left), abs(estimate - up), abs(estimate - up_left))
        if distances[0] <= distances[1] and distances[0] <= distances[2]:
            return left
        if distances[1] <= distances[2]:
            return up
        return up_left

    @staticmethod
    def _chunk(kind: bytes, payload: bytes) -> bytes:
        crc = zlib.crc32(kind + payload) & 0xFFFFFFFF
        return struct.pack(">I", len(payload)) + kind + payload + struct.pack(">I", crc)
