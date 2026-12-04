"""A custom-painted pill toggle switch."""

from __future__ import annotations

from PySide6.QtCore import Property, QEasingCurve, QPropertyAnimation, Qt
from PySide6.QtGui import QColor, QPainter
from PySide6.QtWidgets import QAbstractButton, QWidget

from app.core.constants import palette


class ToggleSwitch(QAbstractButton):
    """An animated on/off switch painted with the active theme colours."""

    def __init__(
        self,
        checked: bool = False,
        theme: str = "dark",
        parent: QWidget | None = None,
    ) -> None:
        super().__init__(parent)
        self.setCheckable(True)
        self.setChecked(checked)
        self.setCursor(Qt.CursorShape.PointingHandCursor)
        self.setFixedSize(36, 20)
        self._theme = theme
        self._colors = palette(theme)
        self._offset = 1.0 if checked else 0.0
        self._anim = QPropertyAnimation(self, b"thumbOffset", self)
        self._anim.setDuration(150)
        self._anim.setEasingCurve(QEasingCurve.Type.OutCubic)
        self.toggled.connect(self._animate)

    def _get_offset(self) -> float:
        return self._offset

    def _set_offset(self, value: float) -> None:
        self._offset = value
        self.update()

    thumbOffset = Property(float, _get_offset, _set_offset)

    def set_theme(self, theme: str) -> None:
        """Update the colours used for the track and thumb."""
        self._theme = theme
        self._colors = palette(theme)
        self.update()

    def _animate(self, checked: bool) -> None:
        self._anim.stop()
        self._anim.setStartValue(self._offset)
        self._anim.setEndValue(1.0 if checked else 0.0)
        self._anim.start()

    def paintEvent(self, event) -> None:  # noqa: ANN001 - Qt override
        painter = QPainter(self)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing)
        rect = self.rect()
        radius = rect.height() / 2

        if self.isChecked():
            track = QColor(self._colors["primary-container"])
            thumb = QColor(self._colors["on-primary-container"])
        else:
            track = QColor(self._colors["surface-container-highest"])
            thumb = QColor(self._colors["outline"])

        painter.setPen(Qt.PenStyle.NoPen)
        painter.setBrush(track)
        painter.drawRoundedRect(rect, radius, radius)

        diameter = rect.height() - 4
        travel = rect.width() - diameter - 4
        x = 2 + self._offset * travel
        painter.setBrush(thumb)
        painter.drawEllipse(int(x), 2, diameter, diameter)
