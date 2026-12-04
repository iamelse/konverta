"""Tests for worker exception boundaries and completion signalling."""

from __future__ import annotations

from pathlib import Path

import app.workers.import_worker as import_worker_module
import app.workers.preview_worker as preview_worker_module
from app.core.processing import ProcessingOptions
from app.services.import_registry import ImportRegistry
from app.workers.base import WorkerOutcome
from app.workers.import_worker import ImportWorker
from app.workers.preview_worker import PreviewWorker
from app.workers.processing_worker import ProcessingWorker


def test_import_worker_emits_error_and_finishes_on_failure(
    qapp: object,
    recorder: object,
    monkeypatch: object,
) -> None:
    """An exception during path expansion must not skip the final signal."""
    del qapp

    def fail(paths: object) -> object:
        raise RuntimeError("expand failed")

    monkeypatch.setattr(import_worker_module, "expand_paths", fail)
    worker = ImportWorker(["input"], ImportRegistry())
    worker.signals.completed.connect(recorder)
    worker.signals.error.connect(recorder)
    worker.signals.finished.connect(recorder)

    worker.run()

    assert str(recorder.calls[0][0]) == "import failed for input: RuntimeError: expand failed"
    outcome = recorder.calls[-1][0]
    assert isinstance(outcome, WorkerOutcome)
    assert outcome.operation == "import"
    assert not outcome.ok
    assert outcome.error is not None


def test_preview_worker_emits_error_and_finishes_on_failure(
    qapp: object,
    recorder: object,
    monkeypatch: object,
) -> None:
    """A preview exception must produce an error and a final outcome."""
    del qapp

    def fail(*args: object) -> object:
        raise RuntimeError("preview failed")

    monkeypatch.setattr(preview_worker_module, "generate_processed_preview", fail)
    worker = PreviewWorker(Path("a.png"), ProcessingOptions(), Path("cache"), 1)
    worker.signals.completed.connect(recorder)
    worker.signals.error.connect(recorder)
    worker.signals.finished.connect(recorder)

    worker.run()

    assert str(recorder.calls[0][0]) == "preview failed for a.png: RuntimeError: preview failed"
    outcome = recorder.calls[-1][0]
    assert isinstance(outcome, WorkerOutcome)
    assert outcome.operation == "preview"
    assert not outcome.ok
    assert outcome.error is not None


def test_processing_worker_emits_error_and_finishes_on_failure(
    qapp: object,
    recorder: object,
) -> None:
    """An export exception must not leave the UI without a final outcome."""
    del qapp

    class FailingService:
        def process(self, source: Path, rotation: int, cancellation: object = None) -> object:
            raise RuntimeError("export failed")

    worker = ProcessingWorker(FailingService(), [(Path("a.png"), 0)])  # type: ignore[arg-type]
    worker.signals.completed.connect(recorder)
    worker.signals.error.connect(recorder)
    worker.signals.finished.connect(recorder)

    worker.run()

    assert str(recorder.calls[0][0]) == "export failed: RuntimeError: export failed"
    outcome = recorder.calls[-1][0]
    assert isinstance(outcome, WorkerOutcome)
    assert outcome.operation == "export"
    assert not outcome.ok
    assert outcome.error is not None
