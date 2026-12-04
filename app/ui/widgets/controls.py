"""Reusable primitive controls shared across the Konverta interface."""

from __future__ import annotations

from PySide6.QtCore import (
    Property,
    QEasingCurve,
    QEvent,
    QPropertyAnimation,
    QRect,
    QSize,
    Qt,
)
from PySide6.QtGui import (
    QColor,
    QFocusEvent,
    QFontMetrics,
    QPainter,
    QPainterPath,
    QPaintEvent,
    QPen,
)
from PySide6.QtWidgets import (
    QCheckBox,
    QFrame,
    QHBoxLayout,
    QLabel,
    QSizePolicy,
    QSplitter,
    QSplitterHandle,
    QStyle,
    QStyleOptionButton,
    QVBoxLayout,
    QWidget,
)

from app.core.constants import RADIUS, SPACING, palette
from app.ui.icons import IconSize, glyph_object_name, svg_icon
from app.ui.widgets.buttons import AppButton, AppIconButton, ButtonSize, ButtonVariant


def repolish(widget: QWidget) -> None:
    """Re-evaluate the style sheet after a dynamic property changes."""
    style = widget.style()
    style.unpolish(widget)
    style.polish(widget)
    widget.update()


def set_property(widget: QWidget, name: str, value: object) -> None:
    """Set a Qt dynamic property and repolish so QSS selectors re-apply."""
    widget.setProperty(name, value)
    repolish(widget)


def _blend_colors(first: QColor, second: QColor, amount: float) -> QColor:
    amount = max(0.0, min(1.0, amount))
    return QColor.fromRgb(
        round(first.red() + (second.red() - first.red()) * amount),
        round(first.green() + (second.green() - first.green()) * amount),
        round(first.blue() + (second.blue() - first.blue()) * amount),
    )


