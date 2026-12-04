"""Modal export workflow with explicit, lifecycle-driven states."""

from __future__ import annotations

from dataclasses import dataclass
from enum import StrEnum
from pathlib import Path

from PySide6.QtCore import QEvent, Qt, Signal
from PySide6.QtGui import QCloseEvent, QKeyEvent
from PySide6.QtWidgets import (
    QDialog,
    QFileDialog,
    QFrame,
    QGraphicsBlurEffect,
    QHBoxLayout,
    QLabel,
    QLineEdit,
    QProgressBar,
    QPushButton,
    QSizePolicy,
    QStackedWidget,
    QVBoxLayout,
    QWidget,
)

from app.ui.icons import IconSize
from app.ui.widgets.controls import IconTextButton, set_property


class ExportPhase(StrEnum):
    """Visible phases of the export workflow."""

    SELECTING = "selecting"
    PROCESSING = "processing"
    COMPLETED = "completed"
    FAILED = "failed"
    CANCELLED = "cancelled"


@dataclass(slots=True)
class ExportFlowState:
    """Snapshot of everything the export modal needs to render."""

    phase: ExportPhase
    destination: str = ""
    done: int = 0
    total: int = 0
    succeeded: int = 0
    failed: int = 0
    message: str = ""
    error: str = ""
    cancelling: bool = False
    can_retry: bool = False


