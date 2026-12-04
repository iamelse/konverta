"""Locally stored processing-history records for Konverta."""

from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime
from typing import Any

HISTORY_VERSION = 1
HISTORY_STATUSES = frozenset({"completed", "failed", "cancelled"})
MAX_HISTORY_SESSIONS = 100


def now_timestamp() -> str:
    """Return the current local time as an ISO 8601 string with timezone."""
    return datetime.now().astimezone().isoformat(timespec="seconds")


@dataclass(slots=True)
class HistoryRecord:
    """One completed export session shown in the processing history."""

    timestamp: str
    operation: str
    file_count: int
    succeeded: int
    failed: int
    original_bytes: int
    output_bytes: int
    status: str
    destination: str = ""

    def validate(self) -> None:
        """Reject records that cannot be displayed or persisted safely."""
        if not self.timestamp.strip():
            raise ValueError("History timestamp must not be empty")
        if not self.operation.strip():
            raise ValueError("History operation must not be empty")
        if self.status not in HISTORY_STATUSES:
            raise ValueError(f"Unsupported history status: {self.status!r}")
        if self.file_count < 0 or self.succeeded < 0 or self.failed < 0:
            raise ValueError("History counts must not be negative")
        if self.original_bytes < 0 or self.output_bytes < 0:
            raise ValueError("History sizes must not be negative")

    @property
    def saved_bytes(self) -> int:
        """Return the byte difference between input and output totals."""
        return self.original_bytes - self.output_bytes

    @property
    def saved_percent(self) -> float:
        """Return the percentage saved relative to the original size."""
        if self.original_bytes <= 0:
            return 0.0
        return self.saved_bytes / self.original_bytes * 100.0

    @property
    def display_date(self) -> str:
        """Return a compact human-readable local date and time."""
        try:
            stamp = datetime.fromisoformat(self.timestamp)
        except ValueError:
            return self.timestamp
        return stamp.strftime("%b %d, %Y · %H:%M")

    def to_dict(self) -> dict[str, Any]:
        """Serialize this record for JSON persistence."""
        return {
            "timestamp": self.timestamp,
            "operation": self.operation,
            "file_count": self.file_count,
            "succeeded": self.succeeded,
            "failed": self.failed,
            "original_bytes": self.original_bytes,
            "output_bytes": self.output_bytes,
            "status": self.status,
            "destination": self.destination,
        }

    @classmethod
    def from_dict(cls, data: dict[str, Any]) -> HistoryRecord:
        """Rebuild a record from persisted JSON, rejecting malformed entries."""
        try:
            record = cls(
                timestamp=str(data["timestamp"]),
                operation=str(data["operation"]),
                file_count=int(data["file_count"]),
                succeeded=int(data["succeeded"]),
                failed=int(data["failed"]),
                original_bytes=int(data["original_bytes"]),
                output_bytes=int(data["output_bytes"]),
                status=str(data["status"]),
                destination=str(data.get("destination", "")),
            )
        except (KeyError, TypeError, ValueError) as error:
            raise ValueError("Invalid history record") from error
        record.validate()
        return record