class AccentCheckBox(QCheckBox):
    """A real checkbox with a custom-painted accent indicator."""

    _MARGIN = 3
    _SIZE = 18
    _HEIGHT = 24

    def __init__(
        self,
        text: str = "",
        theme: str = "dark",
        parent: QWidget | None = None,
    ) -> None:
        super().__init__(text, parent)
        self.setObjectName("AccentCheckBox")
        self.setAccessibleName(text)
        self.setCursor(Qt.CursorShape.PointingHandCursor)
        self.setSizePolicy(QSizePolicy.Policy.Preferred, QSizePolicy.Policy.Fixed)
        self._colors = palette(theme)
        self._check_progress = 1.0 if self.isChecked() else 0.0
        self._hover_progress = 0.0
        self._focus_visible = False
        self._check_anim = QPropertyAnimation(self, b"checkProgress", self)
        self._check_anim.setDuration(140)
        self._check_anim.setEasingCurve(QEasingCurve.Type.OutCubic)
        self._hover_anim = QPropertyAnimation(self, b"hoverProgress", self)
        self._hover_anim.setDuration(120)
        self._hover_anim.setEasingCurve(QEasingCurve.Type.OutCubic)
        self.toggled.connect(self._animate_checked)

    def _get_check_progress(self) -> float:
        return self._check_progress

    def _set_check_progress(self, value: float) -> None:
        self._check_progress = value
        self.update()

    def _get_hover_progress(self) -> float:
        return self._hover_progress

    def _set_hover_progress(self, value: float) -> None:
        self._hover_progress = value
        self.update()

    checkProgress = Property(float, _get_check_progress, _set_check_progress)
    hoverProgress = Property(float, _get_hover_progress, _set_hover_progress)

    def set_theme(self, theme: str) -> None:
        self._colors = palette(theme)
        self.update()

    def _animate_checked(self, checked: bool) -> None:
        self._check_anim.stop()
        self._check_anim.setStartValue(self._check_progress)
        self._check_anim.setEndValue(1.0 if checked else 0.0)
        self._check_anim.start()

    def enterEvent(self, event: QEvent) -> None:  # noqa: ANN001 - Qt override
        self._hover_anim.stop()
        self._hover_anim.setStartValue(self._hover_progress)
        self._hover_anim.setEndValue(1.0)
        self._hover_anim.start()
        super().enterEvent(event)

    def leaveEvent(self, event: QEvent) -> None:  # noqa: ANN001 - Qt override
        self._hover_anim.stop()
        self._hover_anim.setStartValue(self._hover_progress)
        self._hover_anim.setEndValue(0.0)
        self._hover_anim.start()
        super().leaveEvent(event)

    def focusInEvent(self, event: QFocusEvent) -> None:  # noqa: ANN001 - Qt override
        self._focus_visible = event.reason() in (
            Qt.FocusReason.TabFocusReason,
            Qt.FocusReason.BacktabFocusReason,
            Qt.FocusReason.ShortcutFocusReason,
        )
        super().focusInEvent(event)
        self.update()

    def focusOutEvent(self, event: QFocusEvent) -> None:  # noqa: ANN001 - Qt override
        self._focus_visible = False
        super().focusOutEvent(event)
        self.update()

    def sizeHint(self) -> QSize:  # noqa: N802 - Qt override
        text_width = self.fontMetrics().horizontalAdvance(self.text())
        return QSize(
            self._MARGIN * 2 + self._SIZE + SPACING["sm"] + text_width,
            self._HEIGHT,
        )

    def minimumSizeHint(self) -> QSize:  # noqa: N802 - Qt override
        return self.sizeHint()

    def paintEvent(self, event: QPaintEvent) -> None:  # noqa: ANN001 - Qt override
        del event
        painter = QPainter(self)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing)
        indicator = QRect(
            self._MARGIN,
            (self.height() - self._SIZE) // 2,
            self._SIZE,
            self._SIZE,
        )
        self._paint_indicator(painter, indicator)
        self._paint_label(painter, indicator)
        if self._focus_visible and self.isEnabled():
            self._paint_focus(painter, indicator)

    def _paint_indicator(self, painter: QPainter, rect: QRect) -> None:
        primary = QColor(self._colors["primary-container"])
        unchecked = QColor(self._colors["surface-container-lowest"])
        hovered = QColor(self._colors["surface-container-high"])
        border = QColor(self._colors["outline"])
        check_color = QColor("#FFFFFF")
        progress = self._check_progress if self.isEnabled() else 0.0
        hover = self._hover_progress if self.isEnabled() else 0.0

        background = _blend_colors(unchecked, hovered, hover * 0.45)
        background = _blend_colors(background, primary, progress)
        outline = _blend_colors(border, primary, max(hover * 0.25, progress))

        if not self.isEnabled():
            background = QColor(self._colors["surface-container"])
            outline = QColor(self._colors["outline-variant"])
            check_color = QColor(self._colors["on-surface-variant"])

        radius = RADIUS["sm"]
        painter.setPen(Qt.PenStyle.NoPen)
        painter.setBrush(background)
        painter.drawRoundedRect(rect, radius, radius)
        painter.setBrush(Qt.BrushStyle.NoBrush)
        painter.setPen(QPen(outline, 1))
        painter.drawRoundedRect(rect.adjusted(1, 1, -1, -1), radius, radius)

        if progress <= 0.0:
            return
        check = QPainterPath()
        center_y = rect.center().y()
        check.moveTo(rect.left() + 4.5, center_y + 1)
        check.lineTo(rect.left() + 7.5, center_y + 4)
        check.lineTo(rect.right() - 3.5, center_y - 2)
        painter.save()
        painter.setOpacity(progress)
        painter.setPen(
            QPen(
                check_color,
                2,
                Qt.PenStyle.SolidLine,
                Qt.PenCapStyle.RoundCap,
                Qt.PenJoinStyle.RoundJoin,
            )
        )
        painter.drawPath(check)
        painter.restore()

    def _paint_label(self, painter: QPainter, indicator: QRect) -> None:
        option = QStyleOptionButton()
        self.initStyleOption(option)
        option.rect = self.rect().adjusted(indicator.right() + SPACING["sm"], 0, -self._MARGIN, 0)
        option.state &= ~(
            QStyle.StateFlag.State_MouseOver
            | QStyle.StateFlag.State_HasFocus
            | QStyle.StateFlag.State_Sunken
        )
        self.style().drawControl(QStyle.ControlElement.CE_CheckBoxLabel, option, painter, self)

    def _paint_focus(self, painter: QPainter, indicator: QRect) -> None:
        focus_rect = indicator.adjusted(-3, -3, 3, 3)
        painter.setBrush(Qt.BrushStyle.NoBrush)
        painter.setPen(QPen(QColor(self._colors["primary"]), 2))
        painter.drawRoundedRect(focus_rect, RADIUS["sm"] + 3, RADIUS["sm"] + 3)


