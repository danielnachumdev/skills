"""Crop aliases, pixel boxes, and PNG round-trips."""

import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1] / "scripts"
sys.path.insert(0, str(ROOT))

from pr_screenshots.crop import Crop
from pr_screenshots.crop_spec import CropSpec
from pr_screenshots.png_image import PngImage


def _solid(width: int, height: int) -> PngImage:
    row = bytes([20, 40, 60] * width)
    return PngImage(width, height, 2, [row for _ in range(height)])


class CropSpecTests(unittest.TestCase):
    def test_top_half_uses_the_upper_rows(self) -> None:
        self.assertEqual(CropSpec.parse("top").box(100, 80), (0, 0, 100, 40))
        self.assertEqual(CropSpec.parse("top-half").box(100, 80), (0, 0, 100, 40))

    def test_bottom_half_keeps_the_lower_rows(self) -> None:
        self.assertEqual(CropSpec.parse("bottom").box(100, 81), (0, 41, 100, 40))

    def test_pixel_box_and_percent_box(self) -> None:
        self.assertEqual(CropSpec.parse("10,20,30,40").box(100, 80), (10, 20, 30, 40))
        self.assertEqual(CropSpec.parse("0,50%,100%,50%").box(100, 80), (0, 40, 100, 40))

    def test_pad_clamps_to_the_image(self) -> None:
        self.assertEqual(CropSpec.parse("0,0,10,10", pad=8).box(40, 40), (0, 0, 18, 18))

    def test_unknown_region_fails(self) -> None:
        with self.assertRaises(SystemExit):
            CropSpec.parse("sidebar")


class CropFileTests(unittest.TestCase):
    def setUp(self) -> None:
        self.tmp = tempfile.TemporaryDirectory()
        self.path = Path(self.tmp.name) / "shot.png"
        _solid(40, 20).save(self.path)

    def tearDown(self) -> None:
        self.tmp.cleanup()

    def test_in_place_crop_rewrites_the_png(self) -> None:
        Crop().run([str(self.path)], "top", 0, "")
        image = PngImage.load(self.path)
        self.assertEqual((image.width, image.height), (40, 10))
        self.assertEqual(image.rows[0][:3], bytes([20, 40, 60]))

    def test_out_keeps_the_source_image(self) -> None:
        dest = Path(self.tmp.name) / "top.png"
        Crop().run([str(self.path)], "0,10,40,10", 0, str(dest))
        self.assertEqual(PngImage.load(self.path).height, 20)
        self.assertEqual(PngImage.load(dest).height, 10)


if __name__ == "__main__":
    unittest.main()
