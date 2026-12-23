import os
import importlib
import json
import unittest
from unittest.mock import patch

from PIL import Image

import core
from test_generation import successful_response


@patch.dict(os.environ, {"DASHSCOPE_API_KEY": "offline-test"})
class PartialBatchTests(unittest.TestCase):
    def test_late_failure_preserves_paid_results_and_stops_the_batch(self):
        image = Image.new("RGB", (8, 8))
        for edition in ("app_zh", "app_en"):
            with self.subTest(edition=edition):
                app = importlib.import_module(edition)
                demo = app.build_ui()
                try:
                    run = next(f.fn for f in demo.fns.values()
                               if f.fn and f.fn.__name__ == "on_batch_run")
                    with patch.object(core.MultiModalConversation, "call",
                                      side_effect=[successful_response(), TimeoutError("timeout")]) as call, \
                            patch.object(core.gr, "Warning") as warning:
                        gallery, history, seed, pending, _, _, text = run(
                            image, ["front", "right", "back"], 42, False, "1024*1024", " ", []
                        )
                        self.assertEqual(call.call_count, 2)
                        self.assertEqual(len(gallery), 1)
                        self.assertEqual(gallery, [(r.image, r.caption) for r in history])
                        self.assertEqual(pending.remaining, ("right", "back"))
                        self.assertEqual(seed, 42)
                        self.assertEqual([r["seed"] for r in json.loads(text)["recipes"]], [42])
                        warning.assert_called_once()
                        self.assertIn(app.T["preset_names"]["right"], warning.call_args.args[0])
                    with patch.object(core.MultiModalConversation, "call", side_effect=TimeoutError):
                        with self.assertRaises(core.gr.Error):
                            run(image, ["front"], 42, False, "1024*1024", " ", [])
                finally:
                    demo.close()
