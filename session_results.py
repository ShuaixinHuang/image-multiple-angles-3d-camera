"""Session-only results, resumable batches and on-demand history export."""

from dataclasses import dataclass, field
from hashlib import sha256
from pathlib import Path
from tempfile import TemporaryDirectory
from uuid import uuid4
from zipfile import ZipFile

from PIL import Image, ImageOps

from generation_recipes import export_recipes


@dataclass
class Result:
    image: Image.Image | str | Path
    caption: str
    recipe: dict
    # Indexes change when results are added or deleted, and seeds can repeat.
    id: str = field(default_factory=lambda: uuid4().hex)


def gallery_items(records):
    return [(item.image, item.caption) for item in records]


def image_signature(image):
    """Match a retry to the RGB pixels sent to the provider."""
    # Match core._prepare_edit: palettes and EXIF orientation affect the pixels.
    if image.getexif().get(274, 1) in range(2, 9):
        image = ImageOps.exif_transpose(image)
    rgb = image.convert("RGB")
    return rgb.mode, rgb.size, sha256(rgb.tobytes()).digest()


@dataclass
class PendingBatch:
    source: tuple
    remaining: tuple
    settings: tuple
    completed: list[Result]


def _write_png(image, target):
    # Keep transparency, but do not copy embedded EXIF or text from the provider.
    # Keep the displayed orientation when dropping EXIF, including cached JPEGs.
    try:
        if image.getexif().get(274, 1) in range(2, 9):
            image = ImageOps.exif_transpose(image)
    except SyntaxError:
        # Malformed EXIF should not prevent exporting otherwise readable pixels.
        pass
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
