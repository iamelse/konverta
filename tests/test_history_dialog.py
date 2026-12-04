"""Tests for the processing-history dialog."""

from __future__ import annotations

from pathlib import Path

from PySide6.QtWidgets import QFrame, QLabel

from app.core.history import HistoryRecord
from app.services.history_service import HistoryService
from app.ui.dialogs.history_dialog import HistoryDialog


def make_record(index: int = 0, **overrides: object) -> HistoryRecord:
    data: dict[str, object] = {
        "timestamp": f"2026-01-01T10:{index:02d}:00+00:00",
        "operation": "Compress · JPEG",
        "file_count": 2,
        "succeeded": 2,
        "failed": 0,
        "original_bytes": 2 * 1024 * 1024,
        "output_bytes": 1024 * 1024,
        "status": "completed",
        "destination": "C:/output",
    }
    data.update(overrides)
    return HistoryRecord(**data)  # type: ignore[arg-type]


def test_empty_history_shows_empty_state(qapp, tmp_path: Path) -> None:
    del qapp
    dialog = HistoryDialog(HistoryService(tmp_path / "history.json"))

    assert dialog.findChild(QLabel, "HistoryEmpty") is not None
    assert not dialog._clear_button.isEnabled()


def test_records_render_as_cards(qapp, tmp_path: Path) -> None:
    del qapp
    service = HistoryService(tmp_path / "history.json")
    service.append(make_record(0))
    service.append(make_record(1, status="failed", failed=2, succeeded=0))
    dialog = HistoryDialog(service)

    cards = dialog.findChildren(QFrame, "HistoryCard")
    assert len(cards) == 2
    assert dialog.findChild(QLabel, "HistoryEmpty") is None
    assert dialog._count.text() == "2 session(s)"
    titles = [card.findChild(QLabel, "HistoryCardTitle").text() for card in cards]
    assert titles == ["Compress · JPEG", "Compress · JPEG"]
    statuses = [card.findChild(QLabel, "HistoryStatus").text() for card in cards]
    assert statuses == ["Failed", "Completed"]


def test_card_reports_savings(qapp, tmp_path: Path) -> None:
    del qapp
    service = HistoryService(tmp_path / "history.json")
    service.append(make_record())
    dialog = HistoryDialog(service)

    stats = dialog.findChild(QLabel, "HistoryCardStats")
    assert stats is not None
    assert "2 files" in stats.text()
    assert "50% saved" in stats.text()


def test_clear_history_removes_sessions_only(qapp, tmp_path: Path) -> None:
    del qapp
    output = tmp_path / "compressed.jpg"
    output.write_bytes(b"image-data")
    service = HistoryService(tmp_path / "history.json")
    service.append(make_record())
    dialog = HistoryDialog(service)

    dialog.clear_history()

    assert service.load() == []
    assert output.read_bytes() == b"image-data"
    assert dialog.findChild(QLabel, "HistoryEmpty") is not None
    assert not dialog._clear_button.isEnabled()
