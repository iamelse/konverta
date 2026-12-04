"""Cooperative cancellation primitives shared by services and workers."""

from __future__ import annotations

from threading import Event


class CancelledError(Exception):
    """Raised when work reaches a cooperative cancellation checkpoint."""


class CancelToken:
    """Thread-safe cancellation state shared with background work."""

    def __init__(self) -> None:
        self._event = Event()

    @property
    def cancelled(self) -> bool:
        """Return whether cancellation has been requested."""
        return self._event.is_set()

    def cancel(self) -> None:
        """Request cancellation at the next safe checkpoint."""
        self._event.set()

    def checkpoint(self) -> None:
        """Raise :class:`CancelledError` when cancellation has been requested."""
        if self._event.is_set():
            raise CancelledError("Operation cancelled")
