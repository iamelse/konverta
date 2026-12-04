"""Frameless main window composing the three-pane Konverta workstation."""

from __future__ import annotations

import contextlib
import shutil
import tempfile
from collections.abc import Callable
from dataclasses import replace
from pathlib import Path

from PySide6.QtCore import QEvent, QPoint, QRunnable, Qt, QThreadPool, QTimer, QUrl, Signal
from PySide6.QtGui import QAction, QColor, QDesktopServices, QGuiApplication, QKeySequence, QMouseEvent
from PySide6.QtWidgets import (
    QApplication,
    QDialog,
    QFileDialog,
    QGraphicsDropShadowEffect,
    QHBoxLayout,
    QLabel,
    QMainWindow,
    QMenu,
    QSizeGrip,
    QToolTip,
    QVBoxLayout,
    QWidget,
    QWidgetAction,
)

from app.core.config import AppSettings
from app.core.constants import APP_NAME, APP_VERSION, IMAGE_DIALOG_FILTER, WINDOW_TITLE
from app.core.estimation import format_size, savings_percent
from app.core.history import HistoryRecord, now_timestamp
from app.core.privacy import cleanup_stale_temp_dirs
from app.core.processing import ProcessingOptions, RawOptions, ResizeOptions
from app.core.transform import output_size
from app.engines.pillow_engine import available_formats
from app.services.compression_service import CompressionService, ProcessResult
from app.services.estimation_service import EstimationService
from app.services.history_service import HistoryService
from app.services.import_registry import ImportRegistry, normalize_path_key
from app.services.import_service import ImportSummary
from app.services.preview_scheduler import PreviewScheduler
from app.ui.dialogs.confirm_dialog import ConfirmDialog
from app.ui.dialogs.export_dialog import ExportDialog, ExportFlowState, ExportPhase
from app.ui.dialogs.history_dialog import HistoryDialog
from app.ui.dialogs.settings_dialog import SettingsDialog
from app.ui.icons import IconSize, app_icon, apply_pointer_cursors, refresh_icons
from app.ui.pages.compress import InspectorPanel
from app.ui.theme import apply_theme
from app.ui.widgets.controls import (
    CloseButton,
    Divider,
    GlyphLabel,
    IconTextButton,
    IconToolButton,
    PaneSplitter,
    set_property,
)
from app.ui.widgets.file_table import QueueFile
from app.ui.widgets.preview_pane import PreviewPane
from app.ui.widgets.sidebar import BatchQueuePanel
from app.workers.base import ImportResult, WorkerError, WorkerOutcome
from app.workers.import_worker import ImportWorker
from app.workers.preview_worker import PreviewOutcome, PreviewWorker, ThumbnailOutcome, ThumbnailWorker
from app.workers.processing_worker import ProcessingWorker

_WINDOW_SHADOW_MARGIN = 16
_WINDOW_SHADOW_BLUR = 16
_WINDOW_SHADOW_OFFSET_Y = 4


