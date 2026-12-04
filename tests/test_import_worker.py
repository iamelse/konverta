"""Tests for the import worker's duplicate-tracking snapshot."""

from __future__ import annotations

from pathlib import Path

from PIL import Image

from app.services.import_registry import ImportRegistry
from app.services.import_service import (
    IMPORT_REASON_CORRUPTED,
    IMPORT_REASON_DUPLICATE,
    IMPORT_REASON_OVERSIZED,
    IMPORT_REASON_UNSUPPORTED,
    ProbeResult,
    probe_path,
)
from app.workers.base import ImportResult, WorkerOutcome
from app.workers.import_worker import ImportWorker


class CountingRegistry(ImportRegistry):
    """Registry that records how often the queued snapshot is requested."""

    def __init__(self) -> None:
        super().__init__()
        self.snapshot_reads = 0

    @property
    def queued_keys(self) -> frozenset[str]:
        self.snapshot_reads += 1
        return super().queued_keys


def test_import_worker_uses_one_mutable_snapshot(qapp: object, make_image: object) -> None:
    """A batch snapshots queued keys once and probes with a mutable seen-set."""
    del qapp
    first: Path = make_image("first.png")
    second: Path = make_image("second.png")
    registry = CountingRegistry()
    worker = ImportWorker([str(first), str(second)], registry)
    outcomes: list[WorkerOutcome] = []
    worker.signals.finished.connect(lambda outcome: outcomes.append(outcome))

    worker.run()

    assert registry.snapshot_reads == 1
    assert outcomes[0].error is None
    assert outcomes[0].cancelled is False
    result = outcomes[0].result
    assert isinstance(result, ImportResult)
    assert len(result.entries) == 2


def test_probe_path_rejects_invalid_files_without_queue_cards(
    qapp: object,
    tmp_path: Path,
    monkeypatch: object,
    make_image: object,
) -> None:
    """Validation failures return no queue entry and carry a reason bucket."""
    del qapp
    valid: Path = make_image("valid.png")
    unsupported = tmp_path / "notes.txt"
    unsupported.write_text("not an image", encoding="utf-8")
    corrupted = tmp_path / "broken.png"
    corrupted.write_bytes(b"not an image")
    mislabeled = tmp_path / "mislabeled.png"
    Image.new("RGB", (32, 24)).save(mislabeled, format="JPEG")
    seen: set[str] = set()

    valid_result = probe_path(valid, seen)
    unsupported_result = probe_path(unsupported, seen)
    corrupted_result = probe_path(corrupted, seen)
    mislabeled_result = probe_path(mislabeled, seen)
    duplicate_result = probe_path(valid, seen)

    assert valid_result.file is not None
    assert unsupported_result.file is None
    assert unsupported_result.reason == IMPORT_REASON_UNSUPPORTED
    assert corrupted_result.file is None
    assert corrupted_result.reason == IMPORT_REASON_CORRUPTED
    assert mislabeled_result.file is None
    assert mislabeled_result.reason == IMPORT_REASON_UNSUPPORTED
    assert duplicate_result.file is None
    assert duplicate_result.reason == IMPORT_REASON_DUPLICATE

    monkeypatch.setattr("app.services.import_service.MAX_IMPORT_FILE_BYTES", 4)
    oversized = tmp_path / "large.png"
    oversized.write_bytes(b"12345")
    oversized_result = probe_path(oversized, seen)

    assert oversized_result.file is None
    assert oversized_result.reason == IMPORT_REASON_OVERSIZED


def test_import_worker_reports_all_validation_buckets(
    qapp: object,
    tmp_path: Path,
    recorder: object,
    monkeypatch: object,
    make_image: object,
    make_queue_file: object,
) -> None:
    """A mixed batch imports valid files and summarizes every failure category."""
    del qapp
    valid: Path = make_image("valid.png")
    unsupported = tmp_path / "notes.txt"
    unsupported.write_text("not an image", encoding="utf-8")
    corrupted: Path = make_image("broken.png")
    oversized: Path = make_image("large.png")
    prequeued: Path = make_image("already.png")
    missing_folder = tmp_path / "missing-folder"

    registry = ImportRegistry()
    registry.commit(prequeued)

    def fake_expand(paths: object) -> list[Path]:
        del paths
        return [valid, unsupported, corrupted, oversized, prequeued]

    def fake_probe(path: Path, seen: object, preview_dir: object) -> ProbeResult:
        del seen, preview_dir
        if path == valid:
            return ProbeResult(make_queue_file(path), f"Imported {path.name}")
        if path == unsupported:
            return ProbeResult(None, f"Unsupported file: {path.name}", reason=IMPORT_REASON_UNSUPPORTED)
        if path == corrupted:
            return ProbeResult(None, f"Unreadable file: {path.name}", reason=IMPORT_REASON_CORRUPTED)
        return ProbeResult(None, f"Oversized file: {path.name}", reason=IMPORT_REASON_OVERSIZED)

    monkeypatch.setattr("app.workers.import_worker.expand_paths", fake_expand)
    monkeypatch.setattr("app.workers.import_worker.probe_path", fake_probe)
    worker = ImportWorker(
        [str(valid), str(unsupported), str(corrupted), str(oversized), str(prequeued), str(missing_folder)],
        registry,
    )
    worker.signals.completed.connect(recorder)
    worker.signals.finished.connect(recorder)

    worker.run()

    result = next(call[0] for call in recorder.calls if isinstance(call[0], ImportResult))
    assert [entry.name for entry in result.entries] == ["valid.png"]
    assert all(not entry.is_error for entry in result.entries)
    assert result.summary is not None
    assert result.summary.imported == 1
    assert result.summary.unsupported == 1
    assert result.summary.corrupted == 1
    assert result.summary.duplicate == 1
    assert result.summary.oversized == 1
    assert result.summary.inaccessible == 1
    assert result.summary.text() == (
        "Imported 1 · unsupported 1 · corrupted/unreadable 1 · duplicates 1 · oversized 1 · "
        "inaccessible folders 1"
    )
