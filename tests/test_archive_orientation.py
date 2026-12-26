"""History PNGs should preserve the displayed orientation without keeping metadata."""
import tempfile
import unittest
from io import BytesIO
from pathlib import Path
from zipfile import ZipFile
from PIL import Image, PngImagePlugin
from generation_recipes import make_recipe
from session_results import Result, export_history

Transpose = getattr(Image, "Transpose", Image)  # Pillow 9.0 uses module constants.
TRANSPOSE = {
    2: Transpose.FLIP_LEFT_RIGHT, 3: Transpose.ROTATE_180,
    4: Transpose.FLIP_TOP_BOTTOM, 5: Transpose.TRANSPOSE,
    6: Transpose.ROTATE_270, 7: Transpose.TRANSVERSE,
    8: Transpose.ROTATE_90,
}

def export_one(image, path=None):
    recipe = make_recipe(0, 0, 1, 7, "512*768", " ", "prompt")
    def cache(source):
        if isinstance(source, str):
            return path
        return source.read_bytes()
    with ZipFile(BytesIO(export_history([Result(image, "caption", recipe)], cache))) as archive:
        with Image.open(BytesIO(archive.read("view-001.png"))) as saved:
            return saved.copy(), saved.info.copy()

class ArchiveOrientationTests(unittest.TestCase):
    def test_all_orientations_in_memory_png_and_cached_jpeg(self):
        for orientation in range(1, 9):
            for fmt in ("PNG", "JPEG"):
                with self.subTest(orientation=orientation, format=fmt), tempfile.TemporaryDirectory() as tmp:
                    image = Image.new("RGB", (9, 5))
                    image.putdata([(x * 19, y * 41, (x + 2 * y) * 11) for y in range(5) for x in range(9)])
                    exif = image.getexif()
                    exif[274] = orientation
                    exif[270] = "private marker"
                    path = Path(tmp) / ("image." + fmt.lower())
                    image.save(path, format=fmt, exif=exif.tobytes())
                    with Image.open(path) as source:
                        want = source.transpose(TRANSPOSE[orientation]) if orientation in TRANSPOSE else source.copy()
                        old_bytes = source.tobytes()
                        for value in (source, "https://example.invalid/result"):
                            result, info = export_one(value, path)
                            self.assertEqual(result.size, want.size)
                            self.assertEqual(result.tobytes(), want.tobytes())
                            self.assertNotIn("exif", info)
                        self.assertEqual(source.tobytes(), old_bytes)
                        self.assertEqual(source.getexif()[274], orientation)

    def test_malformed_exif_still_exports_pixels_and_omits_metadata(self):
        image = Image.new("RGBA", (3, 2), (1, 2, 3, 4))
        image.info["exif"] = b"private"
        result, info = export_one(image)
        self.assertEqual(result.mode, "RGBA")
        self.assertEqual(result.tobytes(), image.tobytes())
        self.assertNotIn("exif", info)
        self.assertEqual(image.info["exif"], b"private")

    def test_truncated_tiff_header_does_not_break_history(self):
        image = Image.new("RGBA", (3, 2), (1, 2, 3, 4))
        image.info["exif"] = b"Exif\x00\x00II*\x00"
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "truncated.png"
            image.save(path, exif=image.info["exif"])
            for value in (image, "https://example.invalid/result"):
                with self.subTest(cached=isinstance(value, str)):
                    result, info = export_one(value, path)
                    self.assertEqual(result.tobytes(), image.tobytes())
                    self.assertNotIn("exif", info)

    def test_bad_raw_exif_profile_does_not_break_history(self):
        image = Image.new("RGB", (3, 2), "blue")
        profile = PngImagePlugin.PngInfo()
        profile.add_text("Raw profile type exif", "\nexif\n       1\ngg\n")
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "malformed.png"
            image.save(path, pnginfo=profile)
            result, info = export_one("https://example.invalid/result", path)
            self.assertEqual(result.tobytes(), image.tobytes())
            self.assertNotIn("Raw profile type exif", info)
