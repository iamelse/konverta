"""Tests for local processing-history persistence."""

from __future__ import annotations

import json
from pathlib import Path

from app.core.history import MAX_HISTORY_SESSIONS, HistoryRecord
from app.services.history_service import HistoryService


def make_record(index: int = 0, **overrides: object) -> HistoryRecord:
    data: dict[str, object] = {
        "timestamp": f"2026-01-01T10:{index:02d}:00+00:00",
        "operation": "Compress · JPEG",
        "file_count": 3,
        "succeeded": 3,
        "failed": 0,
        "original_bytes": 2 * 1024 * 1024,
        "output_bytes": 1024 * 1024,
        "status": "completed",
        "destination": "C:/output",
    }
    data.update(overrides)
    return HistoryRecord(**data)  # type: ignore[arg-type]


def test_append_and_load_round_trip(tmp_path: Path) -> None:
    service = HistoryService(tmp_path / "history.json")
    record = make_record()

    service.append(record)

    loaded = service.load()
    assert loaded == [record]
    assert service.path.exists()


def test_load_returns_newest_first(tmp_path: Path) -> None:
    service = HistoryService(tmp_path / "history.json")
    service.append(make_record(0))
    service.append(make_record(1))

    loaded = service.load()
    assert [item.timestamp for item in loaded] == [
        "2026-01-01T10:01:00+00:00",
        "2026-01-01T10:00:00+00:00",
    ]


def test_append_trims_to_max_sessions(tmp_path: Path) -> None:
    service = HistoryService(tmp_path / "history.json")
    for index in range(MAX_HISTORY_SESSIONS + 5):
        service.append(make_record(index % 60))

    loaded = service.load()
    assert len(loaded) == MAX_HISTORY_SESSIONS
    assert loaded[0].timestamp == "2026-01-01T10:44:00+00:00"


def test_clear_keeps_output_files(tmp_path: Path) -> None:
    output = tmp_path / "compressed.jpg"
    output.write_bytes(b"image-data")
    service = HistoryService(tmp_path / "history.json")
    service.append(make_record())

    service.clear()

    assert service.load() == []
    assert output.read_bytes() == b"image-data"


def test_corrupt_file_returns_empty(tmp_path: Path) -> None:
    path = tmp_path / "history.json"
    path.write_text("{ not valid json", encoding="utf-8")

    assert HistoryService(path).load() == []


def test_invalid_records_are_skipped(tmp_path: Path) -> None:
    path = tmp_path / "history.json"
    path.write_text(
        json.dumps(
            {
                "version": 1,
                "sessions": [
                    {"timestamp": "", "operation": "x", "status": "completed"},
                    "not-a-record",
                    make_record().to_dict(),
                ],
            }
        ),
        encoding="utf-8",
    )

    loaded = HistoryService(path).load()

    assert len(loaded) == 1
    assert loaded[0].operation == "Compress · JPEG"


def test_missing_file_returns_empty(tmp_path: Path) -> None:
    assert HistoryService(tmp_path / "missing.json").load() == []
