"""Tests for shared source-to-output dimension calculations."""

from __future__ import annotations

from pathlib import Path

import app.engines.pillow_engine as pillow_engine_module
from app.core.processing import ProcessingOptions, ResizeOptions
from app.core.transform import output_size
from app.services.preview_service import generate_processed_preview
from app.ui.widgets.inspector_sections import ResizeSection


def test_output_size_uses_rotated_source_dimensions() -> None:
    """Locked resize calculations use dimensions after user rotation."""
    resize = ResizeOptions(mode="dimensions", width=40, height=0, lock_aspect=True)

    assert output_size((100, 50), rotation=90, resize=resize) == (40, 80)


def test_preview_and_export_share_output_dimensions(tmp_path: Path, make_image: object) -> None:
    """Preview metadata and export results use the same geometry helper."""
    source = make_image("dimensions.png", (40, 20))
    options = ProcessingOptions(
        fmt="PNG",
        rotation=90,
        resize=ResizeOptions(mode="percent", percent=50),
    )
    expected = output_size((40, 20), rotation=options.rotation, resize=options.resize)

    preview = generate_processed_preview(source, tmp_path, options)
    destination = tmp_path / "exported.png"
    _, width, height = pillow_engine_module.process(source, destination, options)

    assert (preview.width, preview.height) == expected
    assert (width, height) == expected


def test_inspector_output_label_accounts_for_rotation(qapp: object) -> None:
    """The inspector reports output dimensions for rotated source images."""
    del qapp
    section = ResizeSection()
    section.set_original_dimensions(100, 50, 90)

    section.set_options(ResizeOptions(mode="dimensions", width=40, height=0, lock_aspect=True))

    assert section._output_label.text() == "Output: 40 × 80 px"


def test_target_size_never_enlarges_source() -> None:
    """Requested dimensions are clamped to the upright source dimensions."""
    resize = ResizeOptions(mode="dimensions", width=4000, height=3000, lock_aspect=False)

    assert resize.target_size(100, 50) == (100, 50)
    assert ResizeOptions(mode="percent", percent=100).target_size(100, 50) == (100, 50)


def test_locked_resize_keeps_aspect_when_clamped() -> None:
    """Clamping an oversized width still preserves the source aspect ratio."""
    resize = ResizeOptions(mode="dimensions", width=4000, height=0, lock_aspect=True)

    assert output_size((50, 100), rotation=0, resize=resize) == (50, 100)


def test_export_engine_does_not_upscale(tmp_path: Path, make_image: object) -> None:
    """The export path applies the same no-upscale rule as previews."""
    source = make_image("small.png", (32, 24))
    destination = tmp_path / "exported.png"

    _, width, height = pillow_engine_module.process(source, destination, ProcessingOptions())

    assert (width, height) == (32, 24)


def test_resize_section_clamps_and_warns(qapp: object) -> None:
    """The inspector clamps oversized values and explains why."""
    del qapp
    section = ResizeSection()
    section.set_original_dimensions(100, 50)

    section.set_options(ResizeOptions(mode="dimensions", width=4000, height=3000, lock_aspect=False))

    assert section._width.text() == "100"
    assert section._height.text() == "50"
    assert section.options.width == 100
    assert section.options.height == 50
    assert not section._validation.isHidden()
    assert section._validation.text() == "Output dimensions cannot exceed the original image dimensions."
