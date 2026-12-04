"""Tests for the lightweight Konverta preview pipeline."""

from __future__ import annotations

from pathlib import Path

from PIL import Image

import app.engines.pillow_engine as pillow_engine_module
import app.services.preview_service as preview_service_module
from app.core.processing import ProcessingOptions, ResizeOptions, rotated_size
from app.core.transform import preview_size
from app.services.preview_service import generate_processed_preview, generate_thumbnail


def test_preview_does_not_call_full_export_pipeline(
    tmp_path: Path,
    monkeypatch: object,
    make_image: object,
    options: ProcessingOptions,
) -> None:
    """Preview generation must not invoke the full-resolution export function."""

    def forbidden(*args: object, **kwargs: object) -> object:
        raise AssertionError("full export pipeline was called")

    monkeypatch.setattr(pillow_engine_module, "process", forbidden)
    source = make_image("preview.png")
    result = generate_processed_preview(source, tmp_path, options)

    assert result.error == ""
    assert result.path is not None
    assert result.path.exists()


def test_preview_uses_shared_rotation_and_resize_rules(
    tmp_path: Path,
    make_image: object,
) -> None:
    """Processed preview dimensions match the shared export transformation rules."""
    source: Path = make_image("rotate.png", (40, 20))
    options = ProcessingOptions(
        fmt="WebP",
        rotation=90,
        resize=ResizeOptions(mode="percent", percent=50),
    )
    result = generate_processed_preview(source, tmp_path, options)

    rotated = rotated_size(40, 20, options.rotation)
    expected = options.resize.target_size(*rotated)
    assert result.path is not None
    with Image.open(result.path) as image:
        assert image.size == expected
    assert (result.width, result.height) == expected


def test_preview_cache_is_reused_for_unchanged_visual_options(
    tmp_path: Path,
    monkeypatch: object,
    make_image: object,
    options: ProcessingOptions,
) -> None:
    """A second identical request reuses the cached preview."""
    source = make_image("cached.png")
    calls: list[object] = []
    original = preview_service_module._decode_image

    def counting_decode(*args: object) -> object:
        calls.append(args)
        return original(*args)

    monkeypatch.setattr(preview_service_module, "_decode_image", counting_decode)

    first = generate_processed_preview(source, tmp_path, options)
    second = generate_processed_preview(source, tmp_path, options)

    assert first.path == second.path
    assert len(calls) == 1


def test_raw_preview_uses_reduced_resolution_path(
    tmp_path: Path,
    monkeypatch: object,
    make_image: object,
) -> None:
    """RAW previews use lightweight decoding and maintain output aspect ratio."""
    source = make_image("reduced.arw", (32, 24))
    options = ProcessingOptions(
        fmt="WebP",
        resize=ResizeOptions(mode="percent", percent=25),
    )
    calls: list[bool] = []

    def fake_dimensions(path: Path) -> tuple[int, int]:
        del path
        return 4000, 3000

    def fake_raw_decode(
        path: Path,
        raw_options: object = None,
        allow_thumbnail: bool = True,
    ) -> Image.Image:
        del path, raw_options
        calls.append(allow_thumbnail)
        return Image.new("RGB", (200, 150), (10, 20, 30))

    monkeypatch.setattr(preview_service_module, "_source_dimensions", fake_dimensions)
    monkeypatch.setattr(preview_service_module, "decode_raw_preview", fake_raw_decode)

    result = generate_processed_preview(source, tmp_path, options)

    expected = preview_size(4000, 3000, options, preview_service_module._PREVIEW_SIZE)
    assert calls == [True, False]
    assert (result.width, result.height) == expected
    assert result.error == ""


def test_preview_avoids_upscaling_import_thumbnail(
    tmp_path: Path,
    monkeypatch: object,
    make_image: object,
    options: ProcessingOptions,
) -> None:
    """A display preview decodes the source when the thumbnail is too small."""
    source: Path = make_image("sharp.png", (1600, 1000))
    thumbnail = generate_thumbnail(source, tmp_path / "thumbs")
    assert thumbnail is not None
    calls: list[object] = []
    original = preview_service_module._decode_raster_source

    def counting_decode(*args: object) -> object:
        calls.append(args)
        return original(*args)

    monkeypatch.setattr(preview_service_module, "_decode_raster_source", counting_decode)

    result = generate_processed_preview(
        source,
        tmp_path,
        options,
        thumbnail=thumbnail,
        maximum=(960, 600),
    )

    assert len(calls) == 1
    assert (result.width, result.height) == (960, 600)


def test_preview_cache_is_separate_for_each_display_size(
    tmp_path: Path,
    make_image: object,
    options: ProcessingOptions,
) -> None:
    """A viewport/DPR change produces a cache entry for the new pixel budget."""
    source: Path = make_image("sized.png", (1600, 1000))

    small = generate_processed_preview(source, tmp_path, options, maximum=(320, 200))
    large = generate_processed_preview(source, tmp_path, options, maximum=(960, 600))

    assert small.path is not None and large.path is not None
    assert small.path != large.path
    assert (small.width, small.height) == (320, 200)
    assert (large.width, large.height) == (960, 600)
