import importlib
import json
import os
import unittest
from unittest.mock import Mock, call, patch

from PIL import Image

import core


class InferenceBackendTests(unittest.TestCase):
    def test_custom_batch_uses_original_image_and_returned_settings_with_or_without_key(self):
        source = Image.new("RGBA", (8, 8))
        first, second = source.copy(), source.copy()
        for key in ("", "unused-test-key"):
            with self.subTest(key=key), patch.dict(os.environ, {"DASHSCOPE_API_KEY": key}), \
                    patch.object(core, "infer_camera_edit", side_effect=[
                        (first, 71, "local right"), (second, 82, "local aerial")
                    ]) as infer, patch.object(core, "image_to_base64_url") as encode, \
                    patch.object(core.MultiModalConversation, "call") as cloud:
                results, final_seed, recipes = core.batch_infer_camera_edit(
                    source, iter(["right", "aerial"]), 23, True, "512*768", "text",
                    include_recipes=True,
                )
                self.assertEqual(infer.call_args_list, [
                    call(source, 90, 0, 1.0, 23, True, "512*768", "text"),
                    call(source, 0, 60, 1.0, 23, True, "512*768", "text"),
                ])
                self.assertEqual(results, [(first, "right"), (second, "aerial")])
                self.assertEqual(final_seed, 82)
                self.assertEqual([(r["seed"], r["prompt"]) for r in recipes],
                                 [(71, "local right"), (82, "local aerial")])
                encode.assert_not_called()
                cloud.assert_not_called()

    def test_custom_failure_keeps_completed_views_without_cloud_fallback(self):
        error = core.gr.Error("local inference failed")
        report = Mock()
        with patch.dict(os.environ, {"DASHSCOPE_API_KEY": "unused-test-key"}), \
                patch.object(core, "infer_camera_edit", side_effect=[
                    ("front.png", 42, "local front"), error
                ]) as infer, patch.object(core.MultiModalConversation, "call") as cloud:
            results, seed = core.batch_infer_camera_edit(
                Image.new("RGB", (8, 8)), ["front", "right", "back"], 42, False, on_partial_error=report
            )
            self.assertEqual((results, seed), ([("front.png", "front")], 42))
            self.assertEqual(infer.call_count, 2)
            report.assert_called_once_with("right", 1, error)
            cloud.assert_not_called()

    def test_invalid_batch_never_calls_custom_backend(self):
        with patch.object(core, "infer_camera_edit") as infer:
            for keys, options in [
                (["front", "missing"], {}),
                (["front"], {"size": "0*1024"}),
                (["front"], {"randomize_seed": False, "seed": -1}),
            ]:
                with self.subTest(keys=keys, options=options), self.assertRaises(core.gr.Error):
                    core.batch_infer_camera_edit("input.png", keys, **options)
            infer.assert_not_called()

    def test_both_uis_use_the_same_backend_for_single_and_batch(self):
        source = Image.new("RGB", (8, 8))
        result = source.copy()
        for edition in ("app_zh", "app_en"):
            with self.subTest(edition=edition):
                demo = importlib.import_module(edition).build_ui()
                self.addCleanup(demo.close)
                handlers = {f.fn.__name__: f.fn for f in demo.fns.values() if f.fn}
                options = (42, False, "512*768", "text", [])
                with patch.dict(os.environ, {"DASHSCOPE_API_KEY": ""}), \
                        patch.object(core, "infer_camera_edit", return_value=(result, 42, "local")) as infer, \
                        patch.object(core.MultiModalConversation, "call") as cloud:
                    single = handlers["on_run"](source, 90, 0, 1.0, *options)
                    batch = handlers["on_batch_run"](source, ["right"], *options)
                    self.assertIs(single[0], result)
                    self.assertIs(batch[0][0][0], result)
                    self.assertEqual(json.loads(single[-1]), json.loads(batch[-1]))
                    self.assertEqual(infer.call_args_list, [call(source, 90, 0, 1.0, *options[:-1])] * 2)
                    cloud.assert_not_called()
