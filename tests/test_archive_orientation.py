"""History PNGs should preserve the displayed orientation without keeping metadata."""
import tempfile
import unittest
from io import BytesIO
from pathlib import Path
from zipfile import ZipFile
from PIL import Image
from generation_recipes import make_recipe
from session_results import Result, export_history

TRANSPOSE = {
    2: Image.Transpose.FLIP_LEFT_RIGHT, 3: Image.Transpose.ROTATE_180,
    4: Image.Transpose.FLIP_TOP_BOTTOM, 5: Image.Transpose.TRANSPOSE,
    6: Image.Transpose.ROTATE_270, 7: Image.Transpose.TRANSVERSE,
    8: Image.Transpose.ROTATE_90,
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