class _ImportMenuActionWidget(QWidget):
    """Two-line Import menu item that activates its action on click."""

    def __init__(self, on_activate: Callable[[], None], parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self._on_activate = on_activate
        self.setObjectName("ImportMenuItem")
        self.setAttribute(Qt.WidgetAttribute.WA_Hover, True)
        self.setCursor(Qt.CursorShape.PointingHandCursor)

    def mouseReleaseEvent(self, event: QMouseEvent) -> None:
        """Trigger the parent action when the item is clicked."""
        if event.button() == Qt.MouseButton.LeftButton:
            self._on_activate()
        super().mouseReleaseEvent(event)


class TitleBar(QWidget):
    """Custom frameless title bar with branding, theme switch, and window controls."""

    theme_clicked = Signal()
    minimize_clicked = Signal()
    maximize_clicked = Signal()
    close_clicked = Signal()

    def __init__(self, theme: str = "dark", parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self.setObjectName("TitleBar")
        self.setFixedHeight(40)
        self._drag_offset: QPoint | None = None

        layout = QHBoxLayout(self)
        layout.setContentsMargins(12, 0, 8, 0)
        layout.setSpacing(8)

        logo = QLabel()
        logo.setObjectName("LogoBadge")
        logo.setFixedSize(24, 24)
        logo.setPixmap(app_icon().pixmap(24, 24))
        layout.addWidget(logo)

        title = QLabel(APP_NAME)
        title.setObjectName("AppTitle")
        layout.addWidget(title)

        separator = QLabel("|")
        separator.setProperty("role", "label-sm")
        layout.addWidget(separator)

        subtitle = QLabel(f"Your Local Image Converter v{APP_VERSION}")
        subtitle.setObjectName("AppSubtitle")
        layout.addWidget(subtitle)

        layout.addStretch(1)

        self.theme_button = IconTextButton("light_mode", "Light Mode", IconSize.SM)
        self.theme_button.setProperty("variant", "ghost")
        self.theme_button.clicked.connect(self.theme_clicked)
        layout.addWidget(self.theme_button)

        divider = Divider(vertical=True)
        divider.setFixedHeight(16)
        layout.addWidget(divider)

        self._minimize = IconToolButton("minimize", IconSize.MD, "Minimize window")
        self._minimize.clicked.connect(self.minimize_clicked)
        self._maximize = IconToolButton("maximize", IconSize.SM, "Maximize")
        self._maximize.clicked.connect(self.maximize_clicked)
        self._close = CloseButton()
        self._close.clicked.connect(self.close_clicked)
        for button in (self._minimize, self._maximize, self._close):
            layout.addWidget(button)

        self.set_theme(theme)

    def set_theme(self, theme: str) -> None:
        """Update the theme toggle caption to reflect the target theme."""
        if theme == "dark":
            self.theme_button.set_icon_text("light_mode", "Light Mode")
        else:
            self.theme_button.set_icon_text("dark_mode", "Dark Mode")

    def set_maximized(self, maximized: bool) -> None:
        """Update the maximize icon and tooltip for the window state."""
        if maximized:
            self._maximize.set_icon_name("restore")
            self._maximize.setToolTip("Restore Down")
            self._maximize.setAccessibleName("Restore Down")
        else:
            self._maximize.set_icon_name("maximize")
            self._maximize.setToolTip("Maximize")
            self._maximize.setAccessibleName("Maximize")

    def sync_window_state(self) -> None:
        """Synchronize the maximize control with the actual window state."""
        self.set_maximized(self.window().isMaximized())

    def mousePressEvent(self, event) -> None:  # noqa: ANN001 - Qt override
        if event.button() == Qt.MouseButton.LeftButton and not self.window().isMaximized():
            self._drag_offset = event.globalPosition().toPoint() - self.window().frameGeometry().topLeft()
            event.accept()
            return
        super().mousePressEvent(event)

    def mouseMoveEvent(self, event) -> None:  # noqa: ANN001 - Qt override
        if self._drag_offset is not None and event.buttons() & Qt.MouseButton.LeftButton:
            self.window().move(event.globalPosition().toPoint() - self._drag_offset)
            event.accept()
            return
        super().mouseMoveEvent(event)

    def mouseReleaseEvent(self, event) -> None:  # noqa: ANN001 - Qt override
        self._drag_offset = None
        super().mouseReleaseEvent(event)

    def mouseDoubleClickEvent(self, event) -> None:  # noqa: ANN001 - Qt override
        if event.button() == Qt.MouseButton.LeftButton:
            self.maximize_clicked.emit()
            event.accept()
            return
        super().mouseDoubleClickEvent(event)


class MainWindow(QMainWindow):
    """Top-level frameless window hosting the queue, preview, and inspector panes."""

    def __init__(self, settings: AppSettings) -> None:
        super().__init__()
        self._settings = settings
        self._theme = settings.resolved_theme()
        self._settings_dialog: SettingsDialog | None = None
        self._history = HistoryService()
        self._history_dialog: HistoryDialog | None = None
        self._export_dialog: ExportDialog | None = None
        self._overwrite_export = False
        self._import_registry = ImportRegistry()
        self._active_workers: list[QRunnable] = []
        self._import_workers: list[ImportWorker] = []
        self._export_worker: ProcessingWorker | None = None
        self._export_entries: list[tuple[QueueFile, Path]] = []
        self._export_options: ProcessingOptions | None = None
        self._export_output_dir = ""
        self._export_cancel_requested = False
        self._export_progress_done = 0
        self._export_progress_total = 0
        self._last_output_dir = ""
        cleanup_stale_temp_dirs(0 if settings.temp_cleanup == "on_launch" else 86400)
        self._preview_dir = Path(tempfile.mkdtemp(prefix="konverta-preview-"))
        self._preview_pool = QThreadPool(self)
        self._preview_pool.setMaxThreadCount(2)
        self._preview_pool.setExpiryTimeout(1000)
        self._preview_scheduler = PreviewScheduler(max_concurrent=2)
        self._preview_workers: list[PreviewWorker] = []
        self._preview_token = 0
        self._preview_identity: str | None = None
        self._preview_busy_file: QueueFile | None = None
        self._thumbnail_pool = QThreadPool(self)
        self._thumbnail_pool.setMaxThreadCount(1)
        self._thumbnail_workers: list[ThumbnailWorker] = []
        self._pending_thumbnails: dict[QueueFile, int] = {}
        self._thumbnail_token = 0
        self._closing = False
        self._selected_file: QueueFile | None = None
        self._panes_ready = False
        self._preview_timer = QTimer(self)
        self._preview_timer.setSingleShot(True)
        self._preview_timer.setInterval(250)
        self._preview_timer.timeout.connect(self._request_preview)
        self._pane_persist_timer = QTimer(self)
        self._pane_persist_timer.setSingleShot(True)
        self._pane_persist_timer.setInterval(300)
        self._pane_persist_timer.timeout.connect(self._save_pane_width)

        self.setWindowTitle(WINDOW_TITLE)
        self.setWindowIcon(app_icon())
        self.setWindowFlags(Qt.WindowType.FramelessWindowHint | Qt.WindowType.Window)
        self.setAttribute(Qt.WidgetAttribute.WA_TranslucentBackground, True)
        self.setMinimumSize(1100, 700)
        self.resize(1320, 840)

        self._build()
        self._setup_shortcuts()
        QTimer.singleShot(0, self._restore_pane_width)
        self._size_grip = QSizeGrip(self)
        apply_pointer_cursors(self)
        self._apply_theme(self._theme)
        self._restore_settings()
        self._apply_runtime_settings()
        QGuiApplication.styleHints().colorSchemeChanged.connect(self._on_system_theme_changed)
        self._sync_preview()
        self._on_file_selected(self.queue.current_file)
        self._refresh_summary()
        self._refresh_footer_state()
        self.title_bar.sync_window_state()

    def _setup_shortcuts(self) -> None:
        bindings = (
            ("Ctrl+O", self._on_import_files),
            ("Ctrl+Shift+O", self._on_import_folder),
            ("Ctrl+Return", self._on_export),
            ("Ctrl+H", self._on_open_history),
            ("Ctrl+,", self._on_open_settings),
        )
        self._shortcuts: list[QAction] = []
        for sequence, callback in bindings:
            action = QAction(self)
            action.setShortcut(QKeySequence(sequence))
            action.setShortcutContext(Qt.ShortcutContext.WindowShortcut)
            action.triggered.connect(callback)
            self.addAction(action)
            self._shortcuts.append(action)

    def _build(self) -> None:
        frame = QWidget()
        frame.setObjectName("WindowFrame")
        frame_layout = QVBoxLayout(frame)
        frame_layout.setContentsMargins(
            _WINDOW_SHADOW_MARGIN,
            _WINDOW_SHADOW_MARGIN,
            _WINDOW_SHADOW_MARGIN,
            _WINDOW_SHADOW_MARGIN,
        )
        frame_layout.setSpacing(0)
        self._frame_layout = frame_layout
        self.setCentralWidget(frame)

        surface = QWidget()
        surface.setObjectName("WindowSurface")
        surface_layout = QVBoxLayout(surface)
        surface_layout.setContentsMargins(0, 0, 0, 0)
        surface_layout.setSpacing(0)
        self._window_surface = surface
        frame_layout.addWidget(surface)

        central = QWidget()
        central.setObjectName("Root")
        self._window_root = central
        surface_layout.addWidget(central)
        root = QVBoxLayout(central)
        root.setContentsMargins(0, 0, 0, 0)
        root.setSpacing(0)

        self.title_bar = TitleBar(self._theme)
        self.title_bar.theme_clicked.connect(self._toggle_theme)
        self.title_bar.minimize_clicked.connect(self.showMinimized)
        self.title_bar.maximize_clicked.connect(self._toggle_maximize)
        self.title_bar.close_clicked.connect(self.close)
        root.addWidget(self.title_bar)
        root.addWidget(self._build_toolbar())

        self._estimator = EstimationService()
        self.queue = BatchQueuePanel()
        self.queue.set_estimation_service(self._estimator)
        self.preview = PreviewPane(self._theme)
        self.inspector = InspectorPanel(
            self._theme,
            available_formats(),
            self._settings.output_directory,
            self._settings.filename_suffix,
        )

        rest = QWidget()
        rest_layout = QHBoxLayout(rest)
        rest_layout.setContentsMargins(0, 0, 0, 0)
        rest_layout.setSpacing(0)
        rest_layout.addWidget(self.preview, 1)
        rest_layout.addWidget(Divider(vertical=True))
        rest_layout.addWidget(self.inspector, 0)

        self._panes = PaneSplitter()
        self._panes.addWidget(self.queue)
        self._panes.addWidget(rest)
        self._panes.setStretchFactor(1, 1)
        self._panes.splitterMoved.connect(self._schedule_pane_width_persist)
        root.addWidget(self._panes, 1)

        self.queue.selected_changed.connect(self._on_file_selected)
        self.queue.selection_scope_changed.connect(self._on_selection_scope_changed)
        self.queue.visible_files_changed.connect(self._on_visible_files_changed)
        self.preview.rotation_requested.connect(self._on_rotation_requested)
        self.preview.retry_requested.connect(self._on_preview_retry)
        self.preview.viewport_changed.connect(self._on_preview_viewport_changed)
        self.queue.add_requested.connect(self._on_import_files)
        self.queue.files_dropped.connect(self._on_files_dropped)
        self.queue.queue_changed.connect(self._on_queue_changed)
        self.inspector.format_changed.connect(self._on_format_changed)
        self.inspector.quality_changed.connect(self._on_quality_changed)
        self.inspector.settings_changed.connect(self._on_settings_changed)
        self.inspector.compression.preset_changed.connect(self._on_preset_changed)
        self.inspector.compression.png_effort_changed.connect(self._on_png_effort_changed)
        self.inspector.compression.tiff_compression_changed.connect(self._on_tiff_compression_changed)
        self.inspector.resize.settings_changed.connect(self._persist_resize)
        self.inspector.raw.settings_changed.connect(self._persist_raw)
        self.inspector.export_requested.connect(self._on_export)
        self.inspector.export_selected_requested.connect(self._on_export_selected)
        self.inspector.cancel_requested.connect(self._on_cancel_export)
        self.inspector.retry_requested.connect(self._on_retry_failed)

    def _build_toolbar(self) -> QWidget:
        bar = QWidget()
        bar.setObjectName("Toolbar")
        bar.setFixedHeight(44)
        layout = QHBoxLayout(bar)
        layout.setContentsMargins(16, 0, 16, 0)
        layout.setSpacing(8)

        import_button = IconTextButton("add_photo_alternate", "Import", IconSize.SM)
        import_button.setObjectName("ImportButton")
        import_button.setAccessibleName("Import")
        import_button.setToolTip("Import images from files or a folder (Ctrl+O)")
        import_button.setMenu(self._build_import_menu(import_button))
        clear = IconTextButton("playlist_remove", "Clear Completed", IconSize.SM)
        clear.clicked.connect(self._on_clear_completed)
        for button in (import_button, clear):
            layout.addWidget(button)

        layout.addStretch(1)

        queue_label = QLabel("Queue:")
        queue_label.setProperty("role", "label-sm")
        self._queue_summary = QLabel()
        self._queue_summary.setProperty("role", "mono")
        layout.addWidget(queue_label)
        layout.addWidget(self._queue_summary)

        divider = Divider(vertical=True)
        divider.setFixedHeight(16)
        layout.addWidget(divider)

        estimate_label = QLabel("Est. Output:")
        estimate_label.setProperty("role", "label-sm")
        self._estimate_summary = QLabel()
        self._estimate_summary.setObjectName("EstSummary")
        layout.addWidget(estimate_label)
        layout.addWidget(self._estimate_summary)

        divider_after_estimate = Divider(vertical=True)
        divider_after_estimate.setFixedHeight(16)
        layout.addWidget(divider_after_estimate)

        history_button = IconTextButton("history", "History", IconSize.SM)
        history_button.setObjectName("HistoryButton")
        history_button.setProperty("variant", "ghost")
        history_button.setToolTip("View previous processing sessions (Ctrl+H)")
        history_button.clicked.connect(self._on_open_history)
        layout.addWidget(history_button)

        settings_button = IconTextButton("settings", "Settings", IconSize.SM)
        settings_button.setProperty("variant", "ghost")
        settings_button.setToolTip("Open application settings (Ctrl+,)")
        settings_button.clicked.connect(self._on_open_settings)
        layout.addWidget(settings_button)
        return bar

    def _build_import_menu(self, parent: QWidget) -> QMenu:
        menu = QMenu(parent)
        menu.setObjectName("ImportMenu")
        menu.addAction(
            self._import_menu_action(
                menu,
                "add_photo_alternate",
                "Import Files",
                "Select multiple images from your computer",
                self._on_import_files,
                "ImportFilesAction",
            )
        )
        menu.addAction(
            self._import_menu_action(
                menu,
                "create_new_folder",
                "Import Folder",
                "Import supported images from a selected folder",
                self._on_import_folder,
                "ImportFolderAction",
            )
        )
        return menu

    def _import_menu_action(
        self,
        menu: QMenu,
        icon_name: str,
        title: str,
        description: str,
        callback: Callable[[], None],
        object_name: str,
    ) -> QWidgetAction:
        action = QWidgetAction(menu)
        action.setObjectName(object_name)
        action.setText(title)
        action.setToolTip(description)
        action.setStatusTip(description)
        action.triggered.connect(callback)

        widget = _ImportMenuActionWidget(action.trigger, menu)
        layout = QHBoxLayout(widget)
        layout.setContentsMargins(10, 8, 10, 8)
        layout.setSpacing(10)

        icon = GlyphLabel(icon_name, IconSize.SM, parent=widget)
        icon.setFixedWidth(int(IconSize.SM))
        text = QVBoxLayout()
        text.setSpacing(2)
        title_label = QLabel(title, widget)
        title_label.setObjectName("ImportMenuTitle")
        title_label.setProperty("role", "label")
        description_label = QLabel(description, widget)
        description_label.setObjectName("ImportMenuDescription")
        description_label.setProperty("role", "menu-description")
        description_label.setWordWrap(True)
        text.addWidget(title_label)
        text.addWidget(description_label)
        layout.addWidget(icon)
        layout.addLayout(text, 1)

        action.setDefaultWidget(widget)
        return action

    def _setting_bool(self, key: str) -> bool:
        return str(self._settings.value(key)).lower() in {"1", "true"}

    def _restore_settings(self) -> None:
        self.inspector.format_section.set_format(self._settings.output_format)
        self.inspector.compression.set_quality(self._settings.quality)
        self.inspector.compression.set_png_effort(self._settings.png_effort)
        self.inspector.compression.set_tiff_compression(self._settings.tiff_compression)
        self.inspector.resize.set_options(
            ResizeOptions(
                mode=str(self._settings.value("resize/mode")),
                width=int(self._settings.value("resize/width")),
                height=int(self._settings.value("resize/height")),
                percent=int(self._settings.value("resize/scale_percent")),
                lock_aspect=self._setting_bool("resize/lock_aspect"),
            )
        )
        try:
            exposure = float(self._settings.value("raw/exposure"))
        except (TypeError, ValueError):
            exposure = 0.0
        try:
            bit_depth = int(self._settings.value("raw/bit_depth"))
        except (TypeError, ValueError):
            bit_depth = 8
        self.inspector.raw.set_options(
            RawOptions(
                white_balance=str(self._settings.value("raw/white_balance")),
                exposure=exposure,
                color_space=str(self._settings.value("raw/color_space")),
                bit_depth=bit_depth,
            )
        )
        self.inspector.set_output_config(self._settings.output_directory, self._settings.filename_suffix)

    def _apply_theme(self, theme: str) -> None:
        self._theme = theme
        app = QApplication.instance()
        if app is not None:
            apply_theme(app, theme)
        self.title_bar.set_theme(theme)
        self.preview.set_theme(theme)
        self.inspector.set_theme(theme)
        refresh_icons(self)
        self._apply_window_chrome()

    def _apply_window_chrome(self) -> None:
        maximized = self.isMaximized()
        set_property(self._window_root, "windowState", "maximized" if maximized else "windowed")
        margin = 0 if maximized else _WINDOW_SHADOW_MARGIN
        self._frame_layout.setContentsMargins(margin, margin, margin, margin)
        if maximized:
            self._window_surface.setGraphicsEffect(None)
            return
        color = QColor("#000000" if self._theme == "dark" else "#3C4050")
        color.setAlpha(150 if self._theme == "dark" else 80)
        effect = QGraphicsDropShadowEffect(self._window_surface)
        effect.setBlurRadius(_WINDOW_SHADOW_BLUR)
        effect.setOffset(0, _WINDOW_SHADOW_OFFSET_Y)
        effect.setColor(color)
        self._window_surface.setGraphicsEffect(effect)

    def _apply_runtime_settings(self) -> None:
        QThreadPool.globalInstance().setMaxThreadCount(self._settings.max_jobs)
        app = QApplication.instance()
        if app is not None:
            font = app.font()
            font.setPixelSize(12 if self._settings.density == "compact" else 13)
            app.setFont(font)
        set_property(self._window_root, "density", self._settings.density)

    def _on_system_theme_changed(self, _scheme: object) -> None:
        if self._settings.theme == "system":
            self._apply_theme(self._settings.resolved_theme())

    def _on_open_settings(self) -> None:
        if self._settings_dialog is None:
            dialog = SettingsDialog(self._settings, self)
            self._settings_dialog = dialog
            dialog.open_output_requested.connect(self._on_open_output)
            dialog.finished.connect(lambda: setattr(self, "_settings_dialog", None))
        self._settings_dialog.exec()
        self._restore_settings()
        self._apply_runtime_settings()
        self._apply_theme(self._settings.resolved_theme())
        self._sync_preview()
        self._refresh_summary()

    def _on_open_history(self) -> None:
        if self._history_dialog is None:
            dialog = HistoryDialog(self._history, self)
            self._history_dialog = dialog
            dialog.finished.connect(lambda: setattr(self, "_history_dialog", None))
        self._history_dialog.refresh()
        self._history_dialog.exec()

    def _toggle_theme(self) -> None:
        new_theme = "light" if self._theme == "dark" else "dark"
        self._settings.theme = new_theme
        self._apply_theme(new_theme)

    def _toggle_maximize(self) -> None:
        if self.isMaximized():
            self.showNormal()
        else:
            self.showMaximized()
        self.title_bar.sync_window_state()
        self._apply_window_chrome()

    def _sync_preview(self) -> None:
        self.queue.update_estimates(self.inspector.options())

    def _on_settings_changed(self) -> None:
        self._refresh_summary()
        self._sync_preview()
        self._update_output_dimensions()
        self._invalidate_preview()
        file = self._selected_file
        if file is None or file.source is None or file.is_error:
            return
        self._preview_timer.start()

    def _update_output_dimensions(self) -> None:
        file = self._selected_file
        if file is None or file.is_error or not file.width or not file.height:
            self.preview.set_output_dimensions(0, 0)
            return
        width, height = output_size(
            (file.width, file.height),
            rotation=file.rotation,
            resize=self.inspector.resize.options,
        )
        self.preview.set_output_dimensions(width, height)

    def _track_worker(self, worker: QRunnable) -> None:
        if worker not in self._active_workers:
            self._active_workers.append(worker)

    def _untrack_worker(self, worker: QRunnable) -> None:
        if worker in self._active_workers:
            self._active_workers.remove(worker)

    def _invalidate_preview(self) -> None:
        self._preview_token += 1
        self._preview_timer.stop()
        self._preview_scheduler.clear()
        for worker in list(self._preview_workers):
            worker.cancel()

    def _set_preview_busy(self, file: QueueFile | None, busy: bool) -> None:
        previous = self._preview_busy_file
        if previous is not None and previous is not file and previous.status == "previewing":
            previous.status = "queued"
            self.queue.update_files([previous])
        if file is None:
            self._preview_busy_file = None
            return
        if busy:
            if file.status in {"queued", "previewing"}:
                file.status = "previewing"
                self._preview_busy_file = file
                self.queue.update_files([file])
            return
        if file.status == "previewing":
            file.status = "queued"
            self.queue.update_files([file])
        if self._preview_busy_file is file:
            self._preview_busy_file = None

    def _is_current_preview_worker(self, worker: PreviewWorker) -> bool:
        return (
            worker.token == self._preview_token
            and worker.identity == self._preview_identity
            and not worker.cancelled
        )

    def _on_file_selected(self, queue_file: QueueFile | None) -> None:
        self._invalidate_preview()
        self._set_preview_busy(self._preview_busy_file, False)
        self._selected_file = queue_file
        self._preview_identity = (
            normalize_path_key(queue_file.source)
            if queue_file is not None and queue_file.source is not None
            else None
        )
        self.preview.set_file(queue_file)
        self.preview.set_rotation(queue_file.rotation if queue_file is not None else 0)
        self.inspector.set_source_info(queue_file)
        if queue_file is None:
            self.inspector.set_original_dimensions(0, 0)
            self.preview.set_output_dimensions(0, 0)
            return
        self.inspector.set_original_dimensions(queue_file.width, queue_file.height, queue_file.rotation)
        self._update_output_dimensions()
        self._schedule_visible_thumbnails()
        if queue_file.is_error:
            self.preview.set_error(f"Could not decode {queue_file.name}", retry=False)
            self.preview.set_status(f"Could not decode {queue_file.name}")
            return
        self.preview.set_loading(f"Loading preview for {queue_file.name}…", keep_existing=False)
        self.preview.set_status(f"Previewing {queue_file.name}")
        self._preview_timer.start()

    def _on_selection_scope_changed(self, _files: object) -> None:
        self._refresh_footer_state()

    def _on_rotation_requested(self, delta: int) -> None:
        file = self._selected_file
        if file is None or file.is_error:
            return
        file.rotation = (file.rotation + delta) % 360
        self.preview.set_rotation(file.rotation)
        self._update_output_dimensions()
        self._request_preview()

    def _request_preview(self) -> None:
        self._invalidate_preview()
        file = self._selected_file
        if file is None or file.source is None or file.is_error:
            return
        identity = self._preview_identity or normalize_path_key(file.source)
        self._preview_identity = identity
        self.preview.set_loading("Generating preview…", keep_existing=True)
        self._set_preview_busy(file, True)
        options = replace(self.inspector.options(), rotation=file.rotation)
        worker = PreviewWorker(
            file.source,
            options,
            self._preview_dir,
            self._preview_token,
            identity=identity,
            thumbnail=file.thumbnail,
            maximum=self.preview.requested_pixel_size(),
        )
        self._preview_scheduler.submit(worker, priority=100)
        self._pump_preview_scheduler()

    def _on_preview_viewport_changed(self, width: int, height: int) -> None:
        del width, height
        if self._closing or self._selected_file is None or self._selected_file.is_error:
            return
        if not self._preview_timer.isActive():
            self._preview_timer.start()

    def _on_preview_retry(self) -> None:
        if self._selected_file is not None and not self._selected_file.is_error:
            self._request_preview()

    def _on_visible_files_changed(self) -> None:
        self._schedule_visible_thumbnails()

    def _schedule_visible_thumbnails(self) -> None:
        if self._closing:
            return
        candidates = [self.queue.current_file, *self.queue.visible_files]
        for file in dict.fromkeys(candidates):
            if file is None or file.is_error or file.thumbnail is not None or file.source is None:
                continue
            if file in self._pending_thumbnails:
                continue
            self._thumbnail_token += 1
            token = self._thumbnail_token
            self._pending_thumbnails[file] = token
            worker = ThumbnailWorker(file.source, self._preview_dir, token)
            self._thumbnail_workers.append(worker)
            worker.signals.completed.connect(
                lambda outcome, item=file: self._on_thumbnail_completed(item, outcome)
            )
            worker.signals.finished.connect(
                lambda result, item=worker: self._on_thumbnail_finished(item, result)
            )
            self._thumbnail_pool.start(worker)

    def _on_thumbnail_completed(self, file: QueueFile, outcome: ThumbnailOutcome) -> None:
        if not outcome.ok or outcome.path is None or file.thumbnail is not None:
            return
        file.thumbnail = outcome.path
        self.queue.set_thumbnail(file, outcome.path)

    def _on_thumbnail_finished(self, worker: ThumbnailWorker, outcome: WorkerOutcome) -> None:
        del outcome
        if worker in self._thumbnail_workers:
            self._thumbnail_workers.remove(worker)
        for file, token in list(self._pending_thumbnails.items()):
            if token == worker.token:
                self._pending_thumbnails.pop(file, None)

    def _pump_preview_scheduler(self) -> None:
        """Start queued previews while a dedicated preview slot is free."""
        if self._closing:
            return
        while self._preview_scheduler.active_count < self._preview_scheduler.max_concurrent:
            worker = self._preview_scheduler.take_next()
            if worker is None:
                return
            self._preview_workers.append(worker)
            self._track_worker(worker)
            worker.signals.completed.connect(self._on_preview_completed)
            worker.signals.error.connect(lambda error, item=worker: self._on_preview_error(item, error))
            worker.signals.finished.connect(lambda result, item=worker: self._on_worker_finished(item, result))
            self._preview_pool.start(worker)

    def _on_preview_completed(self, outcome: PreviewOutcome) -> None:
        if outcome.cancelled or outcome.token != self._preview_token or outcome.identity != self._preview_identity:
            return
        if outcome.path is None:
            return
        file = self._selected_file
        self._set_preview_busy(file, False)
        self.preview.set_processed_preview(outcome.path)
        if self._export_worker is None and self.preview.status_text.startswith("Previewing"):
            self.preview.set_status(f"Processed preview ready for {outcome.source.name}")

    def _on_preview_error(self, worker: PreviewWorker, error: WorkerError) -> None:
        if not self._is_current_preview_worker(worker):
            return
        self._set_preview_busy(self._selected_file, False)
        self.preview.set_error("Preview unavailable", retry=worker.request.source.exists())
        if self._export_worker is None:
            self.preview.set_status(f"Preview unavailable for {worker.request.source.name}: {error.message}")

    def _on_worker_finished(self, worker: QRunnable, outcome: WorkerOutcome) -> None:
        self._untrack_worker(worker)
        if worker in self._preview_workers:
            self._preview_workers.remove(worker)
        if isinstance(worker, PreviewWorker):
            self._preview_scheduler.finished()
            self._pump_preview_scheduler()
        if isinstance(worker, ImportWorker):
            if worker in self._import_workers:
                self._import_workers.remove(worker)
            self._refresh_footer_state()
            if self._export_worker is None and not outcome.ok:
                if outcome.cancelled:
                    self.preview.set_status("Import cancelled")
                elif outcome.error is not None:
                    self.preview.set_status(str(outcome.error))
            return
        if isinstance(worker, ProcessingWorker):
            self._on_export_finished(outcome)
            return
        if isinstance(worker, PreviewWorker) and not self._is_current_preview_worker(worker):
            return

    def _on_format_changed(self, fmt: str) -> None:
        self._settings.output_format = fmt
        self.inspector.compression.set_format(fmt)
        self._sync_preview()
        self._refresh_summary()

    def _on_quality_changed(self, quality: int) -> None:
        self._settings.quality = quality
        self._sync_preview()
        self._refresh_summary()

    def _on_preset_changed(self, preset: str) -> None:
        self._settings.preset = preset

    def _on_png_effort_changed(self, effort: int) -> None:
        self._settings.png_effort = effort
        self._sync_preview()
        self._refresh_summary()

    def _on_tiff_compression_changed(self, compression: str) -> None:
        self._settings.tiff_compression = compression
        self._sync_preview()
        self._refresh_summary()

    def _schedule_pane_width_persist(self) -> None:
        if self._panes_ready:
            self._pane_persist_timer.start()

    def _save_pane_width(self) -> None:
        sizes = self._panes.sizes()
        if len(sizes) >= 2 and sizes[0] > 0:
            self._settings.queue_width = sizes[0]

    def _restore_pane_width(self) -> None:
        self._pane_persist_timer.stop()
        total = self._panes.width()
        if total <= 0:
            self._panes_ready = True
            return
        width = min(self._settings.queue_width, max(240, total - 400))
        self._panes.blockSignals(True)
        self._panes.setSizes([width, max(1, total - width)])
        self._panes.blockSignals(False)
        self._panes_ready = True

    def _persist_resize(self) -> None:
        options = self.inspector.resize.options
        self._settings.set_value("resize/mode", options.mode)
        self._settings.set_value("resize/width", options.width)
        self._settings.set_value("resize/height", options.height)
        self._settings.set_value("resize/scale_percent", options.percent)
        self._settings.set_value("resize/lock_aspect", options.lock_aspect)
        self._sync_preview()
        self._refresh_summary()

    def _persist_raw(self) -> None:
        options = self.inspector.raw.options
        self._settings.set_value("raw/white_balance", options.white_balance)
        self._settings.set_value("raw/exposure", options.exposure)
        self._settings.set_value("raw/color_space", options.color_space)
        self._settings.set_value("raw/bit_depth", options.bit_depth)

    def _on_queue_changed(self) -> None:
        self._import_registry.rebuild_queue(
            file.source for file in self.queue.all_files if file.source is not None
        )
        self._refresh_summary()
        self._refresh_footer_state()

    def _refresh_summary(self) -> None:
        files = [f for f in self.queue.all_files if not f.is_error]
        options = self.inspector.options()
        count = len(files)
        original = sum(f.original_mb for f in files)
        estimated = sum(
            self._estimator.estimate(f.original_mb, f.ext, options, f.width, f.height)
            for f in files
        )
        self._queue_summary.setText(f"{count} files ({original:.1f} MB)")
        self._estimate_summary.setText(f"~{format_size(estimated)} (-{savings_percent(original, estimated):.1f}%)")

    def _refresh_footer_state(self) -> None:
        """Synchronize both export actions with queue, selection, import, and export state."""
        running = self._export_worker is not None
        importing = bool(self._import_workers)
        ready_all = [
            file for file in self.queue.all_files if not file.is_error and file.source is not None
        ]
        ready_selected = [
            file for file in self.queue.selected_files if not file.is_error and file.source is not None
        ]

        if running:
            export_hint = "Compression in progress"
            selected_hint = "Compression in progress"
        elif importing:
            export_hint = "Wait for import to finish"
            selected_hint = "Wait for import to finish"
        else:
            export_hint = "" if ready_all else "Import at least one image before compressing"
            selected_hint = "" if ready_selected else "Select ready files to compress"

        self.inspector.set_action_state(
            can_export=not running and not importing and bool(ready_all),
            can_export_selected=not running and not importing and bool(ready_selected),
            running=running,
            all_count=len(ready_all),
            selected_count=len(ready_selected),
            export_hint=export_hint,
            selected_hint=selected_hint,
        )

    def _on_import_files(self) -> None:
        paths, _ = QFileDialog.getOpenFileNames(self, "Import images", "", IMAGE_DIALOG_FILTER)
        self._import_paths(paths)

    def _on_import_folder(self) -> None:
        directory = QFileDialog.getExistingDirectory(self, "Import folder")
        if directory:
            self._import_paths([directory])

    def _on_files_dropped(self, paths: list[str]) -> None:
        self._import_paths(paths)

    def _import_paths(self, paths: list[str]) -> None:
        if not paths:
            return
        worker = ImportWorker(paths, self._import_registry, self._preview_dir)
        self._import_workers.append(worker)
        self._track_worker(worker)
        worker.signals.progress.connect(self._on_import_progress)
        worker.signals.completed.connect(self._on_import_completed)
        worker.signals.error.connect(self._on_import_error)
        worker.signals.finished.connect(lambda result, item=worker: self._on_worker_finished(item, result))
        self.preview.set_progress(0, 0, "Validating import…")
        QThreadPool.globalInstance().start(worker)

    def _on_import_progress(self, done: int, total: int) -> None:
        self.preview.set_progress(done, total, "Importing…")

    def _on_import_completed(self, result: ImportResult) -> None:
        self.queue.add_files(result.entries)
        summary = result.summary or ImportSummary()
        self._schedule_visible_thumbnails()
        self.preview.set_status(summary.text(), "\n".join(result.messages))

    def _on_import_error(self, error: WorkerError) -> None:
        if self._export_worker is None:
            self.preview.set_status(str(error))

    def _on_clear_completed(self) -> None:
        before = len(self.queue.all_files)
        self.queue.clear_completed()
        removed = before - len(self.queue.all_files)
        if removed:
            self.preview.set_status(f"Cleared {removed} completed item(s)")
        else:
            self.preview.set_status("No completed items to clear")

    def _export_dialog_instance(self) -> ExportDialog:
        if self._export_dialog is None:
            dialog = ExportDialog(self)
            dialog.destination_requested.connect(self._on_export_destination)
            dialog.cancel_requested.connect(self._on_cancel_export)
            dialog.retry_requested.connect(self._on_export_retry)
            dialog.done_requested.connect(self._on_export_dialog_done)
            dialog.finished.connect(lambda _result: self.inspector.export_button.setFocus())
            self._export_dialog = dialog
        return self._export_dialog

    def _show_export_selecting(self) -> None:
        if self._export_dialog is None:
            return
        destination = self._export_output_dir or self._settings.output_directory
        self._export_dialog.apply_state(ExportFlowState(phase=ExportPhase.SELECTING, destination=destination))

    def _show_export_processing(self, message: str) -> None:
        if self._export_dialog is None:
            return
        self._export_dialog.apply_state(
            ExportFlowState(
                phase=ExportPhase.PROCESSING,
                destination=self._export_output_dir,
                done=self._export_progress_done,
                total=self._export_progress_total,
                message=message,
                cancelling=self._export_cancel_requested,
            )
        )

    def _show_export_failure(self, message: str, error: str = "") -> None:
        if self._export_dialog is None:
            return
        self._export_dialog.apply_state(
            ExportFlowState(
                phase=ExportPhase.FAILED,
                destination=self._export_output_dir,
                message=message,
                error=error,
                can_retry=False,
            )
        )

    def _show_export_completed(self, state: ExportFlowState) -> None:
        if self._export_dialog is not None:
            self._export_dialog.apply_state(state)

    def _show_export_cancelled(self, state: ExportFlowState) -> None:
        if self._export_dialog is not None:
            self._export_dialog.apply_state(state)

    def _show_export_failed_state(self, state: ExportFlowState) -> None:
        if self._export_dialog is not None:
            self._export_dialog.apply_state(state)

    def _on_export_dialog_done(self) -> None:
        if self._export_dialog is not None:
            self._export_dialog.close()

    def _on_export(self) -> None:
        self._begin_export(self.queue.all_files)

    def _on_export_selected(self) -> None:
        self._begin_export(self.queue.selected_files)

    def _begin_export(self, files: tuple[QueueFile, ...] | list[QueueFile]) -> None:
        if self._export_worker is not None:
            return
        entries = [
            (file, file.source)
            for file in files
            if not file.is_error and file.source is not None
        ]
        if not entries:
            self.preview.set_status("Import real images before exporting; sample rows are display-only")
            return
        self._export_entries = entries
        dialog = self._export_dialog_instance()
        dialog.apply_state(
            ExportFlowState(
                phase=ExportPhase.SELECTING,
                destination=self._settings.output_directory,
            )
        )
        dialog.show()
        dialog.raise_()

    def _on_export_destination(self, destination: str) -> None:
        if self._export_worker is not None:
            return
        self._start_export(self._export_entries, output_dir=destination)

    def _confirm_overwrite(self, entries: list[tuple[QueueFile, Path]], options: ProcessingOptions) -> bool:
        self._overwrite_export = False
        if not self._settings.confirm_overwrite:
            return True
        check_options = replace(options, overwrite=True)
        conflicts = [source for _, source in entries if check_options.output_path(source).exists()]
        if not conflicts:
            return True
        dialog = ConfirmDialog(
            "Confirm overwrite",
            f"{len(conflicts)} existing file(s) will be replaced. Continue?",
            "Overwrite",
            self,
        )
        self._overwrite_export = dialog.exec() == QDialog.DialogCode.Accepted
        return self._overwrite_export

    def _confirm_close(self) -> bool:
        dialog = ConfirmDialog(
            "Confirm close",
            "Are you sure you want to close Konverta?",
            "Close",
            self,
        )
        return dialog.exec() == QDialog.DialogCode.Accepted

    def _start_export(
        self,
        entries: list[tuple[QueueFile, Path | None]],
        *,
        options: ProcessingOptions | None = None,
        output_dir: str | None = None,
    ) -> None:
        self._refresh_footer_state()
        if self._export_worker is not None:
            return
        usable = [(file, source) for file, source in entries if source is not None]
        if not usable:
            self.preview.set_status("Import real images before exporting; sample rows are display-only")
            self._show_export_failure("No exportable files.", "Import real images before exporting.")
            return

        base_options = options or self.inspector.options()
        if output_dir is not None:
            base_options = replace(base_options, output_dir=output_dir)
        self._export_output_dir = base_options.output_dir
        if not self._confirm_overwrite(usable, base_options):
            self._show_export_selecting()
            return

        run_options = replace(base_options, overwrite=self._overwrite_export)
        try:
            service = CompressionService(run_options)
        except (ValueError, OSError) as error:
            self.preview.set_status(f"Export unavailable: {error}")
            self._show_export_failure("Export could not be started.", str(error))
            return

        self._export_options = base_options
        self._export_entries = usable
        self._export_cancel_requested = False
        self._export_progress_done = 0
        self._export_progress_total = len(usable)
        for file, _ in usable:
            file.status = "queued"
            file.note = ""
            file.output_path = None
            file.output_bytes = None
        self.queue.update_files(usable)

        worker_entries = [(source, file.rotation) for file, source in usable]
        worker = ProcessingWorker(service, worker_entries)
        self._export_worker = worker
        worker.signals.progress.connect(self._on_export_progress)
        worker.signals.file_progress.connect(self._on_export_file_progress)
        worker.signals.file_done.connect(self._on_export_file_done)
        worker.signals.finished.connect(lambda result, item=worker: self._on_worker_finished(item, result))
        self._refresh_footer_state()
        self.preview.set_progress(0, len(worker_entries), "Processing locally…")
        self._show_export_processing("Preparing files...")
        QThreadPool.globalInstance().start(worker)

    def _on_export_progress(self, done: int, total: int) -> None:
        self.preview.set_progress(done, total)
        self._export_progress_done = done
        self._export_progress_total = total
        done_count = sum(1 for file, _ in self._export_entries if file.status == "done")
        failed_count = sum(1 for file, _ in self._export_entries if file.status == "error")
        remaining = len(self._export_entries) - done_count - failed_count
        self.preview.set_status(
            f"Exporting {done}/{total} · done {done_count} · failed {failed_count} · remaining {remaining}"
        )
        if not self._export_cancel_requested:
            self._show_export_processing(f"Exporting {done} of {total} files...")

    def _on_export_file_progress(self, name: str, done: int, _total: int) -> None:
        if done != 0:
            return
        for file, _ in self._export_entries:
            if file.name == name:
                file.status = "processing"
                self.queue.update_files([file])
                if not self._export_cancel_requested:
                    self._show_export_processing(f"Compressing {name}...")
                break

    def _on_export_file_done(self, result: ProcessResult) -> None:
        for file in self.queue.all_files:
            if file.source != result.source:
                continue
            if result.ok:
                file.status = "done"
                file.note = result.message
                file.output_path = result.output
                file.output_bytes = result.output_bytes
                if result.output is not None:
                    self._last_output_dir = str(result.output.parent)
            else:
                file.status = "error"
                file.note = result.error
                file.output_path = None
                file.output_bytes = None
            break
        self.queue.update_files([file])

    def _on_export_finished(self, outcome: WorkerOutcome) -> None:
        results = outcome.result if isinstance(outcome.result, list) else []
        cancelled = outcome.cancelled
        self._export_worker = None
        processed = {result.source for result in results}
        touched: list[QueueFile] = []
        for file, source in self._export_entries:
            if source not in processed and file.status == "processing":
                file.status = "queued"
                file.note = "Cancelled" if cancelled else ""
                touched.append(file)

        done_count = sum(1 for file, _ in self._export_entries if file.status == "done")
        failed_count = sum(1 for file, _ in self._export_entries if file.status == "error")
        remaining = len(self._export_entries) - done_count - failed_count
        total_bytes = sum(result.output_bytes for result in results if result.ok)
        record_history = getattr(self, "_record_history", None)
        if record_history is not None:
            record_history(results, done_count, failed_count, cancelled)
        target = self._last_output_dir or self._settings.output_directory or "source folder"
        status = f"Exported {done_count} file(s) ({format_size(total_bytes / (1024 * 1024))}) to {target}"
        if failed_count:
            status += f" · {failed_count} failed"
        if outcome.error is not None:
            status += f" · {outcome.error}"
        if cancelled:
            status += f" · cancelled with {remaining} remaining"
        self.preview.set_status(status)
        if self._settings.completion_notification:
            QToolTip.showText(self.inspector.export_button.mapToGlobal(QPoint(0, 0)), status, self.inspector)
        self.preview.set_progress(done_count, len(self._export_entries))
        self._overwrite_export = False
        self.queue.update_files(touched)
        self._refresh_summary()
        self._refresh_footer_state()

        failed_files = [
            file
            for file, source in self._export_entries
            if file.is_error and source is not None and file.note
        ]
        if cancelled:
            message = f"Export cancelled with {remaining} file(s) remaining."
            self._show_export_cancelled(
                ExportFlowState(
                    phase=ExportPhase.CANCELLED,
                    destination=self._export_output_dir,
                    succeeded=done_count,
                    failed=failed_count,
                    message=message,
                )
            )
        elif outcome.error is not None or failed_count > 0:
            parts = []
            if outcome.error is not None:
                parts.append(str(outcome.error))
            details = [f"{file.name}: {file.note}" for file in failed_files]
            if details:
                parts.append(details[0])
                if len(details) > 1:
                    parts.append(f"and {len(details) - 1} more")
            self._show_export_failed_state(
                ExportFlowState(
                    phase=ExportPhase.FAILED,
                    destination=self._export_output_dir,
                    succeeded=done_count,
                    failed=failed_count,
                    message=f"Exported {done_count} file(s); {failed_count} failed.",
                    error="\n".join(parts),
                    can_retry=bool(failed_files),
                )
            )
        else:
            self._show_export_completed(
                ExportFlowState(
                    phase=ExportPhase.COMPLETED,
                    destination=self._export_output_dir,
                    succeeded=done_count,
                    failed=failed_count,
                    message=f"Exported {done_count} file(s).",
                )
            )
        self._export_cancel_requested = False

    def _record_history(
        self,
        results: list[ProcessResult],
        done_count: int,
        failed_count: int,
        cancelled: bool,
    ) -> None:
        """Append one processed session to the local history store."""
        history = getattr(self, "_history", None)
        entries = getattr(self, "_export_entries", None)
        if history is None or not entries:
            return
        original_bytes = sum(int(round(file.original_mb * 1024 * 1024)) for file, _ in entries)
        output_bytes = sum(result.output_bytes for result in results if result.ok)
        if cancelled:
            status = "cancelled"
        elif failed_count:
            status = "failed"
        else:
            status = "completed"
        with contextlib.suppress(OSError):
            history.append(
                HistoryRecord(
                    timestamp=now_timestamp(),
                    operation=self._history_operation(),
                    file_count=len(entries),
                    succeeded=done_count,
                    failed=failed_count,
                    original_bytes=original_bytes,
                    output_bytes=output_bytes,
                    status=status,
                    destination=getattr(self, "_export_output_dir", ""),
                )
            )

    def _history_operation(self) -> str:
        options = getattr(self, "_export_options", None)
        fmt = getattr(options, "fmt", "")
        entries = getattr(self, "_export_entries", [])
        if not fmt or not entries:
            return "Export"
        aliases = {"JPG": "JPEG", "TIF": "TIFF"}
        sources = {aliases.get(file.ext.upper(), file.ext.upper()) for file, _ in entries}
        mode = "Compress" if sources == {fmt.upper()} else "Convert"
        return f"{mode} · {fmt}"

    def _on_cancel_export(self) -> None:
        if self._export_worker is None:
            return
        self._export_worker.cancel()
        self._export_cancel_requested = True
        self._refresh_footer_state()
        self.preview.set_status("Cancelling after the current file…")
        self._show_export_processing("Cancelling after the current file...")

    def _on_export_retry(self) -> None:
        entries = [
            (file, file.source)
            for file, source in self._export_entries
            if file.is_error and source is not None and file.note
        ]
        if not entries:
            self._show_export_failure("No failed files remain.", "There is nothing to retry from this export.")
            return
        destination = Path(self._export_output_dir).expanduser() if self._export_output_dir else None
        if destination is None or not destination.is_dir():
            self._show_export_selecting()
            return
        self._start_export(
            entries,
            options=self._export_options,
            output_dir=self._export_output_dir,
        )

    def _on_retry_failed(self) -> None:
        entries = [
            (file, file.source)
            for file in self.queue.all_files
            if file.is_error and file.source is not None and file.note
        ]
        self._start_export(entries)

    def _on_open_output(self) -> None:
        raw = self._last_output_dir or self._settings.output_directory
        if not raw:
            self.preview.set_status("Export a file first to open its source folder")
            return
        target = Path(raw).expanduser()
        if not target.is_dir():
            self.preview.set_status("No output folder exists yet")
            return
        QDesktopServices.openUrl(QUrl.fromLocalFile(str(target)))

    def changeEvent(self, event) -> None:  # noqa: ANN001 - Qt override
        if event.type() == QEvent.Type.WindowStateChange and hasattr(self, "title_bar"):
            self.title_bar.sync_window_state()
            self._apply_window_chrome()
        super().changeEvent(event)

    def resizeEvent(self, event) -> None:  # noqa: ANN001 - Qt override
        super().resizeEvent(event)
        if hasattr(self, "_size_grip"):
            self._size_grip.move(self.width() - 18, self.height() - 18)

    def _disconnect_worker_signals(self, worker: QRunnable) -> None:
        signals = getattr(worker, "signals", None)
        if signals is None:
            return
        for name in ("progress", "completed", "error", "finished", "file_progress", "file_done"):
            signal = getattr(signals, name, None)
            if signal is None:
                continue
            with contextlib.suppress(RuntimeError, TypeError):
                signal.disconnect()

    def closeEvent(self, event) -> None:  # noqa: ANN001 - Qt override
        if not self._closing and not self._confirm_close():
            event.ignore()
            return
        self._closing = True
        if self._export_dialog is not None:
            self._export_dialog.close_now()
        self._preview_timer.stop()
        self._pane_persist_timer.stop()
        self._preview_scheduler.clear()
        for worker in list(self._active_workers):
            cancel = getattr(worker, "cancel", None)
            if callable(cancel):
                cancel()
            self._disconnect_worker_signals(worker)
        self._preview_pool.clear()
        self._thumbnail_pool.clear()
        QThreadPool.globalInstance().clear()
        event.accept()
        if self._settings.temp_cleanup == "on_exit":
            shutil.rmtree(self._preview_dir, ignore_errors=True)
        super().closeEvent(event)
