"""Tests for fit-to-viewport scaling in the preview pane."""

from __future__ import annotations

from pathlib import Path

import pytest
from PySide6.QtCore import Qt
from PySide6.QtGui import QPixmap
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


def test_fit_does_not_enlarge_small_previews(qapp: object, make_image: object) -> None:
    """Small images stay at native size in fit mode."""
    pane = make_pane(qapp)
    source: Path = make_image("small.png", (32, 24))
    pixmap = QPixmap(str(source))

    pane.set_processed_preview(source)

    assert pane.is_fit()
    assert pane.fit_factor() == pytest.approx(pane.devicePixelRatioF())
    assert pane._image_label.size() == pixmap.size()


def test_fit_downscales_large_previews_without_distortion(qapp: object, make_image: object) -> None:
    """Large images shrink to the viewport and remain centered and proportional."""
    pane = make_pane(qapp)
    source: Path = make_image("large.png", (800, 600))
    pixmap = QPixmap(str(source))

    pane.set_processed_preview(source)

    scale = pane.fit_factor() / pane.devicePixelRatioF()
    label = pane._image_label
    assert scale < 1.0
    assert label.width() < pixmap.width()
    assert label.width() <= pane._scroll_area.viewport().width()
    assert label.height() <= pane._scroll_area.viewport().height()
    assert abs(label.width() / label.height() - 800 / 600) < 0.02
    assert pane._scroll_area.alignment() & Qt.AlignmentFlag.AlignCenter


def test_resize_recalculates_fit_scale(qapp: object, make_image: object) -> None:
    """A smaller viewport produces a smaller fitted image."""
    pane = make_pane(qapp)
    source: Path = make_image("resize.png", (800, 600))

    pane.set_processed_preview(source)
    before = pane._image_label.width()

    pane.resize(240, 200)
    QApplication.processEvents()

    assert pane._image_label.width() < before


def test_manual_zoom_remains_independent_of_fit(qapp: object, make_image: object) -> None:
    """Manual zoom can enlarge small images and fit restores native size."""
    pane = make_pane(qapp)
    source: Path = make_image("zoom.png", (32, 24))
    pixmap = QPixmap(str(source))

    pane.set_processed_preview(source)
    pane.set_zoom(2.0)

    assert not pane.is_fit()
    assert pane.zoom() == 2.0
    assert pane._image_label.width() == round(pixmap.width() * 2.0 / pane.devicePixelRatioF())

    pane.set_fit()

    assert pane.is_fit()
    assert pane._image_label.width() == pixmap.width()
