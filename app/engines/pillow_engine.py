"""Pillow-backed decoding, resizing, encoding, and metadata handling."""

from __future__ import annotations

import os
import tempfile
from collections.abc import Callable
from pathlib import Path

from PIL import Image, ImageOps, features
from PIL.ExifTags import TAGS

from app.core.constants import RAW_EXTENSIONS
from app.core.processing import LOSSY_FORMATS, ProcessingOptions
from app.core.transform import apply_rotation
from app.engines.raw_engine import decode_raw

_PIL_FORMATS: dict[str, str] = {
    "JPEG": "JPEG",
    "PNG": "PNG",
    "WebP": "WEBP",
    "AVIF": "AVIF",
    "TIFF": "TIFF",
    "BMP": "BMP",
    "HEIC": "HEIF",
}
_TIFF_COMPRESSION: dict[str, str] = {
    "none": "",
    "deflate": "tiff_deflate",
    "lzw": "tiff_lzw",
    "packbits": "packbits",
}
_NO_METADATA_FORMATS = frozenset({"BMP"})
_EXIF_IFD = 34665
_GPS_IFD = 34853
_ORIENTATION = 274
_CAMERA_HINTS = (
    "make",
    "model",
    "lens",
    "exposure",
    "aperture",
    "shutter",
    "iso",
    "focal",
    "flash",
    "meter",
    "whitebalance",
    "digitalzoom",
)
_plugins_registered = False


def available_formats() -> dict[str, bool]:
    """Report which destination formats have a usable encoder."""
    _ensure_plugins()
    return {
        "JPEG": features.check("jpg"),
        "PNG": features.check("zlib"),
        "WebP": features.check("webp"),
        "AVIF": features.check("avif"),
        "TIFF": features.check("libtiff"),
        "BMP": True,
        "HEIC": ".heic" in Image.registered_extensions(),
    }


def ensure_plugins() -> None:
    """Register optional Pillow codec plugins used by Konverta."""
    _ensure_plugins()


def decode(path: Path, options: ProcessingOptions | None = None) -> Image.Image:
    """Decode ``path`` into an upright Pillow image."""
    _ensure_plugins()
    if path.suffix.lower() in RAW_EXTENSIONS:
        image = decode_raw(path, options.raw if options is not None else None)
    else:
        with Image.open(path) as source:
            source.load()
            image = ImageOps.exif_transpose(source).copy()
    rotation = options.rotation if options is not None else 0
    return apply_rotation(image, rotation)


def process(
    source: Path,
    destination: Path,
    options: ProcessingOptions,
    cancellation: Callable[[], None] | None = None,
) -> tuple[int, int, int]:
    """Decode, resize, and atomically encode ``source`` for export."""
    if cancellation is not None:
        cancellation()
    options.validate()
    image = decode(source, options)
    if cancellation is not None:
        cancellation()
    width, height = options.resize.target_size(*image.size)
    if width > image.width or height > image.height:
        raise ValueError("Output dimensions cannot exceed the original image dimensions.")
    if (width, height) != image.size:
        image = image.resize((width, height), Image.Resampling.LANCZOS)
    encode_atomic(image, destination, options, cancellation)
    return destination.stat().st_size, width, height


def encode(image: Image.Image, destination: Path, options: ProcessingOptions) -> None:
    """Encode ``image`` to ``destination`` using format-aware save options."""
    _ensure_plugins()
    fmt = _PIL_FORMATS[options.fmt]
    prepared = _prepare_image(image, options)
    kwargs: dict[str, object] = _save_options(options)
    if fmt not in _NO_METADATA_FORMATS:
        kwargs.update(_metadata_kwargs(image, options))
    prepared.save(destination, format=fmt, **kwargs)


