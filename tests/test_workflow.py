"""Run the handlers registered by the real UI without contacting a model."""

import json
import os
import tempfile
import unittest
from base64 import b64decode
from io import BytesIO
from pathlib import Path
from unittest.mock import Mock, patch
from zipfile import ZipFile

from PIL import Image
from gradio.data_classes import ImageData

import app_en
import app_ja
import app_zh
import core
from generation_recipes import make_recipe, restore_recipe
from session_results import Result, export_history, image_signature
from test_generation import successful_response


class WorkflowTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.handlers = {}
        cls.uploads = {}
        for app in (app_en, app_zh, app_ja):
            demo = app.build_ui()
            cls.addClassCleanup(demo.close)
            cls.handlers[app] = {f.fn.__name__: f.fn for f in demo.fns.values() if f.fn}
            cls.uploads[app] = next(f.inputs[0] for f in demo.fns.values()
                                   if f.fn and f.fn.__name__ == "on_batch_run")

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
    def test_resume_matches_pixels_not_palette_indices(self):
        with tempfile.TemporaryDirectory() as tmp:
            paths = []
            for name, color in (("red", (255, 0, 0)), ("green", (0, 255, 0))):
                image = Image.new("P", (16, 8))
                image.putpalette(list(color) + [0] * 765)
                path = Path(tmp) / f"{name}.gif"
                image.save(path)
                paths.append(path)
            for app, actions in self.handlers.items():
                with self.subTest(app=app.__name__), patch.object(core.gr, "Warning"), \
                        patch.object(core.MultiModalConversation, "call", side_effect=[
                            successful_response(), TimeoutError(), successful_response()
                        ]) as provider:
                    images = []
                    for path in paths:
                        with self.uploads[app].preprocess(
                            ImageData(path=str(path), orig_name=path.name)) as uploaded:
                            images.append(uploaded.copy())
                    red, green = images
                    self.assertNotEqual(red.convert("RGB").tobytes(), green.convert("RGB").tobytes())
                    output = actions["on_batch_run"](red, ["front", "right"], 7, False,
                                                     "512*768", "", [])
                    self.assertEqual(output[3].remaining, ("right",))
                    with self.assertRaises(core.gr.Error):
                        actions["resume_batch"](green, output[3], output[1])
                    self.assertEqual(provider.call_count, 2)
                    gallery, _, _, pending, *_ = actions["resume_batch"](
                        red.convert("RGB"), output[3], output[1])
                    self.assertIsNone(pending)
                    self.assertEqual(len(gallery), 2)
                    self.assertEqual(provider.call_count, 3)
                    # All requests must use the same visible image, not merely the same indices.
                    for call in provider.call_args_list:
                        url = call.kwargs["messages"][0]["content"][0]["image"]
                        with Image.open(BytesIO(b64decode(url.split(",", 1)[1]))) as sent:
                            self.assertEqual(sent.getpixel((0, 0)), (255, 0, 0))

    @patch.dict(os.environ, {"DASHSCOPE_API_KEY": "offline-test"})
    def test_gif_transparent_color_changes_the_request_and_blocks_resume(self):
        with tempfile.TemporaryDirectory() as tmp:
            paths = []
            for index in (0, 1):
                image = Image.new("P", (16, 8))
                image.putpalette([255, 0, 0, 0, 255, 0] + [0] * 762)
                image.putpixel((1, 0), 1)
                path = Path(tmp) / f"{index}.gif"
                image.save(path, transparency=index, optimize=False)
                paths.append(path)
            for app, actions in self.handlers.items():
                with self.subTest(app=app.__name__), patch.object(core.gr, "Warning"), \
                        patch.object(core.MultiModalConversation, "call", side_effect=[
                            successful_response(), TimeoutError(), successful_response()
                        ]) as provider:
                    images = []
                    for path in paths:
                        with self.uploads[app].preprocess(
                            ImageData(path=str(path), orig_name=path.name)) as uploaded:
                            images.append(uploaded.copy())
                    self.assertEqual(images[0].convert("RGB").tobytes(),
                                     images[1].convert("RGB").tobytes())
                    sent = []
                    for img in images:
                        data = core._prepare_edit(img, 7, False, "512*768", "").image_url
                        with Image.open(BytesIO(b64decode(data.split(",", 1)[1]))) as png:
                            sent.append(png.convert("RGBA").tobytes())
                    out = actions["on_batch_run"](images[0], ["front", "right"], 7, False,
                                                  "512*768", "", [])
                    self.assertNotEqual(sent[0], sent[1])
                    with self.assertRaises(core.gr.Error) as error:
                        actions["resume_batch"](images[1], out[3], out[1])
                    self.assertEqual(error.exception.message, app.T["wrong_source"])
                    self.assertEqual(provider.call_count, 2)
                    resumed = actions["resume_batch"](images[0].copy(), out[3], out[1])
                    self.assertIsNone(resumed[3])
                    self.assertEqual(provider.call_count, 3)

    def test_custom_backend_resume_keeps_original_alpha_and_orientation(self):
        for app, actions in self.handlers.items():
            image = Image.new("RGBA", (8, 4), (255, 0, 0, 255))
            transparent = image.copy()
            transparent.putalpha(0)
            rotated = image.transpose(getattr(Image, "Transpose", Image).ROTATE_90)
            rotated.getexif()[274] = 6
            ok = (image, 7, "local")
            with self.subTest(app=app.__name__), patch.object(core.gr, "Warning"), \
                    patch.object(core, "infer_camera_edit", side_effect=[
                        ok, core.gr.Error("interrupted"), ok
                    ]) as local, patch.object(core.MultiModalConversation, "call") as cloud:
                out = actions["on_batch_run"](image, ["front", "right"], 7, False,
                                              "512*768", "", [])
                for other in (transparent, rotated, image.convert("RGB")):
                    with self.assertRaises(core.gr.Error) as error:
                        actions["resume_batch"](other, out[3], out[1])
                    self.assertEqual(error.exception.message, app.T["wrong_source"])
                self.assertEqual(local.call_count, 2)
                self.assertIsNone(actions["resume_batch"](image.copy(), out[3], out[1])[3])
                self.assertEqual(local.call_count, 3)
                cloud.assert_not_called()

    def test_resumed_history_exports_oriented_pixels_and_restorable_recipes(self):
        for app, actions in self.handlers.items():
            source = Image.new("RGB", (6, 3), "blue")
            result = Image.new("RGBA", (6, 3), (255, 0, 0, 80))
            result.putpixel((0, 0), (0, 255, 0, 10))
            result.getexif()[274] = 6
            ok = (result, 7, "local")
            with self.subTest(app=app.__name__), patch.object(core.gr, "Warning"), \
                    patch.object(core, "infer_camera_edit", side_effect=[
                        ok, ok, core.gr.Error("interrupted"), ok
                    ]) as local, patch.object(core.MultiModalConversation, "call") as cloud:
                single = actions["on_run"](source, 23, 12, 1.25, 7, False, "512*768", "", [])
                out = actions["on_batch_run"](source, ["front", "right"], 7, False,
                                              "512*768", "", single[2])
                history = actions["resume_batch"](source.copy(), out[3], out[1])[1]
                path = actions["export_results"](history)["value"]
                with ZipFile(path) as archive:
                    self.assertEqual(len(archive.namelist()), 6)
                    poses = [(90, 0, 1.0), (0, 0, 1.0), (45, 0, 1.25)]
                    for i, pose in enumerate(poses, 1):
                        stem = f"view-{i:03d}"
                        recipe = archive.read(stem + ".json").decode()
                        self.assertEqual(actions["on_apply_recipe"](recipe, 1)[1:4], pose)
                        with Image.open(BytesIO(archive.read(stem + ".png"))) as saved:
                            self.assertEqual(saved.size, (3, 6))
                            self.assertEqual(saved.getpixel((2, 0)), (0, 255, 0, 10))
                            self.assertNotIn("exif", saved.info)
                self.assertEqual(result.getexif()[274], 6)
                self.assertEqual(local.call_count, 4)
                cloud.assert_not_called()

    def test_signature_matches_visible_palette_colors(self):
        red = Image.new("P", (16, 8))
        red.putpalette([255, 0, 0] + [0] * 765)
        green = red.copy()
        green.putpalette([0, 255, 0] + [0] * 765)
        self.assertEqual(red.tobytes(), green.tobytes())
        self.assertNotEqual(image_signature(red), image_signature(green))
        self.assertEqual(image_signature(red), image_signature(red.convert("RGB")))

    def test_signature_follows_exif_orientation(self):
        original = Image.new("RGB", (3, 2), "red")
        rotated = original.copy()
        rotated.getexif()[274] = 6
        self.assertNotEqual(image_signature(original), image_signature(rotated))
        self.assertEqual(image_signature(rotated), image_signature(core._display_image(rotated)))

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