class ElidedLabel(QLabel):
    """Single-line label that elides overflow and exposes full text as tooltip."""

    def __init__(self, text: str = "", parent: QWidget | None = None) -> None:
        super().__init__(text, parent)
        self._full_text = text
        self.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Preferred)
        self.setMinimumWidth(0)
        self.setWordWrap(False)
        self.setToolTip(text)
        self._apply_text()

    def minimumSizeHint(self) -> QSize:  # noqa: N802 - Qt override
        return QSize(0, super().minimumSizeHint().height())

    def setText(self, text: str) -> None:  # noqa: N802 - Qt override
        self._full_text = text
        self.setToolTip(text)
        self._apply_text()

    def full_text(self) -> str:
        """Return the unelided label text."""
        return self._full_text

    def resizeEvent(self, event) -> None:  # noqa: ANN001 - Qt override
        self._apply_text()
        super().resizeEvent(event)

    def changeEvent(self, event) -> None:  # noqa: ANN001 - Qt override
        super().changeEvent(event)
        if event.type() in (QEvent.Type.FontChange, QEvent.Type.StyleChange):
            self._apply_text()

    def _apply_text(self) -> None:
        metrics = QFontMetrics(self.font())
        elided = metrics.elidedText(self._full_text, Qt.TextElideMode.ElideRight, max(0, self.width()))
        super().setText(elided)


def _remember_glyph(widget: QWidget, name: str, size: IconSize, tone: str) -> None:
    widget.setProperty("glyphName", name)
    widget.setProperty("glyphSize", int(size))
    widget.setProperty("glyphTone", tone)
    if isinstance(widget, QLabel):
        widget.setObjectName(glyph_object_name(tone))


class GlyphLabel(QLabel):
    """A single SVG icon with a consistent shared size."""

    def __init__(
        self,
        name: str,
        size: IconSize | int = IconSize.MD,
        tone: str = "default",
        parent: QWidget | None = None,
    ) -> None:
        super().__init__(parent)
        self._name = name
        self._size = IconSize(int(size))
        self._tone = tone
        self.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self._apply()
        _remember_glyph(self, self._name, self._size, self._tone)

    def _apply(self) -> None:
        icon = svg_icon(self._name, self._size, self._tone)
        self.setPixmap(icon.pixmap(int(self._size)))

    def set_glyph(self, name: str, size: IconSize | int | None = None, tone: str | None = None) -> None:
        """Replace the rendered icon while keeping its size role."""
        if size is not None:
            self._size = IconSize(int(size))
        if tone is not None:
            self._tone = tone
        self._name = name
        self._apply()
        _remember_glyph(self, self._name, self._size, self._tone)

    def refresh(self) -> None:
        """Re-render the icon with the current theme colours."""
        self._apply()


class IconTextLabel(QWidget):
    """An SVG icon followed by text inside a single styled widget."""

    def __init__(
        self,
        name: str,
        text: str = "",
        size: IconSize | int = IconSize.SM,
        tone: str = "default",
        parent: QWidget | None = None,
    ) -> None:
        super().__init__(parent)
        self._name = name
        self._text = text
        self._size = IconSize(int(size))
        self._tone = tone
        self._label = ElidedLabel(text, self)
        self._label.setObjectName("IconTextLabelCaption")
        self._icon = QLabel(self)
        self._icon.setAlignment(Qt.AlignmentFlag.AlignCenter)
        layout = QHBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(4)
        layout.addWidget(self._icon)
        layout.addWidget(self._label, 1)
        self._apply()
        _remember_glyph(self, self._name, self._size, self._tone)

    def _apply(self) -> None:
        icon = svg_icon(self._name, self._size, self._tone)
        self._icon.setPixmap(icon.pixmap(int(self._size)))
        self._label.setText(self._text)

    def setText(self, text: str) -> None:  # noqa: N802 - Qt override
        self._text = text
        self._label.setText(text)

    def text(self) -> str:  # noqa: N802 - Qt override
        return self._text

    def set_glyph_icon(
        self,
        name: str,
        size: IconSize | int | None = None,
        tone: str | None = None,
    ) -> None:
        """Replace the icon while preserving the caption."""
        if size is not None:
            self._size = IconSize(int(size))
        if tone is not None:
            self._tone = tone
        self._name = name
        self._apply()
        _remember_glyph(self, self._name, self._size, self._tone)

    def refresh(self) -> None:
        """Re-render the icon with the current theme colours."""
        self._apply()


