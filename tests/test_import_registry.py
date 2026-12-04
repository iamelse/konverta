"""Tests for the centralized import reservation registry."""

from __future__ import annotations

import os
from pathlib import Path

import app.workers.import_worker as import_worker_module
from app.services.import_registry import ImportRegistry, normalize_path_key
from app.services.import_service import ProbeResult
from app.workers.base import WorkerOutcome
from app.workers.import_worker import ImportWorker


def test_reserve_commit_and_release_are_idempotent(tmp_path: Path) -> None:
    """A path cannot be reserved twice and reservations are released cleanly."""
    path = tmp_path / "photo.png"
    registry = ImportRegistry()

    first = registry.reserve([path])
    second = registry.reserve([path])

    assert first == [path]
    assert second == []
    assert normalize_path_key(path) in registry.reserved_keys

    registry.commit(path)
    assert normalize_path_key(path) in registry.queued_keys
    assert normalize_path_key(path) not in registry.reserved_keys
    assert registry.reserve([path]) == []

    registry.remove_queued([path])
    assert registry.reserve([path]) == [path]
    registry.release(path)
    assert registry.reserve([path]) == [path]


def test_path_key_uses_os_case_rules() -> None:
    """Path normalization folds case only on case-insensitive systems."""
    if os.name == "nt":
        assert normalize_path_key("C:/Photos/A.PNG") == normalize_path_key("c:/photos/a.png")
    else:
        assert normalize_path_key("/tmp/A.png") != normalize_path_key("/tmp/a.png")


def test_two_import_workers_cannot_queue_the_same_file(
    qapp: object,
    monkeypatch: object,
    make_image: object,
    make_queue_file: object,
) -> None:
    """Overlapping import requests reserve a file atomically."""
    del qapp
    path = make_image("duplicate.png")
    registry = ImportRegistry()
    imported: list[object] = []

    def fake_expand(paths: object) -> list[Path]:
        del paths
        return [path]

    def fake_probe(source: Path, seen: object, preview_dir: object) -> ProbeResult:
        del seen, preview_dir
        return ProbeResult(make_queue_file(source), f"Imported {source.name}")

    monkeypatch.setattr(import_worker_module, "expand_paths", fake_expand)
    monkeypatch.setattr(import_worker_module, "probe_path", fake_probe)

    workers = [ImportWorker([str(path)], registry) for _ in range(2)]
    for worker in workers:
        worker.signals.completed.connect(lambda result: imported.extend(result.entries))
        worker.run()

    assert len(imported) == 1
    assert len(registry.queued_keys) == 1
    assert normalize_path_key(path) in registry.queued_keys


def test_cancelled_import_releases_unprocessed_reservations(
    qapp: object,
    recorder: object,
    monkeypatch: object,
    make_image: object,
) -> None:
    """Cancelled imports leave no stale reservations behind."""
    del qapp
    path = make_image("cancelled.png")
    registry = ImportRegistry()

    def fake_expand(paths: object) -> list[Path]:
        del paths
        return [path]

    monkeypatch.setattr(import_worker_module, "expand_paths", fake_expand)
    worker = ImportWorker([str(path)], registry)
    worker.signals.finished.connect(recorder)
    worker.cancel()
    worker.run()

    outcome: WorkerOutcome = recorder.calls[-1][0]
    assert outcome.cancelled
    assert not outcome.ok
    assert registry.reserved_keys == frozenset()
    assert registry.queued_keys == frozenset()
