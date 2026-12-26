"""Pixel preparation shared by the camera, batch retries and history export."""

import struct

from PIL import Image, ImageOps


def orientation(image):
    # Only tolerate malformed metadata. Pixel decoding and writing must still fail loudly.
    try:
        return image.getexif().get(274, 1)
    except (SyntaxError, ValueError, struct.error):
        return 1


def display_image(image):
    if orientation(image) in range(2, 9):
        return ImageOps.exif_transpose(image)
    return image


def prepare_rgb(image):
    """Apply the displayed orientation before resolving palette colors."""
    if isinstance(image, Image.Image):
        return display_image(image).convert("RGB")
    with Image.open(image) as source:
        return display_image(source).convert("RGB")
