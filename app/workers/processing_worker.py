"""Background worker that exports a batch without blocking the UI."""

from __future__ import annotations

from pathlib import Path

from PySide6.QtCore import QRunnable, Signal

from app.services.compression_service import CompressionService, ProcessResult
from app.workers.base import WorkerError, WorkerOutcome, WorkerSignals, worker_error
from app.workers.cancellation import CancelledError, CancelToken


class ProcessingSignals(WorkerSignals):
    """Signals emitted while files are processed."""

    file_progress = Signal(str, int, int)
    file_done = Signal(object)


class ProcessingWorker(QRunnable):
    """Process queued files sequentially with cooperative cancellation."""

    def __init__(self, service: CompressionService, entries: list[tuple[Path, int]]) -> None:
        super().__init__()
        self.setAutoDelete(False)
        self._service = service
        self._entries = entries
        self._cancel = CancelToken()
        self.signals = ProcessingSignals()

    @property
    def cancel_token(self) -> CancelToken:
        """Return the token passed into cancellation-aware services."""
        return self._cancel

    @property
    def cancelled(self) -> bool:
        """Return whether cancellation was requested."""
        return self._cancel.cancelled

    def cancel(self) -> None:
        """Request cancellation; the current stage is allowed to finish safely."""
        self._cancel.cancel()

    def run(self) -> None:
        """Process every source and emit a predictable final outcome."""
        outcome = WorkerOutcome("export")
        results: list[ProcessResult] = []
        reported_error: WorkerError | None = None
        try:
            total = len(self._entries)
            for index, (source, rotation) in enumerate(self._entries, start=1):
                self._cancel.checkpoint()
                self.signals.file_progress.emit(source.name, 0, 1)
                result = self._service.process(source, rotation, self._cancel.checkpoint)
                self.signals.file_progress.emit(source.name, 1, 1)
                results.append(result)
                self.signals.file_done.emit(result)
                self.signals.progress.emit(index, total)
            outcome.result = results
            self.signals.completed.emit(results)
        except CancelledError:
            outcome.cancelled = True
            outcome.result = results
        except Exception as error:
            reported_error = worker_error("export", error)
            outcome.error = reported_error
            outcome.result = results
            self.signals.error.emit(reported_error)
        finally:
            self.signals.finished.emit(outcome)
