import importlib
import unittest

import gradio as gr
from PIL import Image


class ImageChangeTests(unittest.TestCase):
    def test_both_uis_sync_preview_and_dimensions_on_change(self):
        for module in ("app_en", "app_zh"):
            with self.subTest(module=module):
                app = importlib.import_module(module)
                demo = app.build_ui()
                try:
                    image, = [b for b in demo.blocks.values() if isinstance(b, gr.Image)
                              and b.label == app.T["input_label"]]
                    handler, = [f for f in demo.fns.values()
                                if (image._id, "change") in f.targets and len(f.outputs) == 2]
                    self.assertEqual(handler.outputs[0].label, app.T["size_label"])
                    self.assertIsInstance(handler.outputs[1], app.CameraControl3D)
                    size, preview = handler.fn(Image.new("RGB", (32, 16)))
                    self.assertEqual(size, "1024*512")
                    self.assertTrue(preview["imageUrl"].startswith("data:image/png;base64,"))
                    size, preview = handler.fn(None)
                    self.assertEqual(size, gr.skip())
                    self.assertIsNone(preview["imageUrl"])
                finally:
                    demo.close()
