"""Tests for cooperative cancellation and atomic export safety."""

from __future__ import annotations

from pathlib import Path

import pytest

import app.engines.pillow_engine as pillow_engine_module
from app.core.cancellation import CancelledError
from app.core.processing import ProcessingOptions
from app.services.compression_service import CompressionService, ProcessResult
from app.services.import_registry import ImportRegistry
from app.services.import_service import ProbeResult
from app.workers.base import WorkerOutcome
from app.workers.import_worker import ImportWorker
from app.workers.preview_worker import PreviewWorker
from app.workers.processing_worker import ProcessingWorker


def test_preview_worker_respects_cancellation(
    qapp: object,
    recorder: object,
    make_image: object,
    options: ProcessingOptions,
) -> None:
    """A cancelled preview emits only a final cancelled outcome."""
    del qapp
    worker = PreviewWorker(make_image("cancel.png"), options, Path("cache"), 1)
    worker.signals.completed.connect(recorder)
    worker.signals.error.connect(recorder)
    worker.signals.finished.connect(recorder)
    worker.cancel()

    worker.run()

    outcome: WorkerOutcome = recorder.calls[-1][0]
    assert outcome.cancelled
    assert not outcome.ok
    assert len(recorder.calls) == 1


def test_folder_import_cancellation_releases_remaining_reservations(
    qapp: object,
    recorder: object,
    monkeypatch: object,
    make_image: object,
    make_queue_file: object,
) -> None:
    """Cancelled folder imports keep completed files and release the rest."""
    del qapp
    paths = [make_image(f"folder_{index}.png") for index in range(3)]
    registry = ImportRegistry()
    worker = ImportWorker([str(paths[0].parent)], registry)

    def fake_expand(values: object) -> list[Path]:
        del values
        return paths

    def fake_probe(path: Path, seen: object, preview_dir: object) -> ProbeResult:
        del seen, preview_dir
        if path == paths[0]:
            worker.cancel()
        return ProbeResult(make_queue_file(path), f"Imported {path.name}")

    monkeypatch.setattr("app.workers.import_worker.expand_paths", fake_expand)
    monkeypatch.setattr("app.workers.import_worker.probe_path", fake_probe)
    worker.signals.finished.connect(recorder)

    worker.run()

    outcome: WorkerOutcome = recorder.calls[-1][0]
    assert outcome.cancelled
    assert len(registry.queued_keys) == 1
    assert registry.reserved_keys == frozenset()


def test_atomic_export_preserves_existing_output_on_cancellation(
    tmp_path: Path,
    monkeypatch: object,
    make_image: object,
) -> None:
    """A cancelled replace leaves the pre-existing output untouched and no temp file."""
    source = make_image("atomic.png", (40, 30))
    output_dir = tmp_path / "out"
    options = ProcessingOptions(fmt="PNG", output_dir=str(output_dir), overwrite=True)
    service = CompressionService(options)
    destination = options.output_path(source)
    destination.write_bytes(b"original output")

    def cancelled_replace(source_path: str | Path, target_path: str | Path) -> None:
        del source_path, target_path
        raise CancelledError("cancelled before replace")

    monkeypatch.setattr(pillow_engine_module.os, "replace", cancelled_replace)

    with pytest.raises(CancelledError):
        service.process(source)

    assert destination.read_bytes() == b"original output"
    assert list(output_dir.glob(f".{destination.stem}.*")) == []


def test_processing_worker_stops_before_next_file(
    recorder: object,
) -> None:
    """ProcessingWorker stops between files when cancellation is requested."""
    processed: list[Path] = []

    class CancellingService:
        def process(
            self,
            source: Path,
            rotation: int,
            cancellation: object = None,
        ) -> ProcessResult:
            del rotation
            processed.append(source)
            if callable(cancellation):
                cancellation()
            return ProcessResult(source, None, 0, 0, 0, message="stub")

    worker = ProcessingWorker(
        CancellingService(),  # type: ignore[arg-type]
        [(Path("a.png"), 0), (Path("b.png"), 0)],
    )
    worker.signals.finished.connect(recorder)
    worker.cancel()

    worker.run()

    outcome: WorkerOutcome = recorder.calls[-1][0]
    assert outcome.cancelled
    assert processed == []
