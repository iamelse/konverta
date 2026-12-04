"""Persistence for locally stored processing-history sessions."""

from __future__ import annotations

import json
import os
from pathlib import Path

from PySide6.QtCore import QStandardPaths

from app.core.constants import APP_NAME
from app.core.history import HISTORY_VERSION, MAX_HISTORY_SESSIONS, HistoryRecord


def default_history_path() -> Path:
    """Return the per-user local path used for the history file."""
    location = QStandardPaths.writableLocation(QStandardPaths.StandardLocation.AppDataLocation)
    base = Path(location) if location else Path.home() / f".{APP_NAME.lower()}"
    return base / "history.json"


class HistoryService:
    """Load, append, and clear export sessions stored in a local JSON file."""

    def __init__(self, path: Path | str | None = None) -> None:
        self._path = Path(path) if path is not None else default_history_path()

    @property
    def path(self) -> Path:
        """Return the backing history file path."""
        return self._path

    def load(self) -> list[HistoryRecord]:
        """Return stored sessions newest first, tolerating missing or corrupt files."""
        try:
            raw = self._path.read_text(encoding="utf-8")
        except (OSError, UnicodeError):
            return []
        try:
            payload = json.loads(raw)
        except (json.JSONDecodeError, TypeError):
            return []
        sessions = payload.get("sessions") if isinstance(payload, dict) else None
        if not isinstance(sessions, list):
            return []

        records: list[HistoryRecord] = []
        for item in sessions:
            if not isinstance(item, dict):
                continue
            try:
                records.append(HistoryRecord.from_dict(item))
            except ValueError:
                continue
        return records

    def append(self, record: HistoryRecord) -> list[HistoryRecord]:
        """Prepend ``record``, trim the log, and persist it atomically."""
        record.validate()
        records = [record, *self.load()][:MAX_HISTORY_SESSIONS]
        self._write(records)
        return records

    def clear(self) -> None:
        """Remove every stored session without touching exported output files."""
        self._write([])

    def _write(self, records: list[HistoryRecord]) -> None:
        self._path.parent.mkdir(parents=True, exist_ok=True)
        payload = {
            "version": HISTORY_VERSION,
            "sessions": [record.to_dict() for record in records],
        }
        temporary = self._path.with_name(f"{self._path.name}.tmp")
        temporary.write_text(json.dumps(payload, indent=2), encoding="utf-8")
        os.replace(temporary, self._path)
