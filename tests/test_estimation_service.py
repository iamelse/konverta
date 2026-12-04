"""Tests for the shared size-estimation service."""

from __future__ import annotations

from app.core.processing import ProcessingOptions, ResizeOptions
from app.services.estimation_service import EstimationService
from app.ui.widgets.file_table import QueueFile


def make_file(**changes: object) -> QueueFile:
    """Build a queue entry for estimation tests."""
    values: dict[str, object] = {
        "name": "sample.png",
        "ext": "PNG",
        "dims": "100 × 50 px",
        "width": 100,
        "height": 50,
        "original_mb": 10.0,
        "thumbnail": None,
    }
    values.update(changes)
    return QueueFile(**values)  # type: ignore[arg-type]


def test_actual_output_bytes_take_precedence() -> None:
    """An exported file's real size replaces the heuristic estimate."""
    file = make_file(output_bytes=1024 * 1024)
    estimate = EstimationService().estimate_file(file, ProcessingOptions())

    assert estimate.mb == 1.0
    assert estimate.is_actual
    assert estimate.label == "output"


def test_resize_reduces_estimated_size() -> None:
    """Smaller target dimensions produce a smaller estimate."""
    service = EstimationService()
    file = make_file()
    full = ProcessingOptions(resize=ResizeOptions(mode="percent", percent=100))
    half = ProcessingOptions(resize=ResizeOptions(mode="percent", percent=50))

    assert service.estimate_file(file, half).mb < service.estimate_file(file, full).mb


def test_rotation_is_included_in_pixel_ratio() -> None:
    """Rotation changes how fixed output dimensions affect the estimate."""
    service = EstimationService()
    file = make_file()
    resize = ResizeOptions(mode="dimensions", width=40, height=0, lock_aspect=True)
    upright = ProcessingOptions(resize=resize)
    rotated = ProcessingOptions(rotation=90, resize=resize)

    assert service.estimate_file(file, rotated).mb > service.estimate_file(file, upright).mb