def _legacy_button_variant(tone: str) -> ButtonVariant:
    if tone in {"primary", "on-primary"}:
        return ButtonVariant.PRIMARY
    if tone in {"error", "on-error-solid"}:
        return ButtonVariant.DANGER
    if tone == "muted":
        return ButtonVariant.GHOST
    return ButtonVariant.SECONDARY


class IconTextButton(AppButton):
    """Backward-compatible icon-text button backed by the shared component."""

    def __init__(
        self,
        name: str,
        text: str = "",
        size: IconSize | int = IconSize.MD,
        tone: str = "default",
        parent: QWidget | None = None,
    ) -> None:
        self._name = name
        self._tone = tone
        self._size = IconSize(int(size))
        super().__init__(
            text,
            icon=name,
            variant=_legacy_button_variant(tone),
            size=ButtonSize.AUTO,
            icon_size=self._size,
            parent=parent,
        )

    def set_icon_text(self, name: str, text: str, tone: str = "default") -> None:
        """Update the icon, caption, and semantic variant together."""
        self._name = name
        self._tone = tone
        self.set_variant(_legacy_button_variant(tone))
        self.set_icon(name)
        self.setText(text)
        self.refresh()


class IconToolButton(AppIconButton):
    """Backward-compatible icon-only tool button backed by the shared component."""

    def __init__(
        self,
        name: str,
        size: IconSize | int = IconSize.MD,
        tooltip: str = "",
        button_size: int = 32,
        parent: QWidget | None = None,
        tone: str = "default",
    ) -> None:
        self._name = name
        self._tone = tone
        self._size = IconSize(int(size))
        self._glyph_name = name
        super().__init__(
            name,
            variant=_legacy_button_variant(tone),
            size=ButtonSize.AUTO,
            icon_size=self._size,
            tooltip=tooltip,
            parent=parent,
        )
        self.setFixedSize(button_size, button_size)

    def set_icon_name(self, name: str, tone: str | None = None) -> None:
        """Replace the icon rendered by this button."""
        if tone is not None:
            self._tone = tone
            self.set_variant(_legacy_button_variant(tone))
        self._name = name
        self._glyph_name = name
        self.set_icon(name)


class CloseButton(IconToolButton):
    """Window close control that switches to the danger tone on hover."""

    def __init__(self, parent: QWidget | None = None) -> None:
        super().__init__("close", IconSize.MD, "Close window", parent=parent)
        self.setObjectName("CloseButton")
        self._glyph_name = "close"

    def _resolved_tone(self) -> str:
        if self.property("dangerHover") == "true":
            return "on-error-solid"
        return super()._resolved_tone()

    def enterEvent(self, event: QEvent) -> None:
        set_property(self, "dangerHover", "true")
        self.refresh()
        super().enterEvent(event)

    def leaveEvent(self, event: QEvent) -> None:
        set_property(self, "dangerHover", "false")
        self.refresh()
        super().leaveEvent(event)


class Divider(QFrame):
    """A one-pixel hairline divider, horizontal by default."""

    def __init__(self, vertical: bool = False, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self.setObjectName("VDivider" if vertical else "Divider")
        if vertical:
            self.setFixedWidth(1)
        else:
            self.setFixedHeight(1)


class PaneSplitterHandle(QSplitterHandle):
    """A draggable handle that renders a centred one-pixel divider."""

    def __init__(self, orientation: Qt.Orientation, parent: QSplitter) -> None:
        super().__init__(orientation, parent)
        if orientation == Qt.Orientation.Horizontal:
            self.setCursor(Qt.CursorShape.SplitHCursor)
            layout = QHBoxLayout(self)
            divider = Divider(vertical=True)
            divider.setSizePolicy(QSizePolicy.Policy.Fixed, QSizePolicy.Policy.Expanding)
        else:
            self.setCursor(Qt.CursorShape.SplitVCursor)
            layout = QVBoxLayout(self)
            divider = Divider()
            divider.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Fixed)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(0)
        layout.addStretch(1)
        layout.addWidget(divider)
        layout.addStretch(1)


class PaneSplitter(QSplitter):
    """Horizontal splitter whose handles match the application dividers."""

    def __init__(self, parent: QWidget | None = None) -> None:
        super().__init__(Qt.Orientation.Horizontal, parent)
        self.setObjectName("PaneSplitter")
        self.setHandleWidth(8)
        self.setChildrenCollapsible(False)

    def createHandle(self) -> QSplitterHandle:
        return PaneSplitterHandle(self.orientation(), self)
