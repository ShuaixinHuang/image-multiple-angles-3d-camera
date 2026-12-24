"""The UI may receive inputs inside the slider range but between step values."""
import importlib
import json
import os
import unittest
from unittest.mock import patch

from PIL import Image

import core
from generation_recipes import restore_recipe
from test_generation import successful_response


class RecipeSnapTests(unittest.TestCase):
    @patch.dict(os.environ, {"DASHSCOPE_API_KEY": "offline-test"})
    def test_exported_recipe_can_restore_off_step_camera_inputs(self):
        for name in ("app_en", "app_zh", "app_ja"):
            with self.subTest(app=name):
                demo = importlib.import_module(name).build_ui()
                self.addCleanup(demo.close)
                function = next(f for f in demo.fns.values() if f.fn and f.fn.__name__ == "on_run")
                az, el, dist = (component.preprocess(value) for component, value in
                                zip(function.inputs[1:4], (23, 12, 1.25)))
                self.assertEqual((az, el, dist), (23, 12, 1.25))
                with patch.object(core.MultiModalConversation, "call",
                                  return_value=successful_response()) as provider:
                    result = function.fn(Image.new("RGB", (8, 8)), az, el, dist,
                                         7, False, "512*768", "", [])
                    self.assertEqual(provider.call_count, 1)
                    prompt = provider.call_args.kwargs["messages"][0]["content"][1]["text"]
                    controls = restore_recipe(result[-1])
                    self.assertEqual(controls[1:4], (45, 0, 1.25))
                    self.assertEqual(core.build_camera_prompt(*controls[1:4]), prompt)
                    recipe = json.loads(result[-1])["recipes"][0]
                    self.assertEqual(recipe["prompt"], prompt)

    def test_custom_backend_receives_the_same_canonical_angles_as_recipe(self):
        for name in ("app_en", "app_zh", "app_ja"):
            with self.subTest(app=name):
                demo = importlib.import_module(name).build_ui()
                self.addCleanup(demo.close)
                handlers = {f.fn.__name__: f.fn for f in demo.fns.values() if f.fn}
                source = Image.new("RGB", (8, 8))
                generated = source.copy()
                with patch.object(core, "infer_camera_edit",
                                  return_value=(generated, 7, "local")) as backend, \
                        patch.object(core.MultiModalConversation, "call") as provider:
                    result = handlers["on_run"](source, 23, 12, 1.25, 7, False, "512*768", "", [])
                    backend.assert_called_once_with(source, 45, 0, 1.25, 7, False, "512*768", "")
                    controls = restore_recipe(result[-1])
                    self.assertEqual(controls[1:4], (45, 0, 1.25))
                    reused = handlers["reuse_result"](result[2], result[2][0].id)
                    self.assertEqual(reused[1:4], (45, 0, 1.25))
                    provider.assert_not_called()
