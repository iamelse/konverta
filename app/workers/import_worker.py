"""Background worker that probes imported files without blocking the UI."""

from __future__ import annotations

from pathlib import Path

from PySide6.QtCore import QRunnable

from app.services.import_registry import ImportRegistry, normalize_path_key
from app.services.import_service import ImportSummary, ProbeResult, expand_paths, inaccessible_roots, probe_path
from app.ui.widgets.file_table import QueueFile
from app.workers.base import ImportResult, WorkerError, WorkerOutcome, WorkerSignals, worker_error
from app.workers.cancellation import CancelledError, CancelToken


class ImportSignals(WorkerSignals):
    """Signals emitted by :class:`ImportWorker` while probing files."""


class ImportWorker(QRunnable):
    """Probe a batch of paths on a worker thread."""

    def __init__(self, paths: list[str], registry: ImportRegistry, preview_dir: Path | None = None) -> None:
        super().__init__()
        self.setAutoDelete(False)
        self._paths = paths
        self._registry = registry
        self._preview_dir = preview_dir
        self._cancel = CancelToken()
        self.signals = ImportSignals()

    @property
    def cancelled(self) -> bool:
        """Return whether cancellation has been requested."""
        return self._cancel.cancelled

    def cancel(self) -> None:
        """Request cooperative cancellation between files."""
        self._cancel.cancel()

    def run(self) -> None:
        """Expand, reserve, probe, and report a batch of import candidates."""
        outcome = WorkerOutcome("import")
        reserved: list[Path] = []
        reported_error: WorkerError | None = None
        try:
            candidates = expand_paths(self._paths)
            reserved = self._registry.reserve(candidates)
            reserved_keys = {normalize_path_key(path) for path in reserved}
            seen = set(self._registry.queued_keys)
            summary = ImportSummary()
            messages = [
                f"Skipped duplicate: {path.name}"
                for path in candidates
                if normalize_path_key(path) not in reserved_keys
            ]
            summary.duplicate = len(messages)
            inaccessible = inaccessible_roots(self._paths)
            summary.inaccessible = len(inaccessible)
            messages.extend(f"Inaccessible folder: {path}" for path in inaccessible)
            entries: list[QueueFile] = []
            total = len(reserved)
            self.signals.progress.emit(0, total)
            for index, path in enumerate(reserved, start=1):
                self._cancel.checkpoint()
                result: ProbeResult = probe_path(path, seen, self._preview_dir)
                summary.add(result.reason)
                if result.file is not None and not result.file.is_error:
                    self._registry.commit(path)
                    entries.append(result.file)
                else:
                    self._registry.release(path)
                messages.append(result.message)
                self.signals.progress.emit(index, total)
            payload = ImportResult(list(entries), messages, summary)
            outcome.result = payload
            outcome.ok = True
            self.signals.completed.emit(payload)
        except CancelledError:
            outcome.cancelled = True
        except Exception as error:
            reported_error = worker_error("import", error, ", ".join(self._paths))
            outcome.error = reported_error
            self.signals.error.emit(reported_error)
        finally:
            self._registry.release_all(reserved)
            self.signals.finished.emit(outcome)
