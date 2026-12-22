import base64
import os
from io import BytesIO
import tempfile
import unittest
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch

from PIL import Image

import core
from generation_recipes import export_recipes, restore_recipe


def successful_response():
    return SimpleNamespace(
        status_code=200,
        output=SimpleNamespace(choices=[SimpleNamespace(message=SimpleNamespace(
            content=[{"image": "https://example.invalid/result.png"}]
        ))]),
    )


class CredentialTests(unittest.TestCase):
    def test_missing_key_stops_before_encoding_or_submitting(self):
        with patch.dict(os.environ, {"DASHSCOPE_API_KEY": "  "}), \
                patch.object(core, "image_to_base64_url") as encode, \
                patch.object(core.MultiModalConversation, "call") as call:
            with self.assertRaisesRegex(core.gr.Error, "DASHSCOPE_API_KEY"):
                core.infer_camera_edit(Image.new("RGB", (8, 8)))
            encode.assert_not_called()
            call.assert_not_called()


class GenerationSizeTests(unittest.TestCase):
    def test_upload_keeps_both_dimensions_positive(self):
        for shape, expected in [((1, 256), "8*1024"), ((256, 1), "1024*8"),
                                ((640, 480), "1024*768")]:
            self.assertEqual(core.update_dimensions_on_upload(Image.new("RGB", shape)), expected)

    def test_invalid_size_never_reaches_the_provider(self):
        with patch.object(core.MultiModalConversation, "call") as call:
            for size in (None, "", "1024x768", "1024*0", "-1*1024"):
                with self.subTest(size=size), self.assertRaises(core.gr.Error):
                    core.infer_camera_edit(Image.new("RGB", (8, 8)), size=size)
            call.assert_not_called()


@patch.dict(os.environ, {"DASHSCOPE_API_KEY": "offline-test"})
class BatchInputTests(unittest.TestCase):
    def test_oriented_photo_has_matching_size_preview_and_provider_pixels(self):
        original = Image.new("RGB", (16, 8))
        original.putpixel((0, 0), (255, 0, 0))
        exif = Image.Exif()
        exif[274] = 6  # Rotate 90 degrees clockwise for display.
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "marked.png"
            original.save(path, exif=exif)
            with Image.open(path) as photo:
                self.assertEqual(core.update_dimensions_on_upload(photo), "512*1024")
                preview = core.image_to_data_url(photo)
                with patch.object(core.MultiModalConversation, "call", return_value=successful_response()) as call:
                    core.infer_camera_edit(photo)
                    core.batch_infer_camera_edit(path, ["front", "right"])
                self.assertEqual(photo.size, (16, 8))
                self.assertEqual(photo.getexif()[274], 6)
            urls = [c.kwargs["messages"][0]["content"][0]["image"] for c in call.call_args_list]
            for url in [preview, *urls]:
                with Image.open(BytesIO(base64.b64decode(url.split(",", 1)[1]))) as decoded:
                    self.assertEqual(decoded.size, (8, 16))
                    self.assertEqual(decoded.getpixel((7, 0)), (255, 0, 0))
                    self.assertNotIn(274, decoded.getexif())

    def test_all_presets_encode_once_and_match_individual_requests(self):
        image = Image.new("RGBA", (8, 8), (12, 34, 56, 78))
        options = dict(seed=0, randomize_seed=False, size="512*768", negative_prompt="text")
        with patch.object(core.MultiModalConversation, "call", return_value=successful_response()) as call:
            for angles in core.PRESET_MAP.values():
                core.infer_camera_edit(image, *angles, **options)
            expected = list(call.call_args_list)
            call.reset_mock()
            with patch.object(core, "image_to_base64_url", wraps=core.image_to_base64_url) as encode:
                core.batch_infer_camera_edit(image, core.PRESET_MAP, **options)
                encode.assert_called_once()
                self.assertEqual(encode.call_args.args[0].mode, "RGB")
            self.assertEqual(call.call_args_list, expected)

    def test_replaced_file_is_opened_once_per_batch_and_never_cached_across_batches(self):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "input.png"
            with patch.object(core.MultiModalConversation, "call", return_value=successful_response()) as call, \
                    patch.object(Image, "open", wraps=Image.open) as opened:
                for color in ("red", "blue"):
                    Image.new("RGB", (8, 8), color).save(path)
                    core.batch_infer_camera_edit(path, ["front", "aerial"])
                self.assertEqual(opened.call_count, 2)
                urls = [c.kwargs["messages"][0]["content"][0]["image"] for c in call.call_args_list]
                self.assertEqual(urls[0], urls[1])
                self.assertEqual(urls[2], urls[3])
                self.assertNotEqual(urls[0], urls[2])

    def test_invalid_inputs_stop_before_encoding_or_submitting(self):
        image = Image.new("RGB", (8, 8))
        with patch.object(core, "image_to_base64_url") as encode, \
                patch.object(core.MultiModalConversation, "call") as call:
            for options in (dict(size="0*1024"), dict(seed=-1, randomize_seed=False)):
                with self.subTest(options=options), self.assertRaises(core.gr.Error):
                    core.batch_infer_camera_edit(image, ["front", "right"], **options)
            with patch.dict(os.environ, {"DASHSCOPE_API_KEY": " "}), \
                    self.assertRaisesRegex(core.gr.Error, "DASHSCOPE_API_KEY"):
                core.batch_infer_camera_edit(image, ["front"])
            encode.assert_not_called()
            call.assert_not_called()


