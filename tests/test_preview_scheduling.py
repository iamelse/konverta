"""Tests for preview scheduling and non-blocking shutdown."""

from __future__ import annotations

from pathlib import Path

from PySide6.QtCore import QThreadPool
from PySide6.QtGui import QCloseEvent

import app.workers.preview_worker as preview_worker_module
from app.core.processing import ProcessingOptions
from app.services.preview_scheduler import PreviewScheduler
from app.services.preview_service import PreviewResult
from app.ui.main_window import MainWindow
from app.workers.preview_worker import PreviewWorker


def make_worker(name: str) -> PreviewWorker:
    """Build a lightweight preview worker for scheduler tests."""
    return PreviewWorker(Path(name), ProcessingOptions(), Path("cache"), 1)


def test_higher_priority_preview_starts_first(qapp: object) -> None:
    """Priority ordering overrides submission order."""
    del qapp
    scheduler = PreviewScheduler(max_concurrent=1)
    low = make_worker("low.png")
    high = make_worker("high.png")
    scheduler.submit(low, priority=1)
    scheduler.submit(high, priority=10)

    assert scheduler.take_next() is high


def test_scheduler_honours_concurrency_limit(qapp: object) -> None:
    """Only the configured number of previews can run at once."""
    del qapp
    scheduler = PreviewScheduler(max_concurrent=1)
    scheduler.submit(make_worker("first.png"))
    scheduler.submit(make_worker("second.png"))

    assert scheduler.take_next() is not None
    assert scheduler.take_next() is None
    scheduler.finished()
    assert scheduler.take_next() is not None


def test_clear_cancels_pending_previews(qapp: object) -> None:
    """Invalidation cancels queued previews that never started."""
    del qapp
    scheduler = PreviewScheduler()
    worker = make_worker("pending.png")
    scheduler.submit(worker)

    scheduler.clear()

    assert worker.cancelled
    assert scheduler.pending_count == 0


def test_close_does_not_block_on_thread_pool(qapp: object, settings: object, monkeypatch: object) -> None:
    """Closing the window never performs a synchronous thread-pool wait."""
    del qapp

    def forbidden_wait(self: QThreadPool) -> bool:
        del self
        raise AssertionError("closeEvent waited for the thread pool")

    monkeypatch.setattr(QThreadPool, "waitForDone", forbidden_wait)
    monkeypatch.setattr(MainWindow, "_confirm_close", lambda self: True)
    window = MainWindow(settings)  # type: ignore[arg-type]
    event = QCloseEvent()

    window.closeEvent(event)

    assert event.isAccepted()


def test_preview_worker_forwards_display_budget(
    tmp_path: Path,
    monkeypatch: object,
) -> None:
    """The viewport/DPR pixel budget reaches the preview generator."""
    captured: list[tuple[int, int] | None] = []

    def fake_generate(
        source: Path,
        directory: Path,
        options: object,
        thumbnail: object = None,
        cancellation: object = None,
        maximum: tuple[int, int] | None = None,
    ) -> PreviewResult:
        del source, directory, options, thumbnail, cancellation
        captured.append(maximum)
        return PreviewResult(Path("preview.png"), 32, 24)

    monkeypatch.setattr(preview_worker_module, "generate_processed_preview", fake_generate)
    worker = PreviewWorker(Path("source.png"), ProcessingOptions(), tmp_path, 1, maximum=(777, 555))

    worker.run()

    assert captured == [(777, 555)]
