from pathlib import Path
from tempfile import TemporaryDirectory
import unittest

from PIL import Image
from pixel_parity import compare


class PixelParityTests(unittest.TestCase):
    def test_identical_pixels_ignore_encoding_metadata(self):
        with TemporaryDirectory() as root:
            a, b = (Path(root) / name for name in ("tk.png", "tauri.png"))
            Image.new("RGB", (3, 3), "white").save(a)
            Image.new("RGBA", (3, 3), "white").save(b, compress_level=0)
            self.assertTrue(compare(a, b)["match"])

    def test_one_rgb_or_alpha_change_fails_and_reports_exact_location(self):
        with TemporaryDirectory() as root:
            a, b, diff = (Path(root) / name for name in ("tk.png", "tauri.png", "diff.png"))
            im = Image.new("RGBA", (3, 2), "white")
            im.save(a)
            im.putpixel((1, 0), (255, 255, 254, 255))
            im.putpixel((2, 1), (255, 255, 255, 254))
            im.save(b)
            result = compare(a, b, diff)
            self.assertFalse(result["match"])
            self.assertEqual(result["different_pixels"], 2)
            self.assertEqual(result["bounds"], (1, 0, 3, 2))
            self.assertTrue(diff.exists())

    def test_dimension_mismatch_fails_without_resizing(self):
        with TemporaryDirectory() as root:
            a, b = (Path(root) / name for name in ("tk.png", "tauri.png"))
            Image.new("RGB", (3, 3), "white").save(a)
            Image.new("RGB", (4, 3), "white").save(b)
            self.assertEqual(compare(a, b)["reason"], "size_mismatch")
