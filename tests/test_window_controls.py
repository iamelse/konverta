"""Tests for window-control state synchronization."""

from __future__ import annotations

from PySide6.QtCore import QEvent, QPointF, Qt
from PySide6.QtGui import QCloseEvent, QEnterEvent
from PySide6.QtTest import QTest
from PySide6.QtWidgets import QApplication, QDialog, QGraphicsDropShadowEffect, QLabel, QWidget

import app.ui.main_window as main_window_module
from app.core.config import AppSettings
from app.core.constants import APP_VERSION, THEMES_DIR
from app.ui.dialogs.confirm_dialog import ConfirmDialog
from app.ui.main_window import MainWindow


def test_maximize_control_tracks_button_and_native_window_state(settings: AppSettings) -> None:
    window = MainWindow(settings)
    button = window.title_bar._maximize

    window.showNormal()
    QApplication.processEvents()
    assert not window.isMaximized()
    assert button.property("glyphName") == "maximize"
    assert button.toolTip() == "Maximize"
    assert button.accessibleName() == "Maximize"
    assert not button.icon().isNull()

    QTest.mouseClick(button, Qt.MouseButton.LeftButton)
    QApplication.processEvents()
    assert window.isMaximized()
    assert button.property("glyphName") == "restore"
    assert button.toolTip() == "Restore Down"
    assert button.accessibleName() == "Restore Down"

    window.showNormal()
    QApplication.processEvents()
    assert not window.isMaximized()
    assert button.property("glyphName") == "maximize"
    assert button.toolTip() == "Maximize"

    window.showMaximized()
    QApplication.processEvents()
    assert window.isMaximized()
    assert button.property("glyphName") == "restore"
    assert button.toolTip() == "Restore Down"


def test_title_bar_uses_dynamic_version_without_local_badge(settings: AppSettings) -> None:
    window = MainWindow(settings)

    assert window.findChild(QWidget, "LocalBadge") is None
    subtitle = window.findChild(QLabel, "AppSubtitle")
    assert subtitle is not None
    assert subtitle.text() == f"Your Local Image Converter v{APP_VERSION}"


def test_close_button_icon_turns_white_only_on_hover(settings: AppSettings) -> None:
    window = MainWindow(settings)
    button = window.title_bar._close

    assert button.property("glyphTone") == "default"
    assert button.toolTip() == "Close window"
    assert not button.icon().isNull()

    button.enterEvent(QEnterEvent(QPointF(0, 0), QPointF(0, 0), QPointF(0, 0)))
    assert button.property("glyphTone") == "on-error-solid"

    button.leaveEvent(QEvent(QEvent.Type.Leave))
    assert button.property("glyphTone") == "default"


def test_confirm_dialog_matches_export_overlay_pattern() -> None:
    dialog = ConfirmDialog("Confirm close", "Are you sure you want to close Konverta?", "Close")

    assert dialog.windowModality() == Qt.WindowModality.ApplicationModal
    assert dialog.isModal()
    assert dialog.cancel_button.text() == "Cancel"
    assert dialog.confirm_button.text() == "Close"
    assert dialog.cancel_button.property("variant") == "ghost"
    assert dialog.confirm_button.property("variant") == "primary"


def test_close_confirmation_can_cancel(monkeypatch: object, settings: AppSettings) -> None:
    dialogs: list[ConfirmDialog] = []

    def fake_exec(self: ConfirmDialog) -> QDialog.DialogCode:
        dialogs.append(self)
        return QDialog.DialogCode.Rejected

    monkeypatch.setattr(main_window_module.ConfirmDialog, "exec", fake_exec)
    window = MainWindow(settings)
    event = QCloseEvent()
    event.setAccepted(False)

    window.closeEvent(event)

    assert not event.isAccepted()
    assert not window._closing
    assert dialogs[0].windowTitle() == "Confirm close"
    assert dialogs[0].cancel_button.objectName() == "ConfirmCancelButton"


def test_close_confirmation_accepts(monkeypatch: object, settings: AppSettings) -> None:
    monkeypatch.setattr(
        main_window_module.ConfirmDialog,
        "exec",
        lambda self: QDialog.DialogCode.Accepted,
    )
    window = MainWindow(settings)
    event = QCloseEvent()
    event.setAccepted(False)

    window.closeEvent(event)

    assert event.isAccepted()
    assert window._closing


def test_windowed_chrome_uses_translucent_frame_and_shadow_surface(settings: AppSettings) -> None:
    window = MainWindow(settings)

    assert window.testAttribute(Qt.WidgetAttribute.WA_TranslucentBackground)
    assert window.centralWidget().objectName() == "WindowFrame"
    margins = window.centralWidget().layout().contentsMargins()
    assert (margins.left(), margins.top(), margins.right(), margins.bottom()) == (16, 16, 16, 16)

    root = window.findChild(QWidget, "Root")
    assert root is not None
    assert root.property("windowState") == "windowed"
    assert root.graphicsEffect() is None

    surface = window.findChild(QWidget, "WindowSurface")
    assert surface is not None
    effect = surface.graphicsEffect()
    assert isinstance(effect, QGraphicsDropShadowEffect)
    assert effect.blurRadius() == 16
    assert effect.offset().y() == 4


def test_maximized_chrome_removes_shadow_and_frame_margin(settings: AppSettings) -> None:
    window = MainWindow(settings)
    root = window.findChild(QWidget, "Root")
    surface = window.findChild(QWidget, "WindowSurface")
    assert root is not None
    assert surface is not None

    window.showMaximized()
    QApplication.processEvents()

    assert root.property("windowState") == "maximized"
    assert surface.graphicsEffect() is None
    margins = window.centralWidget().layout().contentsMargins()
    assert (margins.left(), margins.top(), margins.right(), margins.bottom()) == (0, 0, 0, 0)

    window.showNormal()
    QApplication.processEvents()

    assert root.property("windowState") == "windowed"
    assert isinstance(surface.graphicsEffect(), QGraphicsDropShadowEffect)


def test_window_shadow_color_follows_theme(settings: AppSettings) -> None:
    window = MainWindow(settings)
    surface = window.findChild(QWidget, "WindowSurface")
    assert surface is not None
    effect = surface.graphicsEffect()
    assert isinstance(effect, QGraphicsDropShadowEffect)

    initial_alpha = effect.color().alpha()
    assert initial_alpha in (80, 150)

    window._toggle_theme()
    effect = surface.graphicsEffect()
    assert isinstance(effect, QGraphicsDropShadowEffect)
    assert effect.color().alpha() != initial_alpha


def test_window_border_rules_exist_in_both_themes() -> None:
    for theme in ("dark", "light"):
        source = (THEMES_DIR / f"{theme}.qss").read_text(encoding="utf-8")
        assert "border: 1px solid" in source
        assert '#Root[windowState="maximized"]' in source
        assert "border: none;" in source
