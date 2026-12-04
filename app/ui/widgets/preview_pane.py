"""The centre preview pane: header controls, image preview, and status bar."""

from __future__ import annotations

from pathlib import Path

from PySide6.QtCore import QEasingCurve, QPropertyAnimation, Qt, QTimer, Signal
from PySide6.QtGui import QPainter, QPaintEvent, QPalette, QPen, QPixmap, QResizeEvent
from PySide6.QtWidgets import (
    QGraphicsOpacityEffect,
    QHBoxLayout,
    QLabel,
    QProgressBar,
    QPushButton,
    QScrollArea,
    QStackedWidget,
    QVBoxLayout,
    QWidget,
)

from app.ui.icons import IconSize
from app.ui.widgets.controls import GlyphLabel, IconToolButton, set_property
from app.ui.widgets.file_table import QueueFile

_PREVIEW_MARGIN = 24
_PREVIEW_MIN_SIZE = (640, 400)
_PREVIEW_MAX_SIZE = (1920, 1440)
_FADE_DURATION_MS = 120


class _PreviewSpinner(QWidget):
    """Small indeterminate spinner used while a preview is generated."""

    def __init__(self, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self.setObjectName("PreviewSpinner")
        self.setFixedSize(22, 22)
        self._angle = 0
        self._timer = QTimer(self)
        self._timer.setInterval(70)
        self._timer.timeout.connect(self._advance)

    def start(self) -> None:
        """Animate the spinner."""
        if not self._timer.isActive():
            self._timer.start()

    def stop(self) -> None:
        """Stop the spinner and reset its phase."""
        self._timer.stop()
        self._angle = 0
        self.update()

    def _advance(self) -> None:
        self._angle = (self._angle + 30) % 360
        self.update()

    def paintEvent(self, event: QPaintEvent) -> None:  # noqa: N802 - Qt override
        del event
        painter = QPainter(self)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing)
        pen = QPen(self.palette().color(QPalette.ColorRole.Highlight))
        pen.setWidthF(2.0)
        pen.setCapStyle(Qt.PenCapStyle.RoundCap)
        painter.setPen(pen)
        painter.drawArc(self.rect().adjusted(3, 3, -3, -3), -self._angle * 16, 110 * 16)


