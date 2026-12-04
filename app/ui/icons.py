"""Shared icon sizing, SVG rendering, and cursor helpers for Konverta."""

from __future__ import annotations

from enum import IntEnum
from functools import lru_cache

from PySide6.QtCore import QByteArray, QRectF, Qt
from PySide6.QtGui import QFont, QGuiApplication, QIcon, QPainter, QPixmap
from PySide6.QtSvg import QSvgRenderer
from PySide6.QtWidgets import (
    QAbstractButton,
    QAbstractItemView,
    QAbstractSlider,
    QComboBox,
    QTabBar,
    QWidget,
)

from app.core.constants import FONT_MONO, FONT_SANS, ICON_ASSETS, ICONS_DIR, palette

APP_ICON_NAME = "app_icon"


class IconSize(IntEnum):
    XS = 12
    SM = 14
    MD = 16
    LG = 20
    XL = 24


_TONE_KEYS: dict[str, str] = {
    "default": "on-surface",
    "primary": "primary",
    "success": "success",
    "error": "error",
    "on-error-solid": "on-error-solid",
    "muted": "outline",
    "on-primary": "on-primary",
    "on-surface": "on-surface",
}

_TONE_OBJECT_NAMES: dict[str, str] = {
    "default": "GlyphOnSurface",
    "primary": "GlyphPrimary",
    "success": "GlyphSuccess",
    "error": "GlyphError",
    "on-error-solid": "GlyphOnErrorSolid",
    "muted": "GlyphMuted",
    "on-primary": "GlyphOnPrimary",
    "on-surface": "GlyphOnSurface",
}


def ui_font(pixel_size: int = 13, weight: int = 400) -> QFont:
    """Return the default UI font at a given size."""
    font = QFont()
    font.setFamily(FONT_SANS)
    font.setPixelSize(pixel_size)
    font.setWeight(QFont.Weight(weight))
    return font


def mono_font(pixel_size: int = 11, weight: int = 500) -> QFont:
    """Return the JetBrains Mono font for numeric readouts."""
    font = QFont()
    font.setFamily(FONT_MONO)
    font.setPixelSize(pixel_size)
    font.setWeight(QFont.Weight(weight))
    return font


def glyph_text(name: str, label: str = "", size: IconSize | int = IconSize.MD, tone: str = "default") -> str:
    """Return a plain-text label (icons are rendered via QIcon)."""
    return label


def glyph_object_name(tone: str = "default") -> str:
    """Return the QSS object name used to colour a glyph."""
    return _TONE_OBJECT_NAMES.get(tone, "GlyphOnSurface")


def current_theme() -> str:
    """Return the active theme name from the application property."""
    app = QGuiApplication.instance()
    if app is None:
        return "dark"
    theme = app.property("konvertaTheme")
    return str(theme) if theme in {"dark", "light"} else "dark"


def icon_color(tone: str = "default") -> str:
    """Resolve a glyph colour from the active design palette."""
    colors = palette(current_theme())
    return colors[_TONE_KEYS.get(tone, "on-surface")]


def _device_ratio() -> float:
    app = QGuiApplication.instance()
    return app.devicePixelRatio() if app else 1.0


@lru_cache(maxsize=128)
def _svg_data(name: str) -> str:
    """Load SVG source for an icon name, cached by name."""
    filename = ICON_ASSETS.get(name)
    if not filename:
        return ""
    path = ICONS_DIR / filename
    if not path.exists():
        return ""
    return path.read_text(encoding="utf-8")


@lru_cache(maxsize=512)
def _tinted_svg(name: str, color: str) -> str:
    """Return SVG source with ``currentColor`` replaced by ``color``."""
    source = _svg_data(name)
    if not source:
        return ""
    return source.replace("currentColor", color)


@lru_cache(maxsize=512)
def _icon_pixmap(name: str, size: int, color: str, ratio: float) -> QPixmap:
    """Render a tinted SVG icon into a cached QPixmap."""
    source = _tinted_svg(name, color)
    if not source:
        return QPixmap()

    pixel_size = max(1, int(size * ratio))
    renderer = QSvgRenderer(QByteArray(source.encode("utf-8")))
    if not renderer.isValid():
        return QPixmap()

    pixmap = QPixmap(pixel_size, pixel_size)
    pixmap.fill(Qt.GlobalColor.transparent)
    painter = QPainter(pixmap)
    renderer.render(painter, QRectF(0, 0, pixel_size, pixel_size))
    painter.end()
    pixmap.setDevicePixelRatio(ratio)
    return pixmap


def svg_icon(name: str, size: IconSize | int = IconSize.MD, tone: str = "default") -> QIcon:
    """Return a QIcon rendered from the named SVG asset in the given tone."""
    pixels = int(size)
    color = icon_color(tone)
    ratio = _device_ratio()
    pixmap = _icon_pixmap(name, pixels, color, ratio)
    icon = QIcon()
    if not pixmap.isNull():
        icon.addPixmap(pixmap)
    return icon


def glyph_pixmap(name: str, size: IconSize | int = IconSize.MD, tone: str = "default") -> QPixmap:
    """Render a named SVG icon as a transparent pixmap."""
    return _icon_pixmap(name, int(size), icon_color(tone), _device_ratio())


@lru_cache(maxsize=1)
def app_icon() -> QIcon:
    """Return the application icon rendered from ``app-icon.svg``."""
    source = _svg_data(APP_ICON_NAME)
    if not source:
        return QIcon()

    renderer = QSvgRenderer(QByteArray(source.encode("utf-8")))
    if not renderer.isValid():
        return QIcon()

    result = QIcon()
    ratio = _device_ratio()
    for size in (16, 24, 32, 48, 64, 128, 256):
        pixmap = QPixmap(int(size * ratio), int(size * ratio))
        pixmap.setDevicePixelRatio(ratio)
        pixmap.fill(Qt.GlobalColor.transparent)
        painter = QPainter(pixmap)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing)
        renderer.render(painter, QRectF(0, 0, size, size))
        painter.end()
        result.addPixmap(pixmap)
    return result


def refresh_icons(root: QWidget) -> None:
    """Re-render SVG icons after a theme change."""
    for widget in (root, *root.findChildren(QWidget)):
        if not widget.property("glyphName"):
            continue
        refresh = getattr(widget, "refresh", None)
        if callable(refresh):
            refresh()
        widget.update()


def apply_pointer_cursors(root: QWidget) -> None:
    """Use a pointing-hand cursor for clickable controls under ``root``."""
    clickable = (QAbstractButton, QComboBox, QAbstractItemView, QAbstractSlider, QTabBar)
    for widget in (root, *root.findChildren(QWidget)):
        if not isinstance(widget, clickable) and not widget.property("clickable"):
            continue
        widget.setCursor(Qt.CursorShape.PointingHandCursor)
        if isinstance(widget, QComboBox) and widget.lineEdit() is not None:
            widget.lineEdit().setCursor(Qt.CursorShape.PointingHandCursor)
