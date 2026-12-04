"""Modal dialog that lists locally stored processing-history sessions."""

from __future__ import annotations

from PySide6.QtCore import Qt
from PySide6.QtWidgets import (
    QDialog,
    QFrame,
    QHBoxLayout,
    QLabel,
    QScrollArea,
    QVBoxLayout,
    QWidget,
)

from app.core.estimation import format_size
from app.core.history import HistoryRecord
from app.services.history_service import HistoryService
from app.ui.dialogs.confirm_dialog import ConfirmDialog
from app.ui.icons import app_icon, apply_pointer_cursors
from app.ui.widgets.buttons import AppButton, AppIconButton, ButtonSize, ButtonVariant
from app.ui.widgets.controls import Divider, set_property

_STATUS_LABELS = {
    "completed": "Completed",
    "failed": "Failed",
    "cancelled": "Cancelled",
}


class HistoryDialog(QDialog):
    """Browse and clear previous export sessions stored on this device."""

    def __init__(self, history: HistoryService, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self._history = history
        self.setObjectName("HistoryDialog")
        self.setWindowTitle("Processing History")
        self.setWindowIcon(app_icon())
        self.setModal(True)
        self.setAttribute(Qt.WidgetAttribute.WA_TranslucentBackground, True)
        self.setWindowFlag(Qt.WindowType.FramelessWindowHint, True)
        self.resize(680, 560)
        self.setMinimumSize(520, 420)

        root = QVBoxLayout(self)
        root.setContentsMargins(12, 12, 12, 12)
        root.setSpacing(0)

        frame = QFrame()
        frame.setObjectName("HistoryFrame")
        root.addWidget(frame)

        shell = QVBoxLayout(frame)
        shell.setContentsMargins(0, 0, 0, 0)
        shell.setSpacing(0)
        shell.addWidget(self._build_header())
        shell.addWidget(Divider())
        shell.addWidget(self._build_body(), 1)
        shell.addWidget(Divider())
        shell.addWidget(self._build_footer())

        apply_pointer_cursors(self)
        self.refresh()

    def _build_header(self) -> QWidget:
        header = QWidget()
        header.setObjectName("HistoryHeader")
        header.setFixedHeight(56)
        layout = QHBoxLayout(header)
        layout.setContentsMargins(24, 8, 16, 8)
        layout.setSpacing(8)

        icon = QLabel()
        icon.setObjectName("HistoryHeaderIcon")
        icon.setFixedSize(28, 28)
        icon.setPixmap(app_icon().pixmap(24, 24))
        layout.addWidget(icon)

        title = QLabel("Processing History")
        title.setObjectName("HistoryHeaderTitle")
        layout.addWidget(title)
        layout.addStretch(1)

        close_button = AppIconButton(
            "close",
            variant=ButtonVariant.GHOST,
            size=ButtonSize.ICON_SM,
            tooltip="Close history",
        )
        close_button.setObjectName("HistoryCloseButton")
        close_button.clicked.connect(self.reject)
        layout.addWidget(close_button)
        return header

    def _build_body(self) -> QScrollArea:
        self._scroll = QScrollArea()
        self._scroll.setObjectName("HistoryScrollArea")
        self._scroll.setWidgetResizable(True)
        self._scroll.setFrameShape(QFrame.Shape.NoFrame)
        self._scroll.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)

        content = QWidget()
        content.setObjectName("HistoryContent")
        self._content_layout = QVBoxLayout(content)
        self._content_layout.setContentsMargins(24, 20, 24, 20)
        self._content_layout.setSpacing(12)

        heading = QHBoxLayout()
        heading.setSpacing(8)
        label = QLabel("Previous sessions")
        label.setObjectName("HistoryHeading")
        self._count = QLabel()
        self._count.setObjectName("HistoryCount")
        self._count.setProperty("role", "mono-muted")
        heading.addWidget(label)
        heading.addStretch(1)
        heading.addWidget(self._count)
        self._content_layout.addLayout(heading)

        self._list = QVBoxLayout()
        self._list.setContentsMargins(0, 0, 0, 0)
        self._list.setSpacing(10)
        self._content_layout.addLayout(self._list)
        self._content_layout.addStretch(1)

        self._scroll.setWidget(content)
        return self._scroll

    def _build_footer(self) -> QWidget:
        footer = QWidget()
        footer.setObjectName("HistoryFooter")
        footer.setFixedHeight(56)
        layout = QHBoxLayout(footer)
        layout.setContentsMargins(24, 8, 24, 8)
        layout.setSpacing(8)

        self._clear_button = AppButton(
            "Clear history",
            variant=ButtonVariant.DANGER,
            size=ButtonSize.FIELD,
        )
        self._clear_button.setObjectName("HistoryClearButton")
        self._clear_button.clicked.connect(self._on_clear_requested)
        layout.addWidget(self._clear_button)
        layout.addStretch(1)

        close_button = AppButton("Close", variant=ButtonVariant.PRIMARY, size=ButtonSize.FIELD)
        close_button.setObjectName("HistoryFooterCloseButton")
        close_button.clicked.connect(self.accept)
        layout.addWidget(close_button)
        return footer

    def refresh(self) -> None:
        """Rebuild the session list from the local history store."""
        self._clear_list()
        records = self._history.load()
        self._count.setText(f"{len(records)} session(s)" if records else "")
        if records:
            for record in records:
                self._list.addWidget(self._record_card(record))
        else:
            empty = QLabel("No processing history yet.\nCompleted exports will appear here.")
            empty.setObjectName("HistoryEmpty")
            empty.setAlignment(Qt.AlignmentFlag.AlignCenter)
            self._list.addWidget(empty)
        self._clear_button.setEnabled(bool(records))

    def clear_history(self) -> None:
        """Delete every stored session without touching exported image files."""
        self._history.clear()
        self.refresh()

    def _record_card(self, record: HistoryRecord) -> QWidget:
        card = QFrame()
        card.setObjectName("HistoryCard")
        layout = QVBoxLayout(card)
        layout.setContentsMargins(16, 12, 16, 12)
        layout.setSpacing(6)

        top = QHBoxLayout()
        top.setSpacing(8)
        operation = QLabel(record.operation)
        operation.setObjectName("HistoryCardTitle")
        status = QLabel(_STATUS_LABELS.get(record.status, record.status.title()))
        status.setObjectName("HistoryStatus")
        set_property(status, "state", record.status)
        top.addWidget(operation)
        top.addStretch(1)
        top.addWidget(status)
        layout.addLayout(top)

        date = QLabel(record.display_date)
        date.setObjectName("HistoryCardDate")
        date.setProperty("role", "mono-muted")
        layout.addWidget(date)

        stats = QLabel(self._stats_text(record))
        stats.setObjectName("HistoryCardStats")
        stats.setWordWrap(True)
        layout.addWidget(stats)

        if record.destination:
            destination = QLabel(record.destination)
            destination.setObjectName("HistoryCardDestination")
            destination.setProperty("role", "mono-muted")
            destination.setWordWrap(True)
            destination.setToolTip(record.destination)
            layout.addWidget(destination)

        return card

    @staticmethod
    def _stats_text(record: HistoryRecord) -> str:
        original = format_size(record.original_bytes / (1024 * 1024))
        output = format_size(record.output_bytes / (1024 * 1024))
        percent = abs(record.saved_percent)
        saved = f"{percent:.0f}% saved" if record.saved_bytes >= 0 else f"{percent:.0f}% larger"
        return f"{record.file_count} files · {original} → {output} · {saved}"

    def _clear_list(self) -> None:
        while self._list.count():
            item = self._list.takeAt(0)
            widget = item.widget()
            if widget is not None:
                widget.deleteLater()

    def _on_clear_requested(self) -> None:
        confirm = ConfirmDialog(
            "Clear history",
            "Remove all saved sessions? Exported image files are not affected.",
            "Clear history",
            self,
        )
        if confirm.exec() == QDialog.DialogCode.Accepted:
            self.clear_history()
