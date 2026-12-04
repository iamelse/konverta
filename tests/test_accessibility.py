"""Tests for keyboard navigation and accessibility affordances."""

from __future__ import annotations

from PySide6.QtGui import QKeySequence

from app.core.config import AppSettings
from app.core.constants import THEMES_DIR
from app.ui.dialogs.settings_dialog import SettingsDialog
from app.ui.main_window import MainWindow


def test_main_window_registers_common_shortcuts(settings: AppSettings) -> None:
    window = MainWindow(settings)
    registered = [action.shortcut() for action in window._shortcuts]

    for sequence in ("Ctrl+O", "Ctrl+Shift+O", "Ctrl+Return", "Ctrl+H", "Ctrl+,"):
        assert QKeySequence(sequence) in registered


def test_main_window_supports_standard_desktop_resolutions(settings: AppSettings) -> None:
    window = MainWindow(settings)

    assert window.minimumWidth() == 1100
    assert window.minimumHeight() == 700


def test_settings_fields_expose_accessible_names(settings: AppSettings) -> None:
    dialog = SettingsDialog(settings)

    assert dialog.output_dir.accessibleName() == "Default output directory"
    assert dialog.filename_suffix.accessibleName() == "Filename suffix"
    assert dialog.theme_mode.accessibleName() == "Theme"
    assert dialog.max_jobs.accessibleName() == "Maximum concurrent jobs"


def test_themes_include_keyboard_focus_indicators() -> None:
    for theme in ("dark", "light"):
        source = (THEMES_DIR / f"{theme}.qss").read_text(encoding="utf-8")
        assert "QCheckBox::indicator:focus" in source
        assert "QSlider::handle:horizontal:focus" in source
