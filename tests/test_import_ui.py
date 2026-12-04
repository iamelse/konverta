"""Tests for the unified import toolbar and categorized import feedback."""

from __future__ import annotations

from PySide6.QtCore import Qt
from PySide6.QtTest import QTest
from PySide6.QtWidgets import QFileDialog, QPushButton

from app.services.import_service import ImportSummary
from app.ui.main_window import MainWindow
from app.workers.base import ImportResult


def test_toolbar_exposes_one_import_menu_and_clear_completed(qapp: object, settings: object) -> None:
    """The toolbar replaces separate add buttons with a single Import menu."""
    del qapp
    window = MainWindow(settings)
    toolbar = window._build_toolbar()

    import_button = toolbar.findChild(QPushButton, "ImportButton")
    assert import_button is not None
    assert import_button.text() == "Import"

    menu = import_button.menu()
    assert menu is not None
    assert menu.objectName() == "ImportMenu"
    actions = menu.actions()
    assert [action.objectName() for action in actions] == ["ImportFilesAction", "ImportFolderAction"]
    assert [action.text() for action in actions] == ["Import Files", "Import Folder"]
    assert actions[0].toolTip() == "Select multiple images from your computer"
    assert actions[1].toolTip() == "Import supported images from a selected folder"

    button_texts = [button.text() for button in toolbar.findChildren(QPushButton)]
    assert "Clear Completed" in button_texts
    assert "Add Images" not in button_texts
    assert "Add Folder" not in button_texts


def test_import_menu_actions_use_native_pickers(
    qapp: object,
    settings: object,
    monkeypatch: object,
) -> None:
    """Both menu entries open the matching native picker and converge on import."""
    del qapp
    window = MainWindow(settings)
    toolbar = window._build_toolbar()
    import_button = toolbar.findChild(QPushButton, "ImportButton")
    assert import_button is not None
    menu = import_button.menu()
    assert menu is not None

    calls: list[list[str]] = []
    monkeypatch.setattr(QFileDialog, "getOpenFileNames", staticmethod(lambda *args: (["file.png"], "")))
    monkeypatch.setattr(QFileDialog, "getExistingDirectory", staticmethod(lambda *args: "folder"))
    monkeypatch.setattr(window, "_import_paths", lambda paths: calls.append(list(paths)))

    actions = menu.actions()
    actions[0].trigger()
    actions[1].trigger()
    assert calls == [["file.png"], ["folder"]]

    calls.clear()
    widget = actions[0].defaultWidget()
    assert widget is not None
    QTest.mouseClick(widget, Qt.MouseButton.LeftButton)
    assert calls == [["file.png"]]


def test_import_completion_shows_one_categorized_summary(qapp: object, settings: object) -> None:
    """Completed imports report all validation buckets in one status message."""
    del qapp
    window = MainWindow(settings)
    summary = ImportSummary(imported=2, unsupported=1, corrupted=1, duplicate=1, oversized=1)

    window._on_import_completed(ImportResult([], ["Unsupported file: notes.txt"], summary))

    assert window.preview.status_text == (
        "Imported 2 · unsupported 1 · corrupted/unreadable 1 · duplicates 1 · oversized 1"
    )
    assert "Unsupported file: notes.txt" in window.preview._status_label.toolTip()