class _PreviewPlaceholder(QWidget):
    """Stable placeholder used for idle, loading, and error preview states."""

    retry_requested = Signal()

    def __init__(self, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self.setObjectName("PreviewPlaceholder")
        self._spinner = _PreviewSpinner(self)
        self._icon = GlyphLabel("image", IconSize.XL, "muted")
        self._icon.setObjectName("PreviewPlaceholderIcon")
        self._message = QLabel("No preview yet")
        self._message.setObjectName("PreviewPlaceholderMessage")
        self._message.setProperty("role", "body-sm")
        self._message.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self._message.setWordWrap(True)
        self._retry = QPushButton("Retry")
        self._retry.setObjectName("PreviewRetryButton")
        self._retry.clicked.connect(lambda: self.retry_requested.emit())
        self._retry.hide()

        content = QVBoxLayout()
        content.setContentsMargins(24, 24, 24, 24)
        content.setSpacing(10)
        content.addStretch(1)
        content.addWidget(self._spinner, 0, Qt.AlignmentFlag.AlignCenter)
        content.addWidget(self._icon, 0, Qt.AlignmentFlag.AlignCenter)
        content.addWidget(self._message, 0, Qt.AlignmentFlag.AlignCenter)
        content.addWidget(self._retry, 0, Qt.AlignmentFlag.AlignCenter)
        content.addStretch(1)

        layout = QVBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.addLayout(content)

    def set_state(self, state: str, message: str = "", retry: bool = False) -> None:
        """Render the placeholder for one preview lifecycle state."""
        set_property(self, "state", state)
        loading = state == "loading"
        error = state == "error"
        self._spinner.setVisible(loading)
        if loading:
            self._spinner.start()
        else:
            self._spinner.stop()
        self._icon.setVisible(not loading)
        self._icon.set_glyph("broken_image" if error else "image", IconSize.XL, "error" if error else "muted")
        set_property(self._message, "role", "error" if error else "body-sm")
        self._message.setText(message)
        self._retry.setVisible(error and retry)


class PreviewPane(QWidget):
    """Shows the processed image directly, with zoom and rotation controls."""

    rotation_requested = Signal(int)
    retry_requested = Signal()
    viewport_changed = Signal(int, int)

    def __init__(self, theme: str = "dark", parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self.setObjectName("CenterPane")
        self._theme = theme
        self._original_dims = ""
        self._output_dims = ""
        self._rotation = 0
        self._preview_path: Path | None = None
        self._pixmap: QPixmap | None = None
        self._fit = True
        self._zoom_factor = 1.0
        self._state = "idle"
        self._placeholder_message = "No preview yet"
        self._can_retry = False
        self._fade_animation: QPropertyAnimation | None = None

        root = QVBoxLayout(self)
        root.setContentsMargins(0, 0, 0, 0)
        root.setSpacing(0)
        root.addWidget(self._build_header())

        self._image_label = QLabel()
        self._image_label.setObjectName("PreviewImage")
        self._image_label.setProperty("role", "mono-muted")
        self._image_label.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self._placeholder = _PreviewPlaceholder(self)
        self._placeholder.retry_requested.connect(self.retry_requested)
        self._image_stack = QStackedWidget()
        self._image_stack.setObjectName("PreviewImageStack")
        self._image_stack.addWidget(self._placeholder)
        self._image_stack.addWidget(self._image_label)
        self._scroll_area = QScrollArea()
        self._scroll_area.setObjectName("PreviewScrollArea")
        self._scroll_area.setWidgetResizable(False)
        self._scroll_area.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self._scroll_area.setWidget(self._image_stack)
        self._last_requested_size = self.requested_pixel_size()
        root.addWidget(self._scroll_area, 1)
        root.addWidget(self._build_status())
        self._render_image()

    def _build_header(self) -> QWidget:
        header = QWidget()
        header.setObjectName("PreviewHeader")
        header.setFixedHeight(44)
        layout = QHBoxLayout(header)
        layout.setContentsMargins(16, 0, 16, 0)
        layout.setSpacing(8)

        self._filename = QLabel("—")
        self._filename.setProperty("role", "label")
        self._dimensions = QLabel("")
        self._dimensions.setProperty("role", "mono-muted")
        layout.addWidget(self._filename)
        layout.addWidget(self._dimensions)
        layout.addStretch(1)

        self._rotate_ccw = IconToolButton("rotate_90_degrees_ccw", IconSize.SM, "Rotate 90° left", 28)
        self._rotate_ccw.clicked.connect(lambda: self.rotation_requested.emit(90))
        self._rotate_cw = IconToolButton("rotate_90_degrees_cw", IconSize.SM, "Rotate 90° right", 28)
        self._rotate_cw.clicked.connect(lambda: self.rotation_requested.emit(-90))
        self._rotate_reset = IconToolButton("restart_alt", IconSize.SM, "Reset rotation", 28)
        self._rotate_reset.clicked.connect(lambda: self.rotation_requested.emit(-self._rotation))
        self._rotate_buttons = (self._rotate_ccw, self._rotate_cw, self._rotate_reset)
        layout.addWidget(self._rotate_ccw)
        layout.addWidget(self._rotate_cw)
        layout.addWidget(self._rotate_reset)

        self.set_rotation(0)
        return header

    def _build_status(self) -> QWidget:
        status = QWidget()
        status.setObjectName("StatusBar")
        status.setFixedHeight(44)
        layout = QHBoxLayout(status)
        layout.setContentsMargins(16, 0, 16, 0)
        layout.setSpacing(8)
        layout.addWidget(GlyphLabel("memory", IconSize.MD, "primary"))
        self._status_label = QLabel("Ready · add images to start local processing")
        self._status_label.setProperty("role", "body-sm")
        layout.addWidget(self._status_label, 1)

        self._progress = QProgressBar()
        self._progress.setRange(0, 1)
        self._progress.setValue(0)
        self._progress.setTextVisible(False)
        self._progress.setFixedWidth(160)
        layout.addWidget(self._progress)

        self._progress_label = QLabel("0 / 0 done")
        self._progress_label.setProperty("role", "mono-muted")
        layout.addWidget(self._progress_label)
        return status

    def resizeEvent(self, event: QResizeEvent) -> None:  # noqa: N802 - Qt override
        super().resizeEvent(event)
        if self._fit:
            self._render_image()
        size = self.requested_pixel_size()
        if size != self._last_requested_size:
            self._last_requested_size = size
            self.viewport_changed.emit(*size)

    def requested_pixel_size(self) -> tuple[int, int]:
        """Return the preview pixel budget for the current viewport and DPR."""
        ratio = max(1.0, self.devicePixelRatioF())
        viewport = self._scroll_area.viewport().size()
        width = max(1, viewport.width() - _PREVIEW_MARGIN)
        height = max(1, viewport.height() - _PREVIEW_MARGIN)
        return (
            min(_PREVIEW_MAX_SIZE[0], max(_PREVIEW_MIN_SIZE[0], round(width * ratio))),
            min(_PREVIEW_MAX_SIZE[1], max(_PREVIEW_MIN_SIZE[1], round(height * ratio))),
        )

    def set_file(self, queue_file: QueueFile | None) -> None:
        """Reset the preview when a different queue item is selected."""
        self._preview_path = None
        self._pixmap = None
        self._fit = True
        self._zoom_factor = 1.0
        self._state = "idle"
        self._placeholder_message = "No preview yet"
        self._can_retry = False
        self._stop_fade()
        self._render_image()
        enabled = queue_file is not None and not queue_file.is_error
        for button in self._rotate_buttons:
            button.setEnabled(enabled)
        if queue_file is None:
            self._filename.setText("—")
            self._original_dims = ""
            self._output_dims = ""
            self._dimensions.setText("")
            return
        self._filename.setText(queue_file.name)
        self._original_dims = queue_file.dims
        self._update_dimensions()

    def set_output_dimensions(self, width: int, height: int) -> None:
        """Show the estimated output dimensions in the preview header."""
        self._output_dims = f"{width} × {height} px" if width and height else ""
        self._update_dimensions()

    def _update_dimensions(self) -> None:
        if not self._original_dims:
            self._dimensions.setText("")
        elif self._output_dims:
            self._dimensions.setText(f"{self._original_dims} → {self._output_dims}")
        else:
            self._dimensions.setText(self._original_dims)

    def set_loading(self, message: str = "Loading preview…", *, keep_existing: bool = True) -> None:
        """Enter the loading state, optionally keeping a still-valid preview visible."""
        self._stop_fade()
        self._state = "loading"
        self._placeholder_message = message
        self._can_retry = False
        if not keep_existing or self._pixmap is None:
            self._preview_path = None
            self._pixmap = None
        set_property(self._image_label, "state", "loading" if self._pixmap is not None else "idle")
        self._render_image()

    def set_processed_preview(self, path: Path | None) -> None:
        """Load ``path`` directly into the preview label."""
        pixmap = QPixmap(str(path)) if path is not None and path.exists() else QPixmap()
        if pixmap.isNull():
            self._preview_path = None
            self._pixmap = None
            self._state = "idle"
            self._can_retry = False
            set_property(self._image_label, "state", "idle")
            self._render_image()
            return
        self._preview_path = path
        self._pixmap = pixmap
        self._state = "loaded"
        self._can_retry = False
        set_property(self._image_label, "state", "loaded")
        self._render_image()
        self._fade_in_image()

    def set_error(self, message: str = "Preview unavailable", *, retry: bool = True) -> None:
        """Enter the error state with an optional recovery action."""
        self._stop_fade()
        self._preview_path = None
        self._pixmap = None
        self._state = "error"
        self._placeholder_message = message
        self._can_retry = retry
        set_property(self._image_label, "state", "idle")
        self._render_image()

    @property
    def preview_state(self) -> str:
        """Return the current preview lifecycle state."""
        return self._state

    @property
    def processed_path(self) -> Path | None:
        """Return the temporary processed-preview path, if any."""
        return self._preview_path

    def set_theme(self, theme: str) -> None:
        """Track the active theme; QSS styles the image viewport."""
        self._theme = theme

    def set_rotation(self, rotation: int) -> None:
        """Set the selected file's upright rotation in degrees."""
        self._rotation = rotation % 360

    def set_progress(self, done: int, total: int, status: str | None = None) -> None:
        """Update the batch progress bar, counter, and optional status text."""
        self._progress.setRange(0, max(1, total))
        self._progress.setValue(done)
        self._progress_label.setText(f"{done} / {total} done")
        if status is not None:
            self._status_label.setText(status)

    def set_status(self, text: str, tooltip: str | None = None) -> None:
        """Set the status bar message and optional detailed tooltip."""
        self._status_label.setText(text)
        self._status_label.setToolTip(tooltip or "")

    @property
    def status_text(self) -> str:
        """Return the current status bar message."""
        return self._status_label.text()

    def is_fit(self) -> bool:
        """Return whether the preview is scaled to fit the viewport."""
        return self._fit

    def zoom(self) -> float:
        """Return the current manual zoom factor."""
        return self._zoom_factor

    def set_fit(self) -> None:
        """Scale the image to fit the viewport without enlarging it."""
        self._fit = True
        self._render_image()

    def set_zoom(self, factor: float) -> None:
        """Set manual zoom, where 1.0 means one image pixel per logical pixel."""
        self._fit = False
        self._zoom_factor = min(4.0, max(0.1, factor))
        self._render_image()

    def fit_factor(self) -> float:
        """Return the current fit scale expressed as a 100% zoom factor."""
        return self._fit_scale() * self.devicePixelRatioF()

    def _fit_scale(self) -> float:
        """Return the fit scale, capped at native size."""
        if self._pixmap is None:
            return 1.0
        viewport = self._scroll_area.viewport().size()
        width = max(1, viewport.width() - _PREVIEW_MARGIN)
        height = max(1, viewport.height() - _PREVIEW_MARGIN)
        return min(1.0, width / self._pixmap.width(), height / self._pixmap.height())

    def _render_image(self) -> None:
        viewport = self._scroll_area.viewport().size()
        if self._pixmap is None:
            self._placeholder.set_state(self._state, self._placeholder_message, self._can_retry)
            self._placeholder.resize(viewport)
            self._image_stack.setCurrentWidget(self._placeholder)
            self._image_stack.resize(viewport)
            self._image_label.clear()
            return
        scale = self._fit_scale() if self._fit else self._zoom_factor / self.devicePixelRatioF()
        width = max(1, round(self._pixmap.width() * scale))
        height = max(1, round(self._pixmap.height() * scale))
        scaled = self._pixmap.scaled(
            width,
            height,
            Qt.AspectRatioMode.KeepAspectRatio,
            Qt.TransformationMode.SmoothTransformation,
        )
        self._image_stack.setCurrentWidget(self._image_label)
        self._image_label.setText("")
        self._image_label.setPixmap(scaled)
        self._image_label.resize(scaled.size())
        self._image_stack.resize(scaled.size())

    def _stop_fade(self) -> None:
        if self._fade_animation is not None:
            self._fade_animation.stop()
            self._fade_animation = None
        self._image_label.setGraphicsEffect(None)

    def _fade_in_image(self) -> None:
        self._stop_fade()
        effect = QGraphicsOpacityEffect(self._image_label)
        effect.setOpacity(0.0)
        self._image_label.setGraphicsEffect(effect)
        animation = QPropertyAnimation(effect, b"opacity", self)
        animation.setDuration(_FADE_DURATION_MS)
        animation.setStartValue(0.0)
        animation.setEndValue(1.0)
        animation.setEasingCurve(QEasingCurve.Type.OutCubic)
        animation.finished.connect(lambda item=animation: self._clear_fade(item))
        self._fade_animation = animation
        animation.start()

    def _clear_fade(self, animation: QPropertyAnimation) -> None:
        if self._fade_animation is animation:
            self._fade_animation = None
            self._image_label.setGraphicsEffect(None)
