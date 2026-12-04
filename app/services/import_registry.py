"""Thread-safe registry for queued and pending import paths."""

from __future__ import annotations

import os
from collections.abc import Iterable
from pathlib import Path
from threading import RLock


def normalize_path_key(path: str | Path) -> str:
    """Return a comparable key for ``path`` using OS-appropriate casing."""
    resolved = str(Path(path).expanduser().resolve(strict=False))
    return resolved.casefold() if os.name == "nt" else resolved


class ImportRegistry:
    """Track queued files and files reserved by active import workers."""

    def __init__(self) -> None:
        self._lock = RLock()
        self._queued: set[str] = set()
        self._reserved: set[str] = set()

    @property
    def queued_keys(self) -> frozenset[str]:
        """Return a snapshot of normalized paths already present in the queue."""
        with self._lock:
            return frozenset(self._queued)

    @property
    def reserved_keys(self) -> frozenset[str]:
        """Return a snapshot of normalized paths reserved by active imports."""
        with self._lock:
            return frozenset(self._reserved)

    def reserve(self, paths: Iterable[Path]) -> list[Path]:
        """Atomically reserve paths that are neither queued nor already reserved."""
        reserved: list[Path] = []
        with self._lock:
            for path in paths:
                key = normalize_path_key(path)
                if key in self._queued or key in self._reserved:
                    continue
                self._reserved.add(key)
                reserved.append(path)
        return reserved

    def commit(self, path: Path) -> None:
        """Move a successfully imported reservation into the queued set."""
        key = normalize_path_key(path)
        with self._lock:
            self._reserved.discard(key)
            self._queued.add(key)

    def release(self, path: Path) -> None:
        """Release a failed, skipped, or cancelled reservation."""
        key = normalize_path_key(path)
        with self._lock:
            self._reserved.discard(key)

    def release_all(self, paths: Iterable[Path]) -> None:
        """Release every reservation in ``paths``."""
        for path in paths:
            self.release(path)

    def remove_queued(self, paths: Iterable[Path]) -> None:
        """Remove paths from the queued set when queue entries are removed."""
        with self._lock:
            for path in paths:
                self._queued.discard(normalize_path_key(path))

    def clear_queue(self) -> None:
        """Clear all queued paths without touching active reservations."""
        with self._lock:
            self._queued.clear()

    def rebuild_queue(self, paths: Iterable[Path]) -> None:
        """Replace the queued set with ``paths``."""
        with self._lock:
            self._queued = {normalize_path_key(path) for path in paths}
