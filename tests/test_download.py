import tempfile
import unittest
from http.client import HTTPResponse
from io import BytesIO
from pathlib import Path
from unittest.mock import Mock, patch

import core


class DownloadTests(unittest.TestCase):
    def test_failed_download_leaves_no_empty_or_partial_file(self):
        with tempfile.TemporaryDirectory() as folder, patch.object(tempfile, "tempdir", folder):
            with patch.object(core.urllib.request, "urlopen", side_effect=TimeoutError):
                self.assertIsNone(core.download_image_to_temp("https://example.invalid"))
                self.assertEqual(list(Path(folder).iterdir()), [])

            class Interrupted(BytesIO):
                def read(self, size=-1):
                    if self.tell():
                        raise OSError("connection lost")
                    return super().read(4)

            with patch.object(core.urllib.request, "urlopen", return_value=Interrupted(b"partial")):
                self.assertIsNone(core.download_image_to_temp("https://example.invalid"))
                self.assertEqual(list(Path(folder).iterdir()), [])

    def test_http_eof_must_match_the_advertised_length(self):
        with tempfile.TemporaryDirectory() as folder, patch.object(tempfile, "tempdir", folder):
            for length in (5, 10):
                with self.subTest(length=length):
                    header = f"HTTP/1.1 200 OK\r\nContent-Length: {length}\r\n\r\n"
                    sock = Mock()
                    sock.makefile.return_value = BytesIO(header.encode("ascii") + b"image")
                    response = HTTPResponse(sock)
                    response.begin()
                    with patch.object(core.urllib.request, "urlopen", return_value=response):
                        path = core.download_image_to_temp("https://example.invalid")
                    if length == 5:
                        self.assertEqual(Path(path).read_bytes(), b"image")
                        Path(path).unlink()
                    else:
                        self.assertIsNone(path)
                    self.assertEqual(list(Path(folder).iterdir()), [])

    def test_success_retains_complete_file_for_gradio(self):
        data = b"png" * 100000
        with tempfile.TemporaryDirectory() as folder, patch.object(tempfile, "tempdir", folder):
            with patch.object(core.urllib.request, "urlopen", return_value=BytesIO(data)):
                path = Path(core.download_image_to_temp("https://example.invalid", "view"))
                self.assertTrue(path.name.startswith("view_"))
                self.assertEqual(path.suffix, ".png")
                self.assertEqual(path.read_bytes(), data)
