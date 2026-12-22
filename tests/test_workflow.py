"""Run the handlers registered by the real UI without contacting a model."""

import json
import os
import tempfile
import unittest
from io import BytesIO
from pathlib import Path
from unittest.mock import Mock, patch
from zipfile import ZipFile

from PIL import Image

import app_en
import app_ja
import app_zh
import core
from generation_recipes import make_recipe, restore_recipe
from session_results import Result, export_history
from test_generation import successful_response


class WorkflowTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.handlers = {}
        for app in (app_en, app_zh, app_ja):
            demo = app.build_ui()
            cls.addClassCleanup(demo.close)
            cls.handlers[app] = {f.fn.__name__: f.fn for f in demo.fns.values() if f.fn}

    def test_all_locales_have_the_same_presets_and_reusable_camera_poses(self):
        for app, actions in self.handlers.items():
            with self.subTest(app=app.__name__):
                self.assertEqual(app.T.keys(), app_en.T.keys())
                self.assertEqual([key for _, key in app.T["batch_choices"]], list(core.PRESET_MAP))
                preview = actions["preview"](["back", "left"])
                self.assertIn("2", preview)
                self.assertLess(preview.index(app.T["preset_names"]["back"]),
                                preview.index(app.T["preset_names"]["left"]))
                poses, update = actions["save_pose"]([], 315, -30, 1.25)
                self.assertEqual(actions["save_pose"](poses, 315, -30, 1.25)[0], poses)
                pose, *controls = actions["apply_pose"](poses, update["value"])
                self.assertEqual(controls, [315, -30, 1.25])
                self.assertEqual(pose, dict(azimuth=315, elevation=-30, distance=1.25))
                self.assertEqual(actions["remove_pose"](poses, 0)[0], [])
                with self.assertRaises(core.gr.Error):
                    actions["apply_pose"]([], 0)

    @patch.dict(os.environ, {"DASHSCOPE_API_KEY": "offline-test"})
    def test_multiple_interruptions_resume_only_unfinished_views(self):
        image = Image.new("RGB", (16, 8), "red")
        ok = successful_response()
        for app, actions in self.handlers.items():
            progress = Mock()
            with self.subTest(app=app.__name__), patch.object(core.gr, "Warning"), \
                    patch.object(core.gr, "Progress", return_value=progress), \
                    patch.object(core.MultiModalConversation, "call", side_effect=[
                        ok, TimeoutError(), ok, TimeoutError(), ok
                    ]) as provider, patch.object(core.random, "randint", side_effect=range(10, 15)):
                run = actions["on_batch_run"]
                resume = actions["resume_batch"]
                output = run(image, ["front", "right", "back"], 0, True, "512*768", "text", [])
                self.assertEqual(output[3].remaining, ("right", "back"))
                self.assertTrue(output[5]["visible"])
                with self.assertRaises(core.gr.Error):
                    resume(Image.new("RGB", image.size, "blue"), output[3], output[1])
                self.assertEqual(provider.call_count, 2)
                output = resume(image.copy(), output[3], output[1])
                self.assertEqual(output[3].remaining, ("back",))
                gallery, history, seed, pending, _, button, text = resume(image, output[3], output[1])
                self.assertIsNone(pending)
                self.assertFalse(button["visible"])
                self.assertEqual(len(gallery), 3)
                self.assertEqual(seed, 14)
                self.assertEqual([r.recipe["seed"] for r in history], [14, 12, 10])
                self.assertEqual([r["seed"] for r in json.loads(text)["recipes"]], [10, 12, 14])
                requests = [c.kwargs for c in provider.call_args_list]
                self.assertTrue(all(r["size"] == "512*768" and r["negative_prompt"] == "text"
                                    for r in requests))
                self.assertEqual([r["messages"][0]["content"][1]["text"] for r in requests],
                                 [core.build_camera_prompt(az, 0, 1) for az in (0, 90, 90, 180, 180)])
                self.assertEqual([c.args[0] for c in progress.call_args_list],
                                 [(0, 3), (1, 3), (0, 2), (1, 2), (0, 1), 1.0])
                with self.assertRaises(core.gr.Error):
                    resume(image, None, history)
                self.assertEqual(provider.call_count, 5)

    @patch.dict(os.environ, {"DASHSCOPE_API_KEY": "offline-test"})
    def test_reuse_and_delete_identical_seeds_without_regeneration(self):
        for app, actions in self.handlers.items():
            with self.subTest(app=app.__name__), patch.object(
                core.MultiModalConversation, "call", return_value=successful_response()
            ) as provider:
                image = Image.new("RGB", (8, 8))
                first = actions["on_run"](image, 45, -30, 1.1, 7, False, "512*768", "abc", [])
                batch = actions["on_batch_run"](image, ["left"], 7, False, "1024*768", " ", first[2])
                records = batch[1]
                uid = records[1].id
                controls = actions["reuse_result"](records, uid)
                self.assertEqual(controls[1:8], (45, -30, 1.1, 7, False, "512*768", "abc"))
                self.assertEqual(controls[8], first[-1])
                kept = actions["remove_result"](records, uid)
                self.assertEqual(kept, [records[0]])
                self.assertEqual(len(records), 2)
                with self.assertRaises(core.gr.Error):
                    actions["remove_result"](kept, uid)
                with self.assertRaises(core.gr.Error):
                    actions["reuse_result"]([], uid)
                self.assertEqual(provider.call_count, 2)


class ArchiveTests(unittest.TestCase):
    def test_zip_pairs_images_with_importable_recipes_and_omits_urls(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "image.png"
            Image.new("RGB", (8, 8), "blue").save(path)

            def cache(source):
                if isinstance(source, str):
                    return path
                return source.read_bytes()

            records = [
                Result(image, "caption", make_recipe(90, 0, 1, seed, "512*768", "文字", "prompt"))
                for seed, image in enumerate([Image.new("RGB", (8, 8), "red"),
                                              "https://example.invalid/temporary?token=private"])
            ]
            records[0].image.info["exif"] = b"private"
            with ZipFile(BytesIO(export_history(records, cache))) as archive:
                self.assertEqual(len(archive.namelist()), 4)
                for i, color in enumerate(((255, 0, 0), (0, 0, 255))):
                    stem = f"view-{i+1:03d}"
                    with Image.open(BytesIO(archive.read(stem + ".png"))) as saved:
                        self.assertEqual(saved.getpixel((0, 0)), color)
                        self.assertNotIn("exif", saved.info)
                    text = archive.read(stem + ".json").decode()
                    self.assertEqual(restore_recipe(text)[4], i)
                    self.assertNotIn("private", text)
            self.assertEqual(records[0].image.info["exif"], b"private")

    def test_expired_image_never_publishes_partial_archive(self):
        cache = Mock(side_effect=OSError("expired"))
        with self.assertRaises(OSError):
            export_history([Result("https://example.invalid/result", "", {})], cache)
        cache.assert_called_once_with("https://example.invalid/result")
