"""Tests for preview lifecycle states and display-size budgeting."""

from __future__ import annotations

from pathlib import Path

from PySide6.QtWidgets import QApplication

from app.ui.widgets.preview_pane import PreviewPane


def make_pane(qapp: object, size: tuple[int, int] = (400, 300)) -> PreviewPane:
    """Create a visible preview pane with a predictable viewport."""
    del qapp
    pane = PreviewPane()
    pane.resize(*size)
    pane.show()
    QApplication.processEvents()
    return pane


def test_preview_state_transitions_and_retry(qapp: object, make_image: object) -> None:
    """Loading, loaded, and error states are explicit and recoverable."""
    pane = make_pane(qapp)
    assert pane.preview_state == "idle"

    pane.set_loading("Loading preview…", keep_existing=False)
    assert pane.preview_state == "loading"
    assert pane._placeholder.isVisible()
    assert pane._placeholder._spinner.isVisible()

    source: Path = make_image("loaded.png", (64, 48))
    pane.set_processed_preview(source)
    assert pane.preview_state == "loaded"
    assert pane._image_label.isVisible()
    assert not pane._placeholder.isVisible()

    pane.set_error("Preview unavailable", retry=True)
    assert pane.preview_state == "error"
    assert pane._placeholder.isVisible()
    assert pane._placeholder._retry.isVisible()
    assert pane._placeholder._message.text() == "Preview unavailable"

    retries: list[bool] = []
    pane.retry_requested.connect(lambda: retries.append(True))
    pane._placeholder._retry.click()
    assert retries == [True]


def test_loading_for_refresh_keeps_valid_preview_visible(qapp: object, make_image: object) -> None:
    """Regenerating a preview does not blank an image that is still valid."""
    pane = make_pane(qapp)
    source: Path = make_image("refresh.png", (64, 48))
    pane.set_processed_preview(source)

    pane.set_loading("Generating preview…", keep_existing=True)

    assert pane.preview_state == "loading"
    assert pane._image_label.isVisible()
    assert not pane._placeholder.isVisible()


def test_requested_pixel_size_scales_with_dpr(qapp: object) -> None:
    """The preview pixel budget respects the viewport and device pixel ratio."""
    pane = make_pane(qapp)
    width, height = pane.requested_pixel_size()
    ratio = pane.devicePixelRatioF()

    assert width >= max(640, round((400 - 24) * ratio))
    assert height >= max(400, round((300 - 24) * ratio))
    assert width <= 1920
    assert height <= 1440
