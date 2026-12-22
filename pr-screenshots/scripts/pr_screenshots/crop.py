"""Crop captured Proof PNGs after the demo stack is down."""

from pathlib import Path

from pr_screenshots.crop_spec import CropSpec
from pr_screenshots.png_image import PngImage


class Crop:
    def run(self, images: list, spec_text: str, pad: int, out: str) -> None:
        if out and len(images) != 1:
            raise SystemExit("--out needs exactly one image")
        spec = CropSpec.parse(spec_text, pad)
        for image in images:
            self.apply(Path(image), spec, Path(out) if out else None)

    def apply(self, path: Path, spec: CropSpec, out: Path | None = None) -> Path:
        if not path.is_file():
            raise SystemExit(f"missing image: {path}")
        image = PngImage.load(path)
        x, y, width, height = spec.box(image.width, image.height)
        cropped = image.crop(x, y, width, height)
        dest = out or path
        dest.parent.mkdir(parents=True, exist_ok=True)
        cropped.save(dest)
        print(f"cropped {path} -> {dest} {width}x{height} at {x},{y}")
        return dest

    def apply_text(self, path: Path, spec_text: str) -> None:
        if not spec_text:
            return
        self.apply(path, CropSpec.parse(spec_text))
