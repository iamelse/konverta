"""Regression tests for preview result identity and stale-result handling."""

from __future__ import annotations

from pathlib import Path

from app.ui.main_window import MainWindow
from app.workers.base import WorkerError
from app.workers.preview_worker import PreviewOutcome, PreviewWorker


class CapturingThreadPool:
    """Capture started workers without running them on background threads."""

    def __init__(self) -> None:
        self.workers: list[tuple[PreviewWorker, float]] = []

    def setMaxThreadCount(self, count: int) -> None:
        """Accept runtime concurrency configuration."""
        del count

    def setExpiryTimeout(self, timeout: int) -> None:
        """Accept idle-thread expiry configuration."""
        del timeout

    def clear(self) -> None:
        """Ignore queued worker cleanup."""

    def start(self, worker: PreviewWorker, priority: float = 0) -> None:
        """Record a started worker."""
        self.workers.append((worker, priority))


def test_stale_preview_cannot_replace_current_selection(
    qapp: object,
    settings: object,
    make_image: object,
    make_queue_file: object,
) -> None:
    """A result from image A must not overwrite image B's preview."""
    del qapp
    pool = CapturingThreadPool()
    window = MainWindow(settings)
    window._preview_pool = pool  # type: ignore[assignment]

    path_a = make_image("a.png")
    path_b = make_image("b.png", (40, 30), (200, 20, 20))
    file_a = make_queue_file(path_a)
    file_b = make_queue_file(path_b)

    window._on_file_selected(file_a)
    window._request_preview()
    worker_a = pool.workers[-1][0]

    window._on_file_selected(file_b)
    assert window._preview_token > worker_a.token
    assert window._preview_identity != worker_a.identity

    window._request_preview()
    worker_b = pool.workers[-1][0]

    stale_path: Path = make_image("stale.png")
    current_path: Path = make_image("current.png")

    window._on_preview_completed(PreviewOutcome(worker_a.request, path=stale_path))
    assert window.preview.processed_path is None

    window._on_preview_completed(PreviewOutcome(worker_b.request, path=current_path))
    assert window.preview.processed_path == current_path

    window._on_preview_completed(PreviewOutcome(worker_a.request, path=stale_path))
    assert window.preview.processed_path == current_path

    window.preview.set_status("Previewing B")
    window._on_preview_error(worker_a, WorkerError("preview", str(path_a), "outdated failure"))
    assert window.preview.status_text == "Previewing B"


def test_format_change_without_file_keeps_idle_preview(qapp: object, settings: object) -> None:
    """Changing export format before importing keeps the neutral placeholder."""
    del qapp
    window = MainWindow(settings)
    assert window.preview.preview_state == "idle"
    assert window.preview._placeholder._message.text() == "No preview yet"

    window.inspector.format_section.set_format("PNG")
    assert not window._preview_timer.isActive()
    window._request_preview()

    assert window.preview.preview_state == "idle"
    assert window.preview._placeholder._message.text() == "No preview yet"
    assert window.preview._placeholder._icon._name == "image"
    assert not window.preview._placeholder._retry.isVisible()