def encode_atomic(
    image: Image.Image,
    destination: Path,
    options: ProcessingOptions,
    cancellation: Callable[[], None] | None = None,
) -> None:
    """Encode through a temporary file and replace ``destination`` only on success."""
    destination.parent.mkdir(parents=True, exist_ok=True)
    descriptor, temporary_name = tempfile.mkstemp(
        prefix=f".{destination.stem}.",
        suffix=destination.suffix,
        dir=destination.parent,
    )
    os.close(descriptor)
    temporary = Path(temporary_name)
    try:
        if cancellation is not None:
            cancellation()
        encode(image, temporary, options)
        if cancellation is not None:
            cancellation()
        os.replace(temporary, destination)
    except Exception:
        temporary.unlink(missing_ok=True)
        raise


def _ensure_plugins() -> None:
    global _plugins_registered
    if _plugins_registered:
        return
    try:
        import pillow_heif
    except ImportError:
        pass
    else:
        pillow_heif.register_heif_opener()
    _plugins_registered = True


def _prepare_image(image: Image.Image, options: ProcessingOptions) -> Image.Image:
    if options.fmt in {"PNG", "TIFF"}:
        return image.copy()
    if image.mode in {"RGBA", "LA", "P"} and "transparency" in image.info:
        rgba = image.convert("RGBA")
        background = Image.new("RGB", rgba.size, "white")
        background.paste(rgba, mask=rgba.getchannel("A"))
        return background
    return image.convert("RGB")


def _save_options(options: ProcessingOptions) -> dict[str, object]:
    kwargs: dict[str, object] = {}
    if options.fmt in LOSSY_FORMATS:
        kwargs["quality"] = options.quality
    if options.fmt == "PNG":
        kwargs["optimize"] = True
        kwargs["compress_level"] = options.png_effort
    if options.fmt == "WebP":
        kwargs["method"] = 6
    if options.fmt == "AVIF":
        kwargs["speed"] = 6
    if options.fmt == "TIFF":
        compression = _TIFF_COMPRESSION[options.tiff_compression]
        if compression:
            kwargs["compression"] = compression
    return kwargs


def _metadata_kwargs(image: Image.Image, options: ProcessingOptions) -> dict[str, object]:
    kwargs: dict[str, object] = {}
    exif = _filtered_exif(image, options)
    if exif is not None:
        try:
            payload = exif.tobytes()
        except Exception:
            payload = b""
        if payload:
            kwargs["exif"] = payload
    if options.metadata.include("icc"):
        profile = image.info.get("icc_profile")
        if profile:
            kwargs["icc_profile"] = profile
    return kwargs


def _filtered_exif(image: Image.Image, options: ProcessingOptions) -> Image.Exif | None:
    source = image.getexif()
    if not source or not options.metadata.preserve_exif:
        return None
    if options.metadata.policy == "all":
        source[_ORIENTATION] = 1
        return source

    filtered = Image.Exif()
    for tag, value in source.items():
        if tag == _ORIENTATION:
            continue
        if tag == _GPS_IFD:
            continue
        category = _tag_category(tag)
        if category and options.metadata.include(category):
            filtered[tag] = value

    exif_ifd = {
        tag: value
        for tag, value in source.get_ifd(_EXIF_IFD).items()
        if (category := _tag_category(tag)) and options.metadata.include(category)
    }
    if exif_ifd:
        filtered.get_ifd(_EXIF_IFD).update(exif_ifd)
    if options.metadata.include("gps"):
        gps_ifd = source.get_ifd(_GPS_IFD)
        if gps_ifd:
            filtered.get_ifd(_GPS_IFD).update(gps_ifd)

    if not filtered.keys() and not exif_ifd and not filtered.get_ifd(_GPS_IFD):
        return None
    filtered[_ORIENTATION] = 1
    return filtered


def _tag_category(tag: int) -> str | None:
    name = TAGS.get(tag, "").lower()
    if "date" in name or "time" in name:
        return "date_time"
    if any(hint in name for hint in _CAMERA_HINTS):
        return "camera"
    return None
