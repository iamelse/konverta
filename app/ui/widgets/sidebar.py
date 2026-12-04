"""The left-hand batch queue pane: import controls, filters, and file cards."""

from __future__ import annotations

from pathlib import Path

from PySide6.QtCore import Qt, Signal
from PySide6.QtWidgets import (
    QApplication,
    QComboBox,
    QFrame,
    QHBoxLayout,
    QLabel,
    QLineEdit,
    QScrollArea,
    QStackedWidget,
    QVBoxLayout,
    QWidget,
)

from app.core.processing import ProcessingOptions
from app.services.estimation_service import EstimationService
from app.ui.icons import IconSize
from app.ui.widgets.controls import Divider, GlyphLabel, IconToolButton
from app.ui.widgets.file_table import QueueFile, QueueItemCard


class BatchQueuePanel(QWidget):
    """Displays imported files with search, format filtering, and selection."""

    selected_changed = Signal(object)
    selection_scope_changed = Signal(object)
    visible_files_changed = Signal()
    add_requested = Signal()
    files_dropped = Signal(list)
    queue_changed = Signal()

    def __init__(
        self,
        files: tuple[QueueFile, ...] = (),
        parent: QWidget | None = None,
    ) -> None:
        super().__init__(parent)
        self.setObjectName("LeftPane")
        self.setMinimumWidth(240)
        self.setMaximumWidth(400)
        self.setAcceptDrops(True)

        self._files = list(files)
        self._cards: dict[QueueFile, QueueItemCard] = {}
        self._visible: list[QueueFile] = []
        self._selected: set[QueueFile] = set()
        self._current: QueueFile | None = None
        self._estimator = EstimationService()
        self._options = ProcessingOptions()

        root = QVBoxLayout(self)
        root.setContentsMargins(0, 0, 0, 0)
        root.setSpacing(0)
        root.addWidget(self._build_header())

        self._views = QStackedWidget()
        self._empty_view = self._build_empty_view()
        self._list_view = self._build_list_view()
        self._views.addWidget(self._empty_view)
        self._views.addWidget(self._list_view)
        root.addWidget(self._views, 1)

        self._append_cards(self._files)
        self._sync_list()
        if self._visible:
            self.select(0)

    @property
    def current_file(self) -> QueueFile | None:
        """Return the currently previewed queue file."""
        return self._current

    @property
    def all_files(self) -> tuple[QueueFile, ...]:
        """Return every queued file."""
        return tuple(self._files)

    @property
    def visible_files(self) -> tuple[QueueFile, ...]:
        """Return the queue entries whose cards currently intersect the viewport."""
        viewport = self._scroll.viewport()
        viewport_rect = viewport.rect()
        visible: list[QueueFile] = []
        for file, card in self._cards.items():
            if not card.isVisible():
                continue
            rect = card.rect()
            rect.moveTopLeft(card.mapTo(viewport, rect.topLeft()))
            if rect.intersects(viewport_rect):
                visible.append(file)
        return tuple(visible)

    def set_thumbnail(self, file: QueueFile, path: Path) -> None:
        """Replace one card's placeholder with its generated thumbnail."""
        card = self._cards.get(file)
        if card is not None:
            card.set_thumbnail(path)

    @property
    def selected_files(self) -> tuple[QueueFile, ...]:
        """Return every currently selected file in queue order."""
        return tuple(self._ordered_selected())

    def set_estimation_service(self, estimator: EstimationService) -> None:
        """Set the shared estimator used by all cards and toolbar summaries."""
        self._estimator = estimator
        self.update_estimates()

    def add_files(self, files: list[QueueFile]) -> None:
        """Append probed entries and refresh the queue immediately."""
        if not files:
            return
        self._files.extend(files)
        self._append_cards(files)
        self._refresh_filter_options()
        self._sync_list()
        if self._current is None and self._visible:
            self._apply_selection({self._visible[0]}, preferred=self._visible[0], emit=True)
        self.queue_changed.emit()

    def select_all(self) -> None:
        """Select every visible file."""
        self._apply_selection(set(self._visible), preferred=self._current, emit=True)

    def deselect_all(self) -> None:
        """Clear the selection and notify preview and export-scope listeners."""
        self._apply_selection(set(), emit=True)

    def remove_selected(self) -> None:
        """Remove selected entries without touching the original files."""
        if not self._selected:
            return
        self._drop_files(set(self._selected))
        self._sync_list()
        self._apply_selection(
            self._selected,
            preferred=self._visible[0] if self._visible else None,
            emit=True,
        )
        self.queue_changed.emit()

    def clear(self) -> None:
        """Remove every entry without touching the original files."""
        if not self._files:
            return
        self._drop_files(set(self._files))
        self._sync_list()
        self._apply_selection(set(), emit=True)
        self.queue_changed.emit()

    def refresh(self) -> None:
        """Refresh all estimates and queue summaries without rebuilding card widgets."""
        self.update_estimates()
        self.queue_changed.emit()

    def clear_completed(self) -> None:
        """Remove entries already marked as done."""
        completed = {file for file in self._files if file.status == "done"}
        if not completed:
            return
        self._drop_files(completed)
        self._sync_list()
        self._apply_selection(
            self._selected,
            preferred=self._visible[0] if self._visible else None,
            emit=True,
        )
        self.queue_changed.emit()

    def select(self, index: int) -> None:
        """Select the visible card at ``index`` and notify listeners."""
        if not 0 <= index < len(self._visible):
            return
        file = self._visible[index]
        self._apply_selection({file}, preferred=file, emit=True)

    def update_estimates(self, options: ProcessingOptions | None = None) -> None:
        """Recompute the size estimate for every card."""
        if options is not None:
            self._options = options
        for card in self._cards.values():
            card.update_estimate(self._options, self._estimator)
        self._update_count()

    def update_files(self, files: object, options: ProcessingOptions | None = None) -> None:
        """Refresh only the cards for ``files`` after an incremental status change."""
        if options is not None:
            self._options = options
        for file in files:
            card = self._cards.get(file)
            if card is not None:
                card.update_estimate(self._options, self._estimator)
        self._update_count()

    def _build_header(self) -> QWidget:
        header = QWidget()
        header.setObjectName("PaneHeader")
        header.setFixedHeight(44)
        layout = QHBoxLayout(header)
        layout.setContentsMargins(12, 8, 12, 8)
        layout.setSpacing(4)
        layout.addWidget(GlyphLabel("layers", IconSize.MD, "muted"))
        title = QLabel("Batch Queue")
        title.setProperty("role", "title")
        layout.addWidget(title)
        layout.addStretch(1)
        self._count_label = QLabel()
        self._count_label.setObjectName("FormatBadge")
        layout.addWidget(self._count_label)
        return header

    def _build_tools(self) -> QWidget:
        tools = QWidget()
        tools.setObjectName("QueueTools")
        layout = QVBoxLayout(tools)
        layout.setContentsMargins(8, 4, 8, 4)
        layout.setSpacing(4)

        filters = QHBoxLayout()
        filters.setSpacing(4)
        self._search = QLineEdit()
        self._search.setPlaceholderText("Search filenames…")
        self._search.textChanged.connect(self._on_filter_changed)
        filters.addWidget(self._search, 1)
        self._format_filter = QComboBox()
        self._format_filter.addItem("All formats")
        self._format_filter.currentTextChanged.connect(self._on_filter_changed)
        filters.addWidget(self._format_filter)
        layout.addLayout(filters)

        actions = QHBoxLayout()
        actions.setSpacing(4)
        select_all = IconToolButton("select_all", IconSize.SM, "Select all files", 28)
        select_all.clicked.connect(self.select_all)
        remove = IconToolButton("delete", IconSize.SM, "Remove selected files", 28)
        remove.clicked.connect(self.remove_selected)
        clear = IconToolButton("delete_sweep", IconSize.SM, "Clear queue", 28)
        clear.clicked.connect(self.clear)
        for button in (select_all, remove, clear):
            actions.addWidget(button)
        actions.addStretch(1)
        layout.addLayout(actions)
        return tools

    def _build_empty_view(self) -> QWidget:
        wrap = QWidget()
        layout = QVBoxLayout(wrap)
        layout.setContentsMargins(16, 16, 16, 16)
        layout.setSpacing(4)
        layout.setAlignment(Qt.AlignmentFlag.AlignCenter)
        caption = QLabel("Drop images or folders here")
        caption.setProperty("role", "label")
        layout.addWidget(caption, 0, Qt.AlignmentFlag.AlignCenter)
        hint = QLabel("JPG, PNG, WebP, AVIF, TIFF, HEIC, ARW")
        hint.setProperty("role", "label-sm")
        layout.addWidget(hint, 0, Qt.AlignmentFlag.AlignCenter)
        return wrap

    def _build_list_view(self) -> QWidget:
        wrap = QWidget()
        layout = QVBoxLayout(wrap)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(0)
        layout.addWidget(self._build_tools())
        layout.addWidget(Divider())
        layout.addWidget(self._build_list(), 1)
        return wrap

    def _build_list(self) -> QScrollArea:
        self._scroll = QScrollArea()
        self._scroll.setWidgetResizable(True)
        self._scroll.setFrameShape(QFrame.Shape.NoFrame)
        self._scroll.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)

        self._list_container = QWidget()
        self._list_layout = QVBoxLayout(self._list_container)
        self._list_layout.setContentsMargins(8, 8, 8, 8)
        self._list_layout.setSpacing(4)
        self._empty_label = QLabel()
        self._empty_label.setObjectName("EmptyQueue")
        self._empty_label.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self._empty_label.setWordWrap(True)
        self._list_layout.addWidget(self._empty_label, 1)
        self._list_layout.addStretch(1)
        self._scroll.setWidget(self._list_container)
        self._scroll.verticalScrollBar().valueChanged.connect(self.visible_files_changed)
        return self._scroll

    def _refresh_filter_options(self) -> None:
        previous = self._format_filter.currentText()
        formats = sorted({file.ext for file in self._files})
        self._format_filter.blockSignals(True)
        self._format_filter.clear()
        self._format_filter.addItem("All formats")
        self._format_filter.addItems(formats)
        self._format_filter.setCurrentText(previous if previous in ("All formats", *formats) else "All formats")
        self._format_filter.blockSignals(False)

    def _visible_files(self) -> list[QueueFile]:
        query = self._search.text().strip().casefold()
        selected_format = self._format_filter.currentText()
        return [
            file
            for file in self._files
            if (not query or query in file.name.casefold())
            and (selected_format == "All formats" or file.ext.casefold() == selected_format.casefold())
        ]

    def _append_cards(self, files: object) -> None:
        for file in files:
            if file in self._cards:
                continue
            card = QueueItemCard(file, highlight=file is self._current)
            card.clicked.connect(self._on_card_clicked)
            card.update_estimate(self._options, self._estimator)
            self._cards[file] = card
            self._list_layout.insertWidget(max(0, self._list_layout.count() - 1), card)

    def _remove_cards(self, files: object) -> None:
        for file in files:
            card = self._cards.pop(file, None)
            if card is None:
                continue
            self._list_layout.removeWidget(card)
            card.setParent(None)
            card.deleteLater()

    def _drop_files(self, files: object) -> None:
        removed = set(files)
        self._files = [file for file in self._files if file not in removed]
        self._remove_cards(removed)
        self._refresh_filter_options()

    def _sync_list(self) -> None:
        self._visible = self._visible_files()
        visible = set(self._visible)
        for file, card in self._cards.items():
            card.setVisible(file in visible)
        self._empty_label.setText("No images yet" if not self._files else "No files match the current filters")
        self._empty_label.setVisible(not self._visible)
        self._update_count()
        self._update_view_state()
        self.visible_files_changed.emit()

    def _rebuild_list(self) -> None:
        self._remove_cards(list(self._cards))
        self._append_cards(self._files)
        self._sync_list()
        self._apply_selection(self._selected, preferred=self._current, emit=False)

    def _on_filter_changed(self) -> None:
        self._sync_list()
        self._apply_selection(self._selected, emit=True)

    def _update_view_state(self) -> None:
        """Show the drop zone when empty, otherwise show the file list."""
        self._views.setCurrentWidget(self._list_view if self._files else self._empty_view)

    def _refresh_card_states(self) -> None:
        for card in self._cards.values():
            card.set_selected(card.file in self._selected)

    def _update_count(self) -> None:
        ready = sum(1 for file in self._files if not file.is_error)
        errors = len(self._files) - ready
        self._count_label.setText(f"{ready} ready · {errors} error")

    def _ordered_selected(self) -> list[QueueFile]:
        return [file for file in self._files if file in self._selected]

    def _apply_selection(
        self,
        selected: set[QueueFile],
        *,
        preferred: QueueFile | None = None,
        emit: bool = True,
    ) -> None:
        previous = self._current
        previous_selected = self._selected
        self._selected = {file for file in selected if file in self._files}
        visible_selected = [file for file in self._visible if file in self._selected]
        preferred_visible = preferred is not None and any(file is preferred for file in self._visible)
        if visible_selected:
            if preferred_visible and preferred is not None and any(file is preferred for file in visible_selected):
                self._current = preferred
            else:
                self._current = visible_selected[0]
        elif preferred_visible and preferred is not None:
            self._current = preferred
            self._selected = {preferred}
        else:
            self._current = None
        self._refresh_card_states()
        if emit:
            if self._current is not previous:
                self.selected_changed.emit(self._current)
            if self._selected != previous_selected:
                self.selection_scope_changed.emit(self.selected_files)

    def _on_card_clicked(self, queue_file: QueueFile) -> None:
        if QApplication.keyboardModifiers() & Qt.KeyboardModifier.ControlModifier:
            selected = set(self._selected)
            if queue_file in selected:
                selected.remove(queue_file)
            else:
                selected.add(queue_file)
            self._apply_selection(selected, preferred=queue_file if queue_file in selected else None, emit=True)
        else:
            self._apply_selection({queue_file}, preferred=queue_file, emit=True)

    def dragEnterEvent(self, event) -> None:  # noqa: ANN001 - Qt override
        if event.mimeData().hasUrls():
            event.acceptProposedAction()

    def dropEvent(self, event) -> None:  # noqa: ANN001 - Qt override
        paths = [url.toLocalFile() for url in event.mimeData().urls() if url.isLocalFile()]
        if paths:
            self.files_dropped.emit(paths)
            event.acceptProposedAction()
