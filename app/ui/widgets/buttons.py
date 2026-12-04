"""Shared button components for semantic Konverta actions."""

from __future__ import annotations

from enum import StrEnum

from PySide6.QtCore import QRectF, QSize, Qt, QTimer
from PySide6.QtGui import QColor, QGuiApplication, QIcon, QPainter, QPen, QPixmap
from PySide6.QtWidgets import QPushButton, QToolButton, QWidget

from app.core.constants import BUTTON_MIN_WIDTH, BUTTON_SIZES, BUTTON_TONES
from app.ui.icons import IconSize, icon_color, svg_icon


class ButtonVariant(StrEnum):
    """Semantic button roles; colours are derived from the active theme palette."""

    PRIMARY = "primary"
    SECONDARY = "secondary"
    OUTLINE = "outline"
    GHOST = "ghost"
    DANGER = "danger"


class ButtonSize(StrEnum):
    """Allowed button sizes mapped to shared control-height tokens."""

    AUTO = "auto"
    COMPACT = "compact"
    FIELD = "field"
    ACTION = "action"
    ICON_SM = "icon-sm"
    ICON_MD = "icon-md"


def _set_property(widget: QWidget, name: str, value: object) -> None:
    widget.setProperty(name, value)
    style = widget.style()
    style.unpolish(widget)
    style.polish(widget)
    widget.update()


class AppButton(QPushButton):
    """A reusable push button with semantic variants and loading support."""

    def __init__(
        self,
        text: str = "",
        *,
        icon: str = "",
        variant: ButtonVariant = ButtonVariant.SECONDARY,
        size: ButtonSize = ButtonSize.AUTO,
        icon_size: IconSize | int = IconSize.SM,
        checkable: bool = False,
        auto_exclusive: bool = False,
        parent: QWidget | None = None,
    ) -> None:
        super().__init__(parent)
        self._text = ""
        self._icon_name = icon
        self._icon_size = IconSize(int(icon_size))
        self._variant = ButtonVariant(variant)
        self._size = ButtonSize(size)
        self._active = False
        self._loading = False
        self._user_enabled = self.isEnabled()
        self._min_width_before_loading = 0
        self._spinner_angle = 0
        self._spinner_timer = QTimer(self)
        self._spinner_timer.setInterval(70)
        self._spinner_timer.timeout.connect(self._advance_spinner)
        self.setCursor(Qt.CursorShape.PointingHandCursor)
        self.setFocusPolicy(Qt.FocusPolicy.StrongFocus)
        _set_property(self, "role", "app-button")
        self.set_variant(self._variant)
        self.set_size(self._size)
        self.setCheckable(checkable)
        self.setAutoExclusive(auto_exclusive)
        self.setIconSize(QSize(int(self._icon_size), int(self._icon_size)))
        self.setText(text)
        self._sync_icon()
        self.toggled.connect(self.set_active)

    @property
    def is_loading(self) -> bool:
        """Return whether the button is in its loading state."""
        return self._loading

    def text(self) -> str:  # noqa: N802 - Qt override
        return self._text

    def setText(self, text: str) -> None:  # noqa: N802 - Qt override
        self._text = text
        super().setText(text)
        self.setAccessibleName(text)

    def setEnabled(self, enabled: bool) -> None:  # noqa: N802 - Qt override
        self._user_enabled = enabled
        if not self._loading:
            super().setEnabled(enabled)
            self._sync_icon()

    def set_variant(self, variant: ButtonVariant | str) -> None:
        """Apply a semantic role without exposing per-instance colours."""
        self._variant = ButtonVariant(variant)
        _set_property(self, "variant", self._variant.value)
        self._sync_icon()

    def set_size(self, size: ButtonSize | str) -> None:
        """Apply an allowed size token."""
        self._size = ButtonSize(size)
        _set_property(self, "buttonSize", self._size.value)
        if self._size is ButtonSize.AUTO:
            self.setMinimumHeight(0)
            return
        self.setMinimumHeight(BUTTON_SIZES[self._size.value])

    def set_min_width_token(self, token: str) -> None:
        """Reserve a shared minimum width for a button role."""
        self.setMinimumWidth(BUTTON_MIN_WIDTH[token])

    def set_icon(self, name: str) -> None:
        """Replace the SVG glyph while preserving the semantic tone."""
        self._icon_name = name
        self._sync_icon()

    def set_active(self, active: bool) -> None:
        """Reflect a selected or toggle state in styling and icon tone."""
        self._active = active
        _set_property(self, "active", "true" if active else "false")
        self._sync_icon()

    def set_loading(self, loading: bool) -> None:
        """Show a spinner, block interaction, and keep the current width."""
        if loading == self._loading:
            return
        if loading:
            self._min_width_before_loading = self.minimumWidth()
            self.setMinimumWidth(max(self._min_width_before_loading, self.sizeHint().width()))
            self._loading = True
            _set_property(self, "loading", "true")
            super().setEnabled(False)
            self.setAccessibleDescription(f"{self._text}, loading")
            self._sync_icon()
            self._spinner_timer.start()
            return
        self._loading = False
        _set_property(self, "loading", "false")
        self._spinner_timer.stop()
        self.setAccessibleDescription("")
        self._sync_icon()
        super().setEnabled(self._user_enabled)
        self.setMinimumWidth(self._min_width_before_loading)

    def refresh(self) -> None:
        """Re-render the icon with the active theme colours."""
        self._sync_icon()

    def _advance_spinner(self) -> None:
        self._spinner_angle = (self._spinner_angle + 30) % 360
        self._sync_icon()

    def _resolved_tone(self) -> str:
        if not self.isEnabled() or self._loading:
            return BUTTON_TONES["disabled"]
        if self._variant is ButtonVariant.DANGER:
            return BUTTON_TONES["danger"]
        if self._active or self.isChecked():
            return BUTTON_TONES["active"]
        return BUTTON_TONES[self._variant.value]

    def _sync_icon(self) -> None:
        tone = self._resolved_tone()
        icon = self._spinner_icon(tone) if self._loading else self._load_icon(tone)
        self.setIcon(icon)
        self.setProperty("glyphName", self._icon_name)
        self.setProperty("glyphSize", int(self._icon_size))
        self.setProperty("glyphTone", tone)

    def _load_icon(self, tone: str) -> QIcon:
        if not self._icon_name:
            return QIcon()
        return svg_icon(self._icon_name, self._icon_size, tone)

    def _spinner_icon(self, tone: str) -> QIcon:
        size = int(self._icon_size)
        app = QGuiApplication.instance()
        ratio = app.devicePixelRatio() if app is not None else 1.0
        pixmap = QPixmap(max(1, int(size * ratio)), max(1, int(size * ratio)))
        pixmap.setDevicePixelRatio(ratio)
        pixmap.fill(Qt.GlobalColor.transparent)
        painter = QPainter(pixmap)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing)
        pen = QPen(QColor(icon_color(tone)))
        pen.setWidthF(max(1.5, size / 8))
        pen.setCapStyle(Qt.PenCapStyle.RoundCap)
        painter.setPen(pen)
        painter.drawArc(QRectF(2, 2, size - 4, size - 4), self._spinner_angle * 16, 280 * 16)
        painter.end()
        return QIcon(pixmap)


