"""Priority-aware scheduling for short-lived preview workers."""

from __future__ import annotations

from dataclasses import dataclass
from typing import TYPE_CHECKING

if TYPE_CHECKING:
    from app.workers.preview_worker import PreviewWorker


@dataclass(slots=True)
class _QueuedPreview:
    priority: int
    order: int
    worker: PreviewWorker


class PreviewScheduler:
    """Bound Konverta previews with explicit priorities and cancellation."""

    def __init__(self, max_concurrent: int = 2) -> None:
        if max_concurrent < 1:
            raise ValueError("max_concurrent must be at least 1")
        self.max_concurrent = max_concurrent
        self._queue: list[_QueuedPreview] = []
        self._active = 0
        self._order = 0

    @property
    def pending_count(self) -> int:
        """Return the number of queued preview requests."""
        return len(self._queue)

    @property
    def active_count(self) -> int:
        """Return the number of preview requests currently running."""
        return self._active

    def submit(self, worker: PreviewWorker, priority: int = 0) -> None:
        """Queue ``worker``; higher priority values run first."""
        self._order += 1
        self._queue.append(_QueuedPreview(priority, self._order, worker))
        self._queue.sort(key=lambda item: (-item.priority, item.order))

    def take_next(self) -> PreviewWorker | None:
        """Start the next request when a preview slot is available."""
        if self._active >= self.max_concurrent or not self._queue:
            return None
        self._active += 1
        return self._queue.pop(0).worker

    def finished(self) -> None:
        """Release one active preview slot."""
        self._active = max(0, self._active - 1)

    def clear(self) -> None:
        """Cancel and discard every queued request."""
        for item in self._queue:
            item.worker.cancel()
        self._queue.clear()
