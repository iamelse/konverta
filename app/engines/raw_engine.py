"""LibRaw-backed decoding and basic RAW development settings."""

from __future__ import annotations

from dataclasses import replace
from io import BytesIO
from pathlib import Path

import rawpy
from PIL import Image, ImageOps

from app.core.processing import RawOptions

_SWAPPED_FLIPS = frozenset({5, 6})


class RawDecodeError(Exception):
    """Raised when a RAW file cannot be decoded by LibRaw."""


def decode_raw(path: Path, options: RawOptions | None = None) -> Image.Image:
    """Decode ``path`` with LibRaw and return an upright RGB image."""
    settings = options or RawOptions()
    settings.validate()
    pixels = _postprocess(path, settings)
    return _pixels_to_image(pixels)


def decode_raw_preview(path: Path, options: RawOptions | None = None, allow_thumbnail: bool = True) -> Image.Image:
    """Decode a lightweight RAW preview using an embedded thumbnail or half-size processing."""
    settings = options or RawOptions()
    settings.validate()
    if allow_thumbnail and _uses_default_settings(settings):
        thumbnail = extract_raw_thumbnail(path)
        if thumbnail is not None:
            return thumbnail
    preview_settings = replace(settings, bit_depth=8)
    pixels = _postprocess(path, preview_settings, half_size=True)
    return _pixels_to_image(pixels)


def raw_dimensions(path: Path) -> tuple[int, int]:
    """Return upright decoded RAW dimensions without a full development pass."""
    try:
        with rawpy.imread(str(path)) as raw:
            return _upright_dimensions(raw.sizes)
    except RawDecodeError:
        raise
    except Exception as error:
        raise RawDecodeError(f"{type(error).__name__}: {error}") from error


def extract_raw_thumbnail(path: Path) -> Image.Image | None:
    """Return an embedded RAW thumbnail as an upright Pillow image when available."""
    try:
        with rawpy.imread(str(path)) as raw:
            thumb = raw.extract_thumb()
    except Exception:
        return None
    if thumb.format == rawpy.ThumbFormat.JPEG:
        with BytesIO(thumb.data) as stream:
            image = Image.open(stream)
            return ImageOps.exif_transpose(image).copy()
    if thumb.format == rawpy.ThumbFormat.BITMAP:
        return Image.fromarray(thumb.data, "RGB")
    return None


def _upright_dimensions(sizes: object) -> tuple[int, int]:
    width = getattr(sizes, "iwidth", 0) or getattr(sizes, "width", 0)
    height = getattr(sizes, "iheight", 0) or getattr(sizes, "height", 0)
    if width < 1 or height < 1:
        raise RawDecodeError("RAW image has invalid dimensions")
    if getattr(sizes, "flip", 0) in _SWAPPED_FLIPS:
        return height, width
    return width, height


def _postprocess(path: Path, settings: RawOptions, half_size: bool = False):
    params = _postprocess_params(settings)
    if half_size:
        params["half_size"] = True
    try:
        with rawpy.imread(str(path)) as raw:
            return raw.postprocess(**params)
    except Exception as error:
        raise RawDecodeError(f"{type(error).__name__}: {error}") from error


def _postprocess_params(settings: RawOptions) -> dict[str, object]:
    return {
        "output_bps": settings.bit_depth,
        "output_color": rawpy.ColorSpace.Adobe if settings.color_space == "AdobeRGB" else rawpy.ColorSpace.sRGB,
        "exp_shift": 2**settings.exposure,
        "use_camera_wb": settings.white_balance == "camera",
        "use_auto_wb": settings.white_balance == "auto",
    }


def _uses_default_settings(settings: RawOptions) -> bool:
    return (
        settings.white_balance == "camera"
        and settings.exposure == 0.0
        and settings.color_space == "sRGB"
        and settings.bit_depth == 8
    )


def _pixels_to_image(pixels) -> Image.Image:
    if pixels.dtype.itemsize > 1:
        pixels = (pixels >> 8).astype("uint8")
    return Image.fromarray(pixels, "RGB")
