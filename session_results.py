"""Session-only results, resumable batches and on-demand history export."""

from dataclasses import dataclass, field
from hashlib import sha256
from pathlib import Path
from tempfile import TemporaryDirectory
from uuid import uuid4
from zipfile import ZipFile

from PIL import Image

from generation_recipes import export_recipes
from image_pixels import display_image, orientation, prepare_rgb


@dataclass
class Result:
    image: Image.Image | str | Path
    caption: str
    recipe: dict
    # Indexes change when results are added or deleted, and seeds can repeat.
    id: str = field(default_factory=lambda: uuid4().hex)


def gallery_items(records):
    return [(item.image, item.caption) for item in records]


def image_signature(image, *, use_original=False):
    """Compare the pixels available to the selected inference backend."""
    if use_original:
        # Custom backends receive the original PIL image, including any alpha channel.
        digest = sha256(image.tobytes())
        if image.palette is not None or "transparency" in image.info:
            digest.update(image.convert("RGBA").tobytes())
        return "original", image.mode, image.size, orientation(image), digest.digest()

    pixels = prepare_rgb(image)
    # An RGB PNG can still carry a transparent color (tRNS), e.g. from a GIF.
    if "transparency" in pixels.info:
        rgba = pixels.convert("RGBA")
        if rgba.getchannel("A").getextrema()[0] < 255:
            pixels = rgba
    return pixels.mode, pixels.size, sha256(pixels.tobytes()).digest()


@dataclass
class PendingBatch:
    source: tuple
    remaining: tuple
    settings: tuple
    completed: list[Result]


def _write_png(image, target):
    # Apply orientation before dropping metadata, without discarding transparency.
    image = display_image(image)
    alpha = "A" in image.getbands() or "transparency" in image.info
    pixels = image.convert("RGBA" if alpha else "RGB")
    pixels.info.clear()
    pixels.save(target, format="PNG")


def export_history(records, cache_file):
    """Bundle server-side results only. Never take a path or URL from the UI."""
    with TemporaryDirectory() as folder:
        path = Path(folder) / "camera-history.zip"
        with ZipFile(path, "w") as archive:
            for index, item in enumerate(records, 1):
                stem = f"view-{index:03d}"
                with archive.open(stem + ".png", "w") as target:
                    if isinstance(item.image, Image.Image):
                        _write_png(item.image, target)
                    else:
                        # Gradio handles remote result URLs using its normal cache policy.
                        with Image.open(cache_file(item.image)) as image:
                            _write_png(image, target)
                archive.writestr(stem + ".json", export_recipes([item.recipe]))
        return cache_file(path)
