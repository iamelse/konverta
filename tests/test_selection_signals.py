"""Tests for deterministic batch selection state and signals."""

from __future__ import annotations

from PySide6.QtCore import Qt
from PySide6.QtTest import QSignalSpy

import app.ui.widgets.sidebar as sidebar_module
from app.ui.widgets.file_table import QueueFile
from app.ui.widgets.sidebar import BatchQueuePanel


def make_file(name: str) -> QueueFile:
    """Build a simple queue entry for selection tests."""
    return QueueFile(
        name=name,
        ext="PNG",
        dims="32 × 24 px",
        width=32,
        height=24,
        original_mb=1.0,
        thumbnail=None,
    )


def test_select_all_and_deselect_all_emit_once_when_current_changes(qapp: object) -> None:
    """Select all and deselect all update the current file with one signal each."""
    del qapp
    panel = BatchQueuePanel()
    first = make_file("first.png")
    second = make_file("second.png")
    panel.add_files([first, second])
    panel.select(1)
    spy = QSignalSpy(panel.selected_changed)

    panel.deselect_all()
    assert panel.current_file is None
    assert panel.selected_files == ()
    assert spy.count() == 1
    assert spy.at(0)[0] is None

    panel.select_all()
    assert panel.current_file is first
    assert panel.selected_files == (first, second)
    assert spy.count() == 2
    assert spy.at(1)[0] is first


def test_select_all_preserves_current_without_duplicate_signal(qapp: object) -> None:
    """Select all does not restart the preview when the current file stays selected."""
    del qapp
    panel = BatchQueuePanel()
    first = make_file("first.png")
    second = make_file("second.png")
    panel.add_files([first, second])
    panel.select(1)
    spy = QSignalSpy(panel.selected_changed)

    panel.select_all()

    assert panel.selected_files == (first, second)
    assert panel.current_file is second
    assert spy.count() == 0


def test_selection_scope_signal_emits_when_current_stays_selected(qapp: object) -> None:
    """Export-scope listeners are notified even when the preview target is unchanged."""
    del qapp
    panel = BatchQueuePanel()
    first = make_file("first.png")
    second = make_file("second.png")
    panel.add_files([first, second])
    panel.select(1)
    spy = QSignalSpy(panel.selection_scope_changed)

    panel.select_all()

    assert panel.selected_files == (first, second)
    assert panel.current_file is second
    assert spy.count() == 1
    assert spy.at(0)[0] == (first, second)


def test_ctrl_deselect_current_uses_visible_queue_order(qapp: object, monkeypatch: object) -> None:
    """Removing the current file from a multi-selection chooses a deterministic successor."""
    del qapp
    monkeypatch.setattr(
        sidebar_module.QApplication,
        "keyboardModifiers",
        staticmethod(lambda: Qt.KeyboardModifier.ControlModifier),
    )
    panel = BatchQueuePanel()
    first = make_file("first.png")
    second = make_file("second.png")
    third = make_file("third.png")
    panel.add_files([first, second, third])
    panel.select_all()
    panel._apply_selection(set(panel._visible), preferred=third, emit=False)
    spy = QSignalSpy(panel.selected_changed)

    panel._on_card_clicked(third)

    assert panel.selected_files == (first, second)
    assert panel.current_file is first
    assert spy.count() == 1
    assert spy.at(0)[0] is first


def test_filter_hiding_current_emits_once_and_restore_reemits(qapp: object) -> None:
    """Filter changes keep the current selection consistent without duplicate signals."""
    del qapp
    panel = BatchQueuePanel()
    first = make_file("alpha.png")
    second = make_file("beta.png")
    panel.add_files([first, second])
    panel.select(1)
    spy = QSignalSpy(panel.selected_changed)

    panel._search.setText("alpha")
    assert panel.current_file is None
    assert spy.count() == 1
    assert spy.at(0)[0] is None

    panel._search.setText("")
    assert panel.current_file is second
    assert spy.count() == 2
    assert spy.at(1)[0] is second


def test_remove_selected_selects_next_visible_file_once(qapp: object) -> None:
    """Removing the current selection emits one replacement current file."""
    del qapp
    panel = BatchQueuePanel()
    first = make_file("first.png")
    second = make_file("second.png")
    panel.add_files([first, second])
    panel.select(0)
    spy = QSignalSpy(panel.selected_changed)

    panel.remove_selected()

    assert panel.all_files == (second,)
    assert panel.selected_files == (second,)
    assert panel.current_file is second
    assert spy.count() == 1
    assert spy.at(0)[0] is second


def test_clear_completed_preserves_current_without_signal(qapp: object) -> None:
    """Clearing another completed file leaves the current selection and preview untouched."""
    del qapp
    panel = BatchQueuePanel()
    first = make_file("first.png")
    second = make_file("second.png")
    panel.add_files([first, second])
    panel.select(1)
    first.status = "done"
    spy = QSignalSpy(panel.selected_changed)

    panel.clear_completed()

    assert panel.all_files == (second,)
    assert panel.current_file is second
    assert spy.count() == 0
