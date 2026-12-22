import os
import tempfile
import unittest
from pathlib import Path

import gradio as gr

import app_en
import app_zh


class ExampleTests(unittest.TestCase):
    def test_bundled_image_is_independent_of_launch_directory(self):
        expected = Path(__file__).resolve().parents[1] / "1.png"
        with tempfile.TemporaryDirectory() as folder:
            previous = Path.cwd()
            try:
                os.chdir(folder)
                for app in (app_en, app_zh):
                    with self.subTest(edition=app.__name__):
                        demo = app.build_ui()
                        try:
                            dataset, = [b for b in demo.blocks.values() if isinstance(b, gr.Dataset)]
                            sample = dataset.get_config()["samples"][0][0]
                            self.assertEqual(Path(sample["path"]).read_bytes(), expected.read_bytes())
                        finally:
                            demo.close()
            finally:
                os.chdir(previous)
