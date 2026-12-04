"""Shared pytest fixtures for Konverta tests."""

from __future__ import annotations

import os
from collections.abc import Callable
from dataclasses import dataclass
from pathlib import Path

import pytest
from PIL import Image
from PySide6.QtCore import QSettings
from PySide6.QtWidgets import QApplication

from app.core.config import AppSettings
from app.core.processing import ProcessingOptions
from app.ui.widgets.file_table import QueueFile


@dataclass(slots=True)
class SignalRecorder:
    """Collect emitted signal arguments for direct worker tests."""

    calls: list[tuple[object, ...]]

    def __init__(self) -> None:
        self.calls = []

    def __call__(self, *args: object) -> None:
        self.calls.append(args)


@pytest.fixture
def qapp() -> QApplication:
    """Provide one offscreen QApplication for Qt object tests."""
    os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
    app = QApplication.instance()
    if app is None:
        app = QApplication([])
    assert isinstance(app, QApplication)
    return app


@pytest.fixture
def settings(qapp: QApplication, tmp_path: Path) -> AppSettings:
    """Provide isolated QSettings-backed application settings."""
    del qapp
    QSettings.setDefaultFormat(QSettings.Format.IniFormat)
    QSettings.setPath(QSettings.Format.IniFormat, QSettings.Scope.UserScope, str(tmp_path))
    return AppSettings()


@pytest.fixture
def recorder() -> SignalRecorder:
    """Provide an empty signal recorder."""
    return SignalRecorder()


@pytest.fixture
def make_image(tmp_path: Path) -> Callable[[str, tuple[int, int], tuple[int, int, int]], Path]:
    """Provide a factory that creates small temporary PNG images."""

    def create(name: str, size: tuple[int, int] = (32, 24), color: tuple[int, int, int] = (20, 40, 60)) -> Path:
        path = tmp_path / name
        Image.new("RGB", size, color).save(path, format="PNG")
        return path

    return create


@pytest.fixture
def make_queue_file() -> Callable[[Path], QueueFile]:
    """Provide a factory for simple queue entries."""

    def create(path: Path) -> QueueFile:
        return QueueFile(
            name=path.name,
            ext="PNG",
            dims="32 × 24 px",
            width=32,
            height=24,
            original_mb=0.01,
            thumbnail=None,
            source=path,
        )

    return create


@pytest.fixture
def options() -> ProcessingOptions:
    """Provide a valid default export configuration for tests."""
    return ProcessingOptions()
