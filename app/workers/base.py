"""Shared signal and outcome types for Konverta background workers."""

from __future__ import annotations

from dataclasses import dataclass
from typing import TYPE_CHECKING

from PySide6.QtCore import QObject, Signal

if TYPE_CHECKING:
    from app.services.import_service import ImportSummary


@dataclass(slots=True)
class WorkerError:
    """A reported worker failure with operation and path context."""

    operation: str
    path: str
    message: str

    def __str__(self) -> str:
        """Return a user-facing error message with relevant context."""
        if self.path:
            return f"{self.operation} failed for {self.path}: {self.message}"
        return f"{self.operation} failed: {self.message}"


@dataclass(slots=True)
class WorkerOutcome:
    """Final result of one worker execution."""

    operation: str
    ok: bool = False
    cancelled: bool = False
    error: WorkerError | None = None
    result: object | None = None


@dataclass(slots=True)
class ImportResult:
    """Successful payload emitted by :class:`ImportWorker`."""

    entries: list[object]
    messages: list[str]
    summary: ImportSummary | None = None


class WorkerSignals(QObject):
    """Signals shared by all QRunnable workers."""

    progress = Signal(int, int)
    completed = Signal(object)
    error = Signal(object)
    finished = Signal(object)


def worker_error(operation: str, error: BaseException, path: str = "") -> WorkerError:
    """Build a :class:`WorkerError` from an exception and optional path."""
    message = f"{type(error).__name__}: {error}"
    return WorkerError(operation, path, message)