class ExportDialog(QDialog):
    """Centered overlay that mirrors the real export lifecycle."""

    destination_requested = Signal(str)
    cancel_requested = Signal()
    retry_requested = Signal()
    done_requested = Signal()

    _PAGE_INDEX = {
        ExportPhase.SELECTING: 0,
        ExportPhase.PROCESSING: 1,
        ExportPhase.COMPLETED: 2,
        ExportPhase.FAILED: 3,
        ExportPhase.CANCELLED: 4,
    }
    _TITLES = {
        ExportPhase.SELECTING: "Select Export Location",
        ExportPhase.PROCESSING: "Exporting...",
        ExportPhase.COMPLETED: "Export Completed",
        ExportPhase.FAILED: "Export Failed",
        ExportPhase.CANCELLED: "Export Cancelled",
    }
    _DESCRIPTIONS = {
        ExportPhase.SELECTING: "Choose where Konverta should save the exported files.",
        ExportPhase.PROCESSING: "Your files are being exported. Please wait.",
        ExportPhase.COMPLETED: "Your files have been successfully exported.",
        ExportPhase.FAILED: "Something went wrong while exporting your files.",
        ExportPhase.CANCELLED: "The export was stopped before all files were saved.",
    }
    def __init__(self, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self.setObjectName("ExportDialogOverlay")
        self.setWindowTitle("Export")
        self.setWindowFlags(Qt.WindowType.Dialog | Qt.WindowType.FramelessWindowHint)
        self.setWindowModality(Qt.WindowModality.ApplicationModal)
        self.setModal(True)
        self.setAttribute(Qt.WidgetAttribute.WA_TranslucentBackground, True)
        self._state = ExportFlowState(ExportPhase.SELECTING)
        self._force_close = False
        self._backdrop_blur: QGraphicsBlurEffect | None = None

        root = QVBoxLayout(self)
        root.setContentsMargins(16, 16, 16, 16)
        root.setSpacing(0)
        root.addStretch(1)

        self._card = QWidget()
        self._card.setObjectName("ExportDialog")
        self._card.setMinimumWidth(0)
        self._card.setMaximumWidth(520)
        self._card.setSizePolicy(QSizePolicy.Policy.Preferred, QSizePolicy.Policy.Fixed)
        card_layout = QVBoxLayout(self._card)
        card_layout.setContentsMargins(24, 24, 24, 16)
        card_layout.setSpacing(8)

        header = QVBoxLayout()
        header.setSpacing(4)
        self._title = QLabel(self._TITLES[ExportPhase.SELECTING])
        self._title.setObjectName("ExportDialogTitle")
        self._title.setProperty("role", "title")
        self._description = QLabel(self._DESCRIPTIONS[ExportPhase.SELECTING])
        self._description.setObjectName("ExportDialogDescription")
        self._description.setProperty("role", "body-sm")
        self._description.setWordWrap(True)
        header.addWidget(self._title)
        header.addWidget(self._description)
        card_layout.addLayout(header)

        self._pages = QStackedWidget()
        self._pages.setObjectName("ExportDialogPages")
        self._pages.setSizePolicy(QSizePolicy.Policy.Preferred, QSizePolicy.Policy.Fixed)
        for page in (
            self._build_selecting(),
            self._build_processing(),
            self._build_completed(),
            self._build_failed(),
            self._build_cancelled(),
        ):
            self._pages.addWidget(page)
        card_layout.addWidget(self._pages)

        self.select_cancel_button = self._footer_button("Cancel", "ExportSelectCancelButton", "ghost")
        self.select_export_button = self._footer_button("Export", "ExportSelectButton", "primary")
        self.cancel_export_button = self._footer_button("Cancel Export", "CancelExportButton", "ghost")
        self.done_button = self._footer_button("Done", "ExportDoneButton", "primary")
        self.failed_cancel_button = self._footer_button("Cancel", "ExportFailedCancelButton", "ghost")
        self.retry_button = self._footer_button("Retry", "ExportRetryButton", "primary")
        self.cancelled_done_button = self._footer_button("Done", "ExportCancelledDoneButton", "primary")
        self._footer_buttons = (
            self.select_cancel_button,
            self.select_export_button,
            self.cancel_export_button,
            self.done_button,
            self.failed_cancel_button,
            self.retry_button,
            self.cancelled_done_button,
        )

        self._footer_bar = QFrame()
        self._footer_bar.setObjectName("ExportDialogFooter")
        footer_layout = QHBoxLayout(self._footer_bar)
        footer_layout.setContentsMargins(0, 8, 0, 0)
        footer_layout.setSpacing(8)
        footer_layout.addStretch(1)
        for button in self._footer_buttons:
            footer_layout.addWidget(button)
        card_layout.addWidget(self._footer_bar)

        root.addWidget(self._card, 0, Qt.AlignmentFlag.AlignHCenter)
        root.addStretch(1)

        self.path_edit.textChanged.connect(self._validate_destination)
        self.browse_button.clicked.connect(self._browse)
        self.select_cancel_button.clicked.connect(self.done_requested)
        self.select_export_button.clicked.connect(self._emit_destination)
        self.cancel_export_button.clicked.connect(self.cancel_requested)
        self.done_button.clicked.connect(self.done_requested)
        self.failed_cancel_button.clicked.connect(self.done_requested)
        self.retry_button.clicked.connect(self.retry_requested)
        self.cancelled_done_button.clicked.connect(self.done_requested)

        if parent is not None:
            parent.installEventFilter(self)
        self._sync_footer_buttons(self._state.phase)
        self._validate_destination()

    @property
    def phase(self) -> ExportPhase:
        """Return the currently rendered export phase."""
        return self._state.phase

    @property
    def state(self) -> ExportFlowState:
        """Return the last applied export state snapshot."""
        return self._state

    def apply_state(self, state: ExportFlowState) -> None:
        """Render one export state through a single, consistent mutator."""
        phase_changed = state.phase is not self._state.phase
        self._state = state
        set_property(self._pages, "phase", state.phase.value)
        self._title.setText(self._TITLES[state.phase])
        set_property(self._title, "state", state.phase.value)
        self._description.setText(self._DESCRIPTIONS[state.phase])
        self._pages.setCurrentIndex(self._PAGE_INDEX[state.phase])

        if state.phase is ExportPhase.SELECTING:
            if phase_changed or self.path_edit.text() != state.destination:
                self.path_edit.setText(state.destination)
            self._validate_destination()
        elif state.phase is ExportPhase.PROCESSING:
            self._render_processing(state)
        elif state.phase is ExportPhase.COMPLETED:
            self._render_completed(state)
        elif state.phase is ExportPhase.FAILED:
            self._render_failed(state)
        else:
            self._render_cancelled(state)

        self._sync_footer_buttons(state.phase)
        if phase_changed:
            self._focus_default()

    def close_now(self) -> None:
        """Close the overlay even when an export is still processing."""
        self._force_close = True
        self.close()

    def showEvent(self, event) -> None:  # noqa: ANN001 - Qt override
        super().showEvent(event)
        self._set_backdrop_blur(True)
        self._sync_geometry()
        self._focus_default()

    def eventFilter(self, watched: QWidget | None, event: QEvent) -> bool:
        """Keep the overlay aligned with a moved or resized main window."""
        if watched is self.parentWidget() and event.type() in {
            QEvent.Type.Move,
            QEvent.Type.Resize,
            QEvent.Type.Show,
        }:
            self._sync_geometry()
        return super().eventFilter(watched, event)

    def keyPressEvent(self, event: QKeyEvent) -> None:  # noqa: N802 - Qt override
        if event.key() == Qt.Key.Key_Escape and self._state.phase is ExportPhase.PROCESSING:
            return
        super().keyPressEvent(event)

    def closeEvent(self, event: QCloseEvent) -> None:  # noqa: N802 - Qt override
        if self._state.phase is ExportPhase.PROCESSING and not self._force_close:
            event.ignore()
            return
        self._set_backdrop_blur(False)
        event.accept()

    def _build_selecting(self) -> QWidget:
        page = QWidget()
        layout = QVBoxLayout(page)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(4)

        self.path_label = QLabel("Folder path")
        self.path_label.setObjectName("ExportPathLabel")
        self.path_label.setProperty("role", "label-sm")

        self.path_edit = QLineEdit()
        self.path_edit.setObjectName("ExportPathField")
        self.path_edit.setPlaceholderText("Choose an existing folder")
        self.path_edit.setMinimumHeight(32)
        self.path_edit.setMinimumWidth(0)
        self.path_edit.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Fixed)
        self.path_label.setBuddy(self.path_edit)

        self.browse_button = IconTextButton("folder", "Browse", IconSize.SM)
        self.browse_button.setObjectName("ExportBrowseButton")
        self.browse_button.setProperty("variant", "ghost")
        self.browse_button.setMinimumHeight(32)
        self.browse_button.setSizePolicy(QSizePolicy.Policy.Fixed, QSizePolicy.Policy.Fixed)

        row = QHBoxLayout()
        row.setSpacing(8)
        row.addWidget(self.path_edit, 1)
        row.addWidget(self.browse_button)

        self.path_error = QLabel()
        self.path_error.setObjectName("ExportPathError")
        self.path_error.setProperty("role", "error")
        self.path_error.setWordWrap(True)
        self.path_error.setVisible(False)

        layout.addWidget(self.path_label)
        layout.addLayout(row)
        layout.addWidget(self.path_error)
        return page

    def _build_processing(self) -> QWidget:
        page = QWidget()
        layout = QVBoxLayout(page)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(8)

        self.progress = QProgressBar()
        self.progress.setObjectName("ExportProgressBar")
        self.progress.setRange(0, 0)
        self.progress.setTextVisible(False)
        self.progress_status = QLabel("Preparing files...")
        self.progress_status.setObjectName("ExportProgressStatus")
        self.progress_status.setProperty("role", "body-sm")
        self.progress_status.setWordWrap(True)
        layout.addWidget(self.progress)
        layout.addWidget(self.progress_status)
        return page

    def _build_completed(self) -> QWidget:
        page = QWidget()
        layout = QVBoxLayout(page)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(8)

        self.completed_summary = QLabel()
        self.completed_summary.setObjectName("ExportSummary")
        self.completed_summary.setProperty("role", "body-sm")
        self.completed_destination = QLabel()
        self.completed_destination.setObjectName("ExportDestination")
        self.completed_destination.setProperty("role", "mono-muted")
        self.completed_destination.setWordWrap(True)
        layout.addWidget(self.completed_summary)
        layout.addWidget(self.completed_destination)
        return page

    def _build_failed(self) -> QWidget:
        page = QWidget()
        layout = QVBoxLayout(page)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(8)

        self.failed_summary = QLabel()
        self.failed_summary.setObjectName("ExportSummary")
        self.failed_summary.setProperty("role", "body-sm")
        self.failed_error = QLabel()
        self.failed_error.setObjectName("ExportError")
        self.failed_error.setProperty("role", "error")
        self.failed_error.setWordWrap(True)
        layout.addWidget(self.failed_summary)
        layout.addWidget(self.failed_error)
        return page

    def _build_cancelled(self) -> QWidget:
        page = QWidget()
        layout = QVBoxLayout(page)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(8)

        self.cancelled_summary = QLabel()
        self.cancelled_summary.setObjectName("ExportSummary")
        self.cancelled_summary.setProperty("role", "body-sm")
        layout.addWidget(self.cancelled_summary)
        return page

    @staticmethod
    def _footer_button(text: str, object_name: str, variant: str) -> QPushButton:
        button = QPushButton(text)
        button.setObjectName(object_name)
        button.setProperty("variant", variant)
        button.setMinimumHeight(32)
        button.setSizePolicy(QSizePolicy.Policy.Fixed, QSizePolicy.Policy.Fixed)
        return button

    def _sync_footer_buttons(self, phase: ExportPhase) -> None:
        visible = {
            ExportPhase.SELECTING: {self.select_cancel_button, self.select_export_button},
            ExportPhase.PROCESSING: {self.cancel_export_button},
            ExportPhase.COMPLETED: {self.done_button},
            ExportPhase.FAILED: {self.failed_cancel_button, self.retry_button},
            ExportPhase.CANCELLED: {self.cancelled_done_button},
        }[phase]
        for button in self._footer_buttons:
            button.setVisible(button in visible)

    def _render_processing(self, state: ExportFlowState) -> None:
        if state.total > 0:
            self.progress.setRange(0, state.total)
            self.progress.setValue(min(state.done, state.total))
        else:
            self.progress.setRange(0, 0)
        self.progress_status.setText(state.message or "Exporting files...")
        self.cancel_export_button.setEnabled(not state.cancelling)
        self.cancel_export_button.setText("Cancelling..." if state.cancelling else "Cancel Export")

    def _render_completed(self, state: ExportFlowState) -> None:
        self.completed_summary.setText(state.message or "All files were exported.")
        self.completed_destination.setText(f"Destination: {state.destination or 'Same folder as source'}")

    def _render_failed(self, state: ExportFlowState) -> None:
        self.failed_summary.setText(state.message or "No files were exported.")
        self.failed_error.setText(state.error or "Check the source files and export settings, then try again.")
        self.retry_button.setEnabled(state.can_retry)
        self.retry_button.setToolTip("Retry the failed files" if state.can_retry else "No failed files to retry")

    def _render_cancelled(self, state: ExportFlowState) -> None:
        self.cancelled_summary.setText(
            state.message or "Completed files were saved. Remaining files were left unchanged."
        )

    def _validate_destination(self) -> None:
        value = self.path_edit.text().strip()
        path = Path(value).expanduser() if value else None
        valid = path is not None and path.is_dir()
        self.select_export_button.setEnabled(valid)
        self.path_error.setText("Choose an existing folder." if not valid else "")
        self.path_error.setVisible(not valid)
        self.path_edit.setToolTip(value if valid else "Choose an existing folder.")

    def _browse(self) -> None:
        start = self.path_edit.text().strip() or str(Path.home())
        directory = QFileDialog.getExistingDirectory(self, "Choose export folder", start)
        if directory:
            self.path_edit.setText(directory)

    def _emit_destination(self) -> None:
        self._validate_destination()
        if self.select_export_button.isEnabled():
            self.destination_requested.emit(self.path_edit.text().strip())

    def _focus_default(self) -> None:
        if self._state.phase is ExportPhase.SELECTING:
            self.path_edit.setFocus()
        elif self._state.phase is ExportPhase.PROCESSING:
            self.cancel_export_button.setFocus()
        elif self._state.phase is ExportPhase.FAILED:
            (self.retry_button if self.retry_button.isEnabled() else self.failed_cancel_button).setFocus()
        elif self._state.phase is ExportPhase.COMPLETED:
            self.done_button.setFocus()
        else:
            self.cancelled_done_button.setFocus()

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
        self._card.setFixedWidth(max(240, min(520, geometry.width() - margin * 2)))
        self.raise_()
