"""Lightweight preview generation that never writes into source folders."""

from __future__ import annotations

import contextlib
import hashlib
from collections.abc import Callable
from dataclasses import dataclass
from pathlib import Path

from PIL import Image, ImageOps

from app.core.cancellation import CancelledError
from app.core.constants import RAW_EXTENSIONS
from app.core.processing import ProcessingOptions, rotated_size
from app.core.transform import apply_rotation, fit_within, preview_size
from app.engines.pillow_engine import ensure_plugins
from app.engines.raw_engine import decode_raw_preview, raw_dimensions

DEFAULT_PREVIEW_SIZE = (960, 600)
MAX_PREVIEW_SIZE = (1920, 1440)
_PREVIEW_SIZE = DEFAULT_PREVIEW_SIZE
_THUMBNAIL_SIZE = (480, 320)
_PREVIEW_VERSION = 3
_THUMBNAIL_VERSION = 3
_PREVIEW_FORMAT = "PNG"


@dataclass(slots=True)
class PreviewResult:
    """Outcome of generating a processed preview."""

    path: Path | None
    width: int
    height: int
    error: str = ""


def preview_cache_key(
    source: Path,
    options: ProcessingOptions,
    thumbnail: Path | None = None,
    maximum: tuple[int, int] | None = None,
) -> str:
    """Build a deterministic key from source identity and visual preview options."""
    parts = [
        str(source.resolve()),
        str(source.stat().st_mtime_ns),
        repr(_visual_options(options)),
        repr(_normalise_maximum(maximum)),
        str(_PREVIEW_VERSION),
    ]
    if thumbnail is not None and thumbnail.is_file():
        parts.extend([str(thumbnail.resolve()), str(thumbnail.stat().st_mtime_ns)])
    return "|".join(parts)


def generate_thumbnail(source: Path, directory: Path) -> Path | None:
    """Create or reuse a small upright JPEG thumbnail in ``directory``."""
    try:
        directory.mkdir(parents=True, exist_ok=True)
        key = "|".join(
            [
                "thumbnail",
                str(source.resolve()),
                str(source.stat().st_mtime_ns),
                repr(_THUMBNAIL_SIZE),
                str(_THUMBNAIL_VERSION),
            ]
        )
        destination = _cache_path(directory, key, ".jpg")
        if destination.is_file():
            return destination
        image = _decode_image(source, None, None)
        size = fit_within(*image.size, *_THUMBNAIL_SIZE)
        if size != image.size:
            image = image.resize(size, Image.Resampling.LANCZOS)
        if image.mode not in {"RGB", "L"}:
            image = image.convert("RGB")
        image.save(destination, format="JPEG", quality=90, subsampling=0, optimize=True)
    except Exception:
        return None
    return destination


def generate_processed_preview(
    source: Path,
    directory: Path,
    options: ProcessingOptions,
    thumbnail: Path | None = None,
    cancellation: Callable[[], None] | None = None,
    maximum: tuple[int, int] | None = None,
) -> PreviewResult:
    """Generate a display-ready preview using the lightweight preview pipeline."""
    try:
        if cancellation is not None:
            cancellation()
        limit = _normalise_maximum(maximum)
        key = preview_cache_key(source, options, thumbnail, limit)
        destination = _cache_path(directory, key, ".png")
        if destination.is_file():
            with Image.open(destination) as cached:
                return PreviewResult(destination, cached.width, cached.height)

        if cancellation is not None:
            cancellation()
        width, height = _source_dimensions(source)
        target = preview_size(width, height, options, limit)
        if cancellation is not None:
            cancellation()
        image = _decode_image(source, options, thumbnail, target)
        if cancellation is not None:
            cancellation()
        expected = rotated_size(width, height, options.rotation)
        if source.suffix.lower() in RAW_EXTENSIONS and (
            not _aspect_matches(image.size, expected) or _is_too_small(image.size, target)
        ):
            image = decode_raw_preview(source, options.raw, allow_thumbnail=False)
            image = apply_rotation(image, options.rotation)
        if image.size != target:
            image = image.resize(target, Image.Resampling.LANCZOS)
        if cancellation is not None:
            cancellation()
        destination.parent.mkdir(parents=True, exist_ok=True)
        image.save(destination, format=_PREVIEW_FORMAT)
        return PreviewResult(destination, target[0], target[1])
    except CancelledError:
        raise
    except Exception as error:
        return PreviewResult(None, 0, 0, f"{type(error).__name__}: {error}")


def _visual_options(options: ProcessingOptions) -> tuple[object, ...]:
    resize = options.resize
    raw = options.raw
    return (
        options.rotation,
        resize.mode,
        resize.width,
        resize.height,
        resize.percent,
        resize.lock_aspect,
        raw.white_balance,
        raw.exposure,
        raw.color_space,
        raw.bit_depth,
    )


def _cache_path(directory: Path, key: str, suffix: str) -> Path:
    digest = hashlib.sha1(key.encode("utf-8")).hexdigest()[:16]
    return directory / f"{digest}{suffix}"


def _normalise_maximum(maximum: tuple[int, int] | None) -> tuple[int, int]:
    if maximum is None:
        return _PREVIEW_SIZE
    width, height = int(maximum[0]), int(maximum[1])
    if width < 1 or height < 1:
        raise ValueError("Preview dimensions must be positive")
    return min(width, MAX_PREVIEW_SIZE[0]), min(height, MAX_PREVIEW_SIZE[1])


def _source_dimensions(source: Path) -> tuple[int, int]:
    if source.suffix.lower() in RAW_EXTENSIONS:
        return raw_dimensions(source)
    ensure_plugins()
    with Image.open(source) as image:
        return ImageOps.exif_transpose(image).size


def _decode_image(
    source: Path,
    options: ProcessingOptions | None,
    thumbnail: Path | None,
    target: tuple[int, int] | None = None,
) -> Image.Image:
    if source.suffix.lower() in RAW_EXTENSIONS:
        image = decode_raw_preview(source, options.raw if options is not None else None)
    elif thumbnail is not None and (target is None or _thumbnail_is_usable(thumbnail, source, target)):
        with Image.open(thumbnail) as cached:
            image = cached.copy()
    else:
        image = _decode_raster_source(source, target or _PREVIEW_SIZE)
    if options is not None:
        image = apply_rotation(image, options.rotation)
    return image


def _decode_raster_source(source: Path, target: tuple[int, int] = _PREVIEW_SIZE) -> Image.Image:
    ensure_plugins()
    with Image.open(source) as image:
        with contextlib.suppress(AttributeError, OSError, ValueError):
            image.draft("RGB", target)
        image.load()
        return ImageOps.exif_transpose(image).copy()


def _thumbnail_is_usable(thumbnail: Path, source: Path, target: tuple[int, int]) -> bool:
    try:
        with Image.open(thumbnail) as cached:
            width, height = cached.size
        return (
            width >= target[0]
            and height >= target[1]
            and thumbnail.stat().st_mtime_ns >= source.stat().st_mtime_ns
        )
    except (OSError, ValueError):
        return False


def _aspect_matches(actual: tuple[int, int], expected: tuple[int, int], tolerance: float = 0.05) -> bool:
    if actual[1] < 1 or expected[1] < 1:
        return False
    actual_ratio = actual[0] / actual[1]
    expected_ratio = expected[0] / expected[1]
    return abs(actual_ratio - expected_ratio) <= expected_ratio * tolerance


def _is_too_small(actual: tuple[int, int], target: tuple[int, int]) -> bool:
    return actual[0] < target[0] or actual[1] < target[1]
