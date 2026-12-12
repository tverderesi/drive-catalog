from io import BytesIO
import unittest

from app.ui.generated_posters import generated_poster


class GeneratedPosterTests(unittest.TestCase):
    def test_deterministic_locally_generated_cover(self):
        data = generated_poster("show:fixture a")
        if data is None:
            self.skipTest("Pillow is optional in source installations")
        from PIL import Image
        generated_poster.cache_clear()
        self.assertEqual(data, generated_poster("show:fixture a"))
        self.assertNotEqual(data, generated_poster("show:fixture b"))
        with Image.open(BytesIO(data)) as image:
            self.assertEqual(image.size, (122, 168))
            self.assertEqual(image.mode, "RGBA")
            self.assertFalse(image.getexif())
            self.assertLess(len(data), 100_000)
