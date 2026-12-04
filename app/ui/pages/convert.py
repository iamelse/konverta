"""Placeholder convert page reserved for a future multi-page layout."""

from __future__ import annotations

from PySide6.QtWidgets import QLabel, QVBoxLayout, QWidget


class ConvertPage(QWidget):
    """Empty placeholder for the convert view."""

    def __init__(self, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        layout = QVBoxLayout(self)
        title = QLabel("Convert")
        title.setProperty("role", "title")
        layout.addWidget(title)
        layout.addStretch(1)
