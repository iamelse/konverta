"""Placeholder dashboard page reserved for a future multi-page layout."""

from __future__ import annotations

from PySide6.QtWidgets import QLabel, QVBoxLayout, QWidget


class DashboardPage(QWidget):
    """Empty placeholder for the dashboard view."""

    def __init__(self, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        layout = QVBoxLayout(self)
        title = QLabel("Dashboard")
        title.setProperty("role", "title")
        layout.addWidget(title)
        layout.addStretch(1)
