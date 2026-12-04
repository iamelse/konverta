"""Queue file model and the card widget rendered for each queued image."""

from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path

from PySide6.QtCore import Qt, Signal
from PySide6.QtGui import QPainter, QPainterPath, QPixmap
from PySide6.QtWidgets import (
    QFrame,
    QHBoxLayout,
    QLabel,
    QSizePolicy,
    QVBoxLayout,
    QWidget,
)

from app.core.estimation import format_size, savings_percent
from app.core.processing import ProcessingOptions
from app.services.estimation_service import EstimationService
from app.ui.icons import IconSize
from app.ui.widgets.controls import ElidedLabel, GlyphLabel, IconTextLabel, set_property


@dataclass(slots=True, eq=False)
class QueueFile:
    """A single image entry shown in the batch queue."""

    name: str
    ext: str
    dims: str
    width: int
    height: int
    original_mb: float
    thumbnail: Path | None
    status: str = "queued"
    note: str = ""
    source: Path | None = None
    output_path: Path | None = None
    output_bytes: int | None = None
    is_raw: bool = False
    rotation: int = 0

    @property
    def is_error(self) -> bool:
        """Return ``True`` when the file failed to load."""
        return self.status == "error"


def rounded_pixmap(path: Path, size: int, radius: int = 6) -> QPixmap:
    """Load ``path`` and return a center-cropped, rounded square pixmap."""
    source = QPixmap(str(path))
    if source.isNull():
        return QPixmap()
    scaled = source.scaled(
        size,
        size,
        Qt.AspectRatioMode.KeepAspectRatioByExpanding,
        Qt.TransformationMode.SmoothTransformation,
    )
    offset_x = max(0, (scaled.width() - size) // 2)
    offset_y = max(0, (scaled.height() - size) // 2)
    cropped = scaled.copy(offset_x, offset_y, size, size)

    result = QPixmap(size, size)
    result.fill(Qt.GlobalColor.transparent)
    painter = QPainter(result)
    painter.setRenderHint(QPainter.RenderHint.Antialiasing)
    clip = QPainterPath()
    clip.addRoundedRect(0, 0, size, size, radius, radius)
    painter.setClipPath(clip)
    painter.drawPixmap(0, 0, cropped)
    painter.end()
    return result


class QueueItemCard(QFrame):
    """A clickable card summarising one queued file."""

    clicked = Signal(object)

    def __init__(self, file: QueueFile, highlight: bool = False, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self._file = file
        self.setObjectName("QueueItem")
        self.setCursor(Qt.CursorShape.PointingHandCursor)
        self.setMinimumHeight(60)
        self.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Preferred)
        if file.is_error:
            set_property(self, "state", "error")
        self._build(highlight)

    @property
    def file(self) -> QueueFile:
        """Return the queue file backing this card."""
        return self._file

    def _build(self, highlight: bool) -> None:
        layout = QHBoxLayout(self)
        layout.setContentsMargins(8, 8, 8, 8)
        layout.setSpacing(8)
        self._layout = layout
        self._thumbnail_widget = self._thumbnail()
        layout.addWidget(self._thumbnail_widget)

        column = QVBoxLayout()
        column.setSpacing(2)

        top = QHBoxLayout()
        top.setSpacing(4)
        name = ElidedLabel(self._file.name)
        name.setProperty("role", "label")
        badge_text = self._file.ext
        if self._file.is_raw:
            badge_text += " · RAW"
        badge = QLabel(badge_text)
        badge.setObjectName("FormatBadge")
        if highlight:
            set_property(badge, "primary", True)
        if self._file.is_error:
            set_property(badge, "state", "error")
        top.addWidget(name, 1)
        top.addWidget(badge, 0)

        bottom = QHBoxLayout()
        bottom.setSpacing(4)
        self._detail = ElidedLabel()
        self._status = IconTextLabel("check_circle", "", IconSize.XS)
        self._status.setObjectName("QueueStatus")
        bottom.addWidget(self._detail, 1)
        bottom.addWidget(self._status, 0)

        column.addLayout(top)
        column.addLayout(bottom)
        layout.addLayout(column, 1)

    def _thumbnail(self) -> QWidget:
        if self._file.is_error:
            frame = QFrame()
            frame.setObjectName("ThumbError")
            frame.setFixedSize(44, 44)
            inner = QVBoxLayout(frame)
            inner.setContentsMargins(0, 0, 0, 0)
            inner.addWidget(GlyphLabel("broken_image", IconSize.LG, "error"), 0, Qt.AlignmentFlag.AlignCenter)
            return frame

        if self._file.thumbnail and self._file.thumbnail.exists():
            return self._thumbnail_label(self._file.thumbnail)
        placeholder = GlyphLabel("image", IconSize.LG, "muted")
        placeholder.setObjectName("QueueThumbLoading")
        return placeholder

    def _thumbnail_label(self, path: Path) -> QWidget:
        label = QLabel()
        label.setObjectName("QueueThumb")
        label.setFixedSize(44, 44)
        label.setPixmap(rounded_pixmap(path, 44))
        return label

    def set_thumbnail(self, path: Path) -> None:
        """Replace the loading placeholder with a generated thumbnail."""
        pixmap = rounded_pixmap(path, 44)
        if pixmap.isNull():
            return
        label = QLabel()
        label.setObjectName("QueueThumb")
        label.setFixedSize(44, 44)
        label.setPixmap(pixmap)
        previous = self._thumbnail_widget
        self._layout.replaceWidget(previous, label)
        previous.setParent(None)
        previous.deleteLater()
        self._thumbnail_widget = label

    def update_estimate(self, options: ProcessingOptions, estimator: EstimationService) -> None:
        """Refresh the size and status line using the shared estimator."""
        if self._file.is_error:
            self._detail.setObjectName("ErrorNote")
            self._detail.setProperty("role", "")
            self._detail.setText(self._file.note)
            self._status.set_glyph_icon("broken_image", IconSize.XS, "error")
            self._status.setText("Skip")
            set_property(self._status, "state", "error")
            return

        estimate = estimator.estimate_file(self._file, options)
        self._detail.setObjectName("")
        self._detail.setProperty("role", "mono-muted")
        self._detail.setText(
            f"{self._file.original_mb:.2f} MB → {format_size(estimate.mb)} {estimate.label}"
        )

        if self._file.status == "done":
            saved = savings_percent(self._file.original_mb, estimate.mb)
            self._status.set_glyph_icon("check_circle", IconSize.XS, "success")
            self._status.setText(f"-{saved:.0f}%")
            set_property(self._status, "state", "done")
        elif self._file.status == "previewing":
            self._status.set_glyph_icon("image", IconSize.XS, "primary")
            self._status.setText("Previewing")
            set_property(self._status, "state", "previewing")
        elif self._file.status == "processing":
            self._status.set_glyph_icon("bolt", IconSize.XS, "primary")
            self._status.setText("Processing")
            set_property(self._status, "state", "previewing")
        else:
            self._status.set_glyph_icon("layers", IconSize.XS, "muted")
            self._status.setText("Queued")
            set_property(self._status, "state", "queued")

    def set_selected(self, selected: bool) -> None:
        """Toggle the selected visual state of the card."""
        set_property(self, "selected", selected)

    def mousePressEvent(self, event) -> None:  # noqa: ANN001 - Qt override
        if event.button() == Qt.MouseButton.LeftButton:
            self.clicked.emit(self._file)
        super().mousePressEvent(event)