class AppIconButton(QToolButton):
    """A reusable square icon-only button with semantic variants."""

    def __init__(
        self,
        name: str = "",
        *,
        variant: ButtonVariant = ButtonVariant.SECONDARY,
        size: ButtonSize = ButtonSize.AUTO,
        icon_size: IconSize | int = IconSize.MD,
        tooltip: str = "",
        checkable: bool = False,
        parent: QWidget | None = None,
    ) -> None:
        super().__init__(parent)
        self._icon_name = name
        self._icon_size = IconSize(int(icon_size))
        self._variant = ButtonVariant(variant)
        self._active = False
        self.setCursor(Qt.CursorShape.PointingHandCursor)
        self.setFocusPolicy(Qt.FocusPolicy.StrongFocus)
        _set_property(self, "role", "app-button")
        self.set_variant(variant)
        self.set_size(size)
        self.setCheckable(checkable)
        self.setIconSize(QSize(int(self._icon_size), int(self._icon_size)))
        if tooltip:
            self.setToolTip(tooltip)
            self.setAccessibleName(tooltip)
        self._sync_icon()
        self.toggled.connect(self.set_active)

    def set_variant(self, variant: ButtonVariant | str) -> None:
        """Apply a semantic role without exposing per-instance colours."""
        self._variant = ButtonVariant(variant)
        _set_property(self, "variant", self._variant.value)
        self._sync_icon()

    def set_size(self, size: ButtonSize | str) -> None:
        """Apply an allowed size token."""
        self._size = ButtonSize(size)
        _set_property(self, "buttonSize", self._size.value)
        if self._size is ButtonSize.AUTO:
            self.setMinimumSize(0, 0)
            return
        extent = BUTTON_SIZES[self._size.value]
        self.setFixedSize(extent, extent)

    def set_icon(self, name: str) -> None:
        """Replace the SVG glyph while preserving the semantic tone."""
        self._icon_name = name
        self._sync_icon()

    def set_active(self, active: bool) -> None:
        """Reflect a checked or selected state in styling and icon tone."""
        self._active = active
        _set_property(self, "active", "true" if active else "false")
        self._sync_icon()

    def refresh(self) -> None:
        """Re-render the icon with the active theme colours."""
        self._sync_icon()

    def _resolved_tone(self) -> str:
        if not self.isEnabled():
            return BUTTON_TONES["disabled"]
        if self._variant is ButtonVariant.DANGER:
            return BUTTON_TONES["danger"]
        if self._active or self.isChecked():
            return BUTTON_TONES["active"]
        return BUTTON_TONES[self._variant.value]

    def _sync_icon(self) -> None:
        tone = self._resolved_tone()
        icon = svg_icon(self._icon_name, self._icon_size, tone) if self._icon_name else QIcon()
        self.setIcon(icon)
        self.setProperty("glyphName", self._icon_name)
        self.setProperty("glyphSize", int(self._icon_size))
        self.setProperty("glyphTone", tone)
