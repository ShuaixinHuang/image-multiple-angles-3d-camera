"""Time local request preparation for the six presets without calling DashScope."""

import os
from pathlib import Path
from statistics import median
from time import perf_counter
from types import SimpleNamespace
from unittest.mock import patch

from PIL import Image

import core


def main():
    with Image.open(Path(__file__).with_name("1.png")) as source:
        image = source.copy()

    message = SimpleNamespace(content=[{"image": "https://example.invalid/result.png"}])
    output = SimpleNamespace(choices=[SimpleNamespace(message=message)])
    response = SimpleNamespace(status_code=200, output=output)
    encode = core.image_to_base64_url
    keys = tuple(core.PRESET_MAP)
    timings = []
    counts = []

    def count_encode(rgb):
        nonlocal encodes
        encodes += 1
        return encode(rgb)

    def offline_call(**kwargs):
        nonlocal calls
        calls += 1
        return response

    with patch.dict(os.environ, {"DASHSCOPE_API_KEY": "offline-benchmark"}), \
            patch.object(core, "image_to_base64_url", count_encode), \
            patch.object(core.MultiModalConversation, "call", offline_call):
        for run in range(10):  # Warm up once, then time nine batches.
            encodes = calls = 0
            start = perf_counter()
            results, _, recipes = core.batch_infer_camera_edit(
                image, keys, seed=42, randomize_seed=False, include_recipes=True
            )
            elapsed = perf_counter() - start
            if calls != len(keys) or len(recipes) != len(keys) or tuple(k for _, k in results) != keys:
                raise RuntimeError("Incomplete batch")
            if run:
                timings.append(elapsed * 1000)
                counts.append(encodes)

    print(f"1.png {image.size} | {len(keys)} mocked calls per batch | "
          f"{median(counts):g} encodes | median {median(timings):.1f} ms ({len(timings)} batches)")


if __name__ == "__main__":
    main()