@patch.dict(os.environ, {"DASHSCOPE_API_KEY": "offline-test"})
class GenerationSeedTests(unittest.TestCase):
    def test_batch_runs_the_exact_sequence_checked_before_generation(self):
        keys = ["front", "right"]
        with patch.object(core.MultiModalConversation, "call", return_value=successful_response()) as call:
            results, _ = core.batch_infer_camera_edit(Image.new("RGB", (8, 8)), iter(keys))
            self.assertEqual([key for _, key in results], keys)
            self.assertEqual(call.call_count, 2)

    def test_empty_or_invalid_iterator_never_starts_a_batch(self):
        with patch.object(core.MultiModalConversation, "call") as call:
            for keys in (iter(()), iter(["front", "unknown"])):
                with self.assertRaises(core.gr.Error):
                    core.batch_infer_camera_edit(Image.new("RGB", (8, 8)), keys)
            call.assert_not_called()

    def test_fixed_seed_is_sent_to_the_provider_and_returned(self):
        with patch.object(core.MultiModalConversation, "call", return_value=successful_response()) as call:
            _, seed, _ = core.infer_camera_edit(
                Image.new("RGB", (8, 8)), seed=123456, randomize_seed=False
            )
        self.assertEqual(seed, 123456)
        self.assertEqual(call.call_args.kwargs.get("seed"), seed)

    def test_random_seed_matches_the_reported_seed(self):
        with patch.object(core.MultiModalConversation, "call", return_value=successful_response()) as call:
            with patch.object(core.random, "randint", return_value=7654321):
                _, seed, _ = core.infer_camera_edit(Image.new("RGB", (8, 8)))
        self.assertEqual(seed, 7654321)
        self.assertEqual(call.call_args.kwargs["seed"], seed)

    def test_invalid_fixed_seed_is_rejected_before_a_paid_call(self):
        for seed in (True, -1, core.MAX_SEED + 1, 1.5, float("nan"), float("inf")):
            with self.subTest(seed=seed), patch.object(core.MultiModalConversation, "call") as call:
                with self.assertRaises(core.gr.Error):
                    core.infer_camera_edit(Image.new("RGB", (8, 8)), seed=seed, randomize_seed=False)
                call.assert_not_called()

    def test_random_batch_records_each_actual_seed_in_gallery_order(self):
        with patch.object(core.MultiModalConversation, "call", return_value=successful_response()) as call:
            with patch.object(core.random, "randint", side_effect=[71, 82]):
                results, final_seed, recipes = core.batch_infer_camera_edit(
                    Image.new("RGB", (8, 8)), ["right", "aerial"],
                    negative_prompt="不需要文字", include_recipes=True,
                )
        self.assertEqual([key for _, key in results], ["right", "aerial"])
        self.assertEqual(final_seed, 82)
        self.assertEqual([r["seed"] for r in recipes], [71, 82])
        self.assertEqual([c.kwargs["seed"] for c in call.call_args_list], [71, 82])
        self.assertEqual([r["azimuth"] for r in recipes], [90, 0])
        self.assertEqual([r["elevation"] for r in recipes], [0, 60])
        self.assertEqual(restore_recipe(export_recipes(recipes), 2)[4], 82)

    def test_fixed_batch_keeps_the_same_seed_and_legacy_return_shape(self):
        with patch.object(core.MultiModalConversation, "call", return_value=successful_response()) as call:
            results, final_seed = core.batch_infer_camera_edit(
                Image.new("RGB", (8, 8)), ["front", "right"],
                seed=0, randomize_seed=False,
            )
        self.assertEqual(len(results), 2)
        self.assertEqual(final_seed, 0)
        self.assertEqual([c.kwargs["seed"] for c in call.call_args_list], [0, 0])

    def test_invalid_batch_selection_does_not_charge_for_an_earlier_valid_view(self):
        with patch.object(core.MultiModalConversation, "call") as call:
            with self.assertRaises(core.gr.Error):
                core.batch_infer_camera_edit(Image.new("RGB", (8, 8)), ["front", "missing"])
            call.assert_not_called()


@patch.dict(os.environ, {"DASHSCOPE_API_KEY": "offline-test"})
class GenerationResponseTests(unittest.TestCase):
    def test_find_image_after_text_without_another_request(self):
        response = successful_response()
        response.output.choices[0].message.content.insert(0, {"text": "Result"})
        with patch.object(core.MultiModalConversation, "call", return_value=response) as call:
            url, seed, _ = core.infer_camera_edit(
                Image.new("RGB", (8, 8)), seed=123, randomize_seed=False
            )
            self.assertEqual((url, seed), ("https://example.invalid/result.png", 123))
            call.assert_called_once()

    def test_empty_image_is_not_reported_as_success(self):
        for content in ([], [{"text": "No image"}], [{"image": " "}], [{"image": None}]):
            response = successful_response()
            response.output.choices[0].message.content = content
            with self.subTest(content=content), patch.object(core.MultiModalConversation, "call", return_value=response):
                with self.assertRaises(core.gr.Error) as failure:
                    core.infer_camera_edit(Image.new("RGB", (8, 8)))
                self.assertEqual(failure.exception.message, "NO_OUTPUT_IMAGE")


if __name__ == "__main__":
    unittest.main()
