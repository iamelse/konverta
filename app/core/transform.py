"""Shared visual transformation helpers used by preview and export pipelines."""

from __future__ import annotations

from PIL import Image

from app.core.processing import ROTATIONS, ProcessingOptions, ResizeOptions, rotated_size

_ROTATE_TRANSPOSE = {
    90: Image.Transpose.ROTATE_90,
    180: Image.Transpose.ROTATE_180,
    270: Image.Transpose.ROTATE_270,
}


def apply_rotation(image: Image.Image, rotation: int) -> Image.Image:
    """Apply a user rotation after EXIF orientation has been corrected."""
    if rotation not in ROTATIONS:
        raise ValueError(f"Unsupported rotation: {rotation!r}")
    if rotation == 0:
        return image
    return image.transpose(_ROTATE_TRANSPOSE[rotation])


def fit_within(width: int, height: int, max_width: int, max_height: int) -> tuple[int, int]:
    """Scale dimensions to fit a bounding box without enlarging them."""
    if width < 1 or height < 1:
        raise ValueError("Source dimensions must be positive")
    if max_width < 1 or max_height < 1:
        raise ValueError("Bounding dimensions must be positive")
    scale = min(1.0, max_width / width, max_height / height)
    return max(1, round(width * scale)), max(1, round(height * scale))


def output_size(
    size: tuple[int, int],
    *,
    rotation: int,
    resize: ResizeOptions,
) -> tuple[int, int]:
    """Return export dimensions for upright source dimensions and user settings."""
    rotated_width, rotated_height = rotated_size(size[0], size[1], rotation)
    return resize.target_size(rotated_width, rotated_height)


def preview_size(width: int, height: int, options: ProcessingOptions, maximum: tuple[int, int]) -> tuple[int, int]:
    """Return the visual preview dimensions for full-resolution source dimensions."""
    target_width, target_height = output_size(
        (width, height),
        rotation=options.rotation,
        resize=options.resize,
    )
    return fit_within(target_width, target_height, *maximum)
