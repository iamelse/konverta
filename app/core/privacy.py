"""Local-privacy guarantees and temporary-file hygiene helpers."""

from __future__ import annotations

import shutil
import tempfile
import time
from pathlib import Path

LOCAL_ONLY = True
TELEMETRY_ENABLED = False
TEMP_PREFIX = "konverta-preview-"


def stale_temp_dirs(max_age_seconds: int = 86400) -> list[Path]:
    """Return stale Konverta preview directories from the system temp folder."""
    cutoff = time.time() - max_age_seconds
    found: list[Path] = []
    for path in Path(tempfile.gettempdir()).glob(f"{TEMP_PREFIX}*"):
        if path.is_dir() and path.stat().st_mtime < cutoff:
            found.append(path)
    return found


def cleanup_stale_temp_dirs(max_age_seconds: int = 86400) -> int:
    """Remove stale preview directories and return the number removed."""
    removed = 0
    for path in stale_temp_dirs(max_age_seconds):
        shutil.rmtree(path, ignore_errors=True)
        if not path.exists():
            removed += 1
    return removed
