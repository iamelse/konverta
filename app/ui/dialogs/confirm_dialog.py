"""Shared modal confirmation dialog styled like the export overlays."""

from __future__ import annotations

from PySide6.QtCore import QEvent, Qt
from PySide6.QtGui import QCloseEvent
from PySide6.QtWidgets import (
    QDialog,
    QFrame,
    QGraphicsBlurEffect,
    QHBoxLayout,
    QLabel,
    QPushButton,
    QSizePolicy,
    QVBoxLayout,
    QWidget,
)


class ConfirmDialog(QDialog):
    """Application-styled modal dialog for destructive or irreversible actions."""

    def __init__(
        self,
        title: str,
        message: str,
        confirm_label: str,
        parent: QWidget | None = None,
    ) -> None:
        super().__init__(parent)
        self.setObjectName("ConfirmDialogOverlay")
        self.setWindowTitle(title)
        self.setWindowFlags(Qt.WindowType.Dialog | Qt.WindowType.FramelessWindowHint)
        self.setWindowModality(Qt.WindowModality.ApplicationModal)
        self.setModal(True)
        self.setAttribute(Qt.WidgetAttribute.WA_TranslucentBackground, True)
        self._backdrop_blur: QGraphicsBlurEffect | None = None

        root = QVBoxLayout(self)
        root.setContentsMargins(24, 24, 24, 24)
        root.setSpacing(0)
        root.addStretch(1)

        self._card = QWidget()
        self._card.setObjectName("ConfirmDialog")
        self._card.setMaximumWidth(420)
        self._card.setSizePolicy(QSizePolicy.Policy.Preferred, QSizePolicy.Policy.Fixed)
        card_layout = QVBoxLayout(self._card)
        card_layout.setContentsMargins(24, 24, 24, 16)
        card_layout.setSpacing(8)

        title_label = QLabel(title)
        title_label.setObjectName("ConfirmDialogTitle")
        title_label.setProperty("role", "title")
        message_label = QLabel(message)
        message_label.setObjectName("ConfirmDialogDescription")
        message_label.setProperty("role", "body-sm")
        message_label.setWordWrap(True)
        card_layout.addWidget(title_label)
        card_layout.addWidget(message_label)

        footer = QFrame()
        footer.setObjectName("ConfirmDialogFooter")
        footer_layout = QHBoxLayout(footer)
        footer_layout.setContentsMargins(0, 8, 0, 0)
        footer_layout.setSpacing(8)
        footer_layout.addStretch(1)

        self.cancel_button = QPushButton("Cancel")
        self.cancel_button.setObjectName("ConfirmCancelButton")
        self.cancel_button.setProperty("variant", "ghost")
        self.cancel_button.setDefault(True)
        self.confirm_button = QPushButton(confirm_label)
        self.confirm_button.setObjectName("ConfirmAcceptButton")
        self.confirm_button.setProperty("variant", "primary")
        footer_layout.addWidget(self.cancel_button)
        footer_layout.addWidget(self.confirm_button)
        card_layout.addWidget(footer)

        root.addWidget(self._card, 0, Qt.AlignmentFlag.AlignHCenter)
        root.addStretch(1)

        self.cancel_button.clicked.connect(self.reject)
        self.confirm_button.clicked.connect(self.accept)
        self.finished.connect(lambda _: self._clear_backdrop_blur())
        if parent is not None:
            parent.installEventFilter(self)

    def showEvent(self, event) -> None:  # noqa: ANN001 - Qt override
        super().showEvent(event)
        self._set_backdrop_blur(True)
        self._sync_geometry()
        self.cancel_button.setFocus()

    def eventFilter(self, watched: QWidget | None, event: QEvent) -> bool:
        if watched is self.parentWidget() and event.type() in {
            QEvent.Type.Move,
            QEvent.Type.Resize,
            QEvent.Type.Show,
        }:
            self._sync_geometry()
        return super().eventFilter(watched, event)

    def closeEvent(self, event: QCloseEvent) -> None:  # noqa: N802 - Qt override
        self._clear_backdrop_blur()
        super().closeEvent(event)

    def _clear_backdrop_blur(self) -> None:
        self._set_backdrop_blur(False)

    def _set_backdrop_blur(self, active: bool) -> None:
        parent = self.parentWidget()
        target = parent.findChild(QWidget, "Root") if parent is not None else None
        if target is None:
            return
        if active:
            if self._backdrop_blur is None and target.graphicsEffect() is None:
                effect = QGraphicsBlurEffect(target)
                effect.setBlurRadius(4)
                target.setGraphicsEffect(effect)
                self._backdrop_blur = effect
        elif self._backdrop_blur is not None:
            target.setGraphicsEffect(None)
            self._backdrop_blur = None

    def _sync_geometry(self) -> None:
        parent = self.parentWidget()
        if parent is None or not self.isVisible():
            return
        geometry = parent.frameGeometry()
        self.setGeometry(geometry)
        margin = 16 if geometry.width() < 560 or geometry.height() < 480 else 24
        root = self.layout()
        if root is not None:
            root.setContentsMargins(margin, margin, margin, margin)
        self._card.setFixedWidth(max(240, min(420, geometry.width() - margin * 2)))
        self.raise_()
