"""Filesystem probing helpers used when importing images into the queue."""

from __future__ import annotations

import contextlib
import os
from collections.abc import Iterable
from dataclasses import dataclass
from pathlib import Path

from PIL import Image, ImageOps, UnidentifiedImageError

from app.core.constants import INPUT_EXTENSIONS, MAX_IMPORT_FILE_BYTES, MAX_IMPORT_FILE_MB, RAW_EXTENSIONS
from app.engines.raw_engine import RawDecodeError, raw_dimensions
from app.ui.widgets.file_table import QueueFile

_BYTES_PER_MB = 1024 * 1024
_plugins_registered = False
_EXPECTED_PIL_FORMATS: dict[str, frozenset[str]] = {
    "JPG": frozenset({"JPEG"}),
    "PNG": frozenset({"PNG"}),
    "WebP": frozenset({"WEBP"}),
    "AVIF": frozenset({"AVIF"}),
    "TIFF": frozenset({"TIFF"}),
    "BMP": frozenset({"BMP"}),
    "HEIC": frozenset({"HEIF", "HEIC"}),
}

IMPORT_REASON_IMPORTED = "imported"
IMPORT_REASON_UNSUPPORTED = "unsupported"
IMPORT_REASON_CORRUPTED = "corrupted"
IMPORT_REASON_DUPLICATE = "duplicate"
IMPORT_REASON_OVERSIZED = "oversized"
IMPORT_REASON_INACCESSIBLE = "inaccessible"


@dataclass(slots=True)
class ProbeResult:
    """Outcome of probing one imported path."""

    file: QueueFile | None
    message: str
    skipped: bool = False
    reason: str = IMPORT_REASON_IMPORTED


@dataclass(slots=True)
class ImportSummary:
    """Categorized counts for one completed import batch."""

    imported: int = 0
    unsupported: int = 0
    corrupted: int = 0
    duplicate: int = 0
    oversized: int = 0
    inaccessible: int = 0

    def add(self, reason: str) -> None:
        """Increment the bucket matching ``reason``."""
        if reason == IMPORT_REASON_IMPORTED:
            self.imported += 1
        elif reason == IMPORT_REASON_UNSUPPORTED:
            self.unsupported += 1
        elif reason == IMPORT_REASON_CORRUPTED:
            self.corrupted += 1
        elif reason == IMPORT_REASON_DUPLICATE:
            self.duplicate += 1
        elif reason == IMPORT_REASON_OVERSIZED:
            self.oversized += 1
        elif reason == IMPORT_REASON_INACCESSIBLE:
            self.inaccessible += 1

    def text(self) -> str:
        """Return the single user-facing summary line."""
        parts = [
            f"Imported {self.imported}",
            f"unsupported {self.unsupported}",
            f"corrupted/unreadable {self.corrupted}",
            f"duplicates {self.duplicate}",
            f"oversized {self.oversized}",
        ]
        if self.inaccessible:
            parts.append(f"inaccessible folders {self.inaccessible}")
        return " · ".join(parts)


def expand_paths(paths: Iterable[str | Path]) -> list[Path]:
    """Expand directories to files and keep direct files for validation."""
    found: list[Path] = []
    for raw in paths:
        path = Path(raw).expanduser()
        if path.is_dir():
            with contextlib.suppress(OSError):
                found.extend(sorted(candidate for candidate in path.rglob("*") if candidate.is_file()))
        elif path.is_file():
            found.append(path)
    return found


def inaccessible_roots(paths: Iterable[str | Path]) -> list[Path]:
    """Return roots that are missing, unreadable, or not regular files/directories."""
    inaccessible: list[Path] = []
    for raw in paths:
        path = Path(raw).expanduser()
        try:
            if path.is_dir():
                with os.scandir(path) as entries:
                    next(entries, None)
            elif not path.is_file():
                inaccessible.append(path)
        except OSError:
            inaccessible.append(path)
    return inaccessible


def probe_path(path: Path, seen: set[str], preview_dir: Path | None = None) -> ProbeResult:
    """Probe ``path`` and return a queue entry or a categorized validation result."""
    key = str(path.resolve()).casefold()
    if key in seen:
        return ProbeResult(None, f"Skipped duplicate: {path.name}", skipped=True, reason=IMPORT_REASON_DUPLICATE)
    seen.add(key)

    suffix = path.suffix.lower()
    if suffix not in INPUT_EXTENSIONS:
        return ProbeResult(None, f"Unsupported file: {path.name}", reason=IMPORT_REASON_UNSUPPORTED)

    try:
        size = path.stat().st_size
    except OSError as error:
        return ProbeResult(
            None,
            f"Unreadable file: {path.name} ({error})",
            reason=IMPORT_REASON_CORRUPTED,
        )
    if size > MAX_IMPORT_FILE_BYTES:
        size_mb = size / _BYTES_PER_MB
        return ProbeResult(
            None,
            f"Oversized file: {path.name} ({size_mb:.0f} MB > {MAX_IMPORT_FILE_MB} MB)",
            reason=IMPORT_REASON_OVERSIZED,
        )
    original_mb = size / _BYTES_PER_MB

    if suffix in RAW_EXTENSIONS:
        return _probe_raw(path, original_mb, preview_dir)

    _ensure_optional_plugins()
    label = INPUT_EXTENSIONS[suffix]
    try:
        with Image.open(path) as image:
            actual_format = image.format or ""
            if not actual_format:
                return ProbeResult(None, f"Unreadable file: {path.name}", reason=IMPORT_REASON_CORRUPTED)
            if actual_format not in _EXPECTED_PIL_FORMATS[label]:
                return ProbeResult(
                    None,
                    f"Format mismatch: {path.name} ({actual_format} content in .{suffix.lstrip('.')} file)",
                    reason=IMPORT_REASON_UNSUPPORTED,
                )
            upright = ImageOps.exif_transpose(image)
            width, height = upright.size
    except (UnidentifiedImageError, OSError, SyntaxError, ValueError):
        return ProbeResult(None, f"Unreadable file: {path.name}", reason=IMPORT_REASON_CORRUPTED)

    del preview_dir
    entry = QueueFile(
        name=path.name,
        ext=label,
        dims=f"{width} × {height} px",
        width=width,
        height=height,
        original_mb=original_mb,
        thumbnail=None,
        status="queued",
        source=path,
    )
    return ProbeResult(entry, f"Imported {path.name}")


def _ensure_optional_plugins() -> None:
    global _plugins_registered
    if _plugins_registered:
        return
    try:
        import pillow_heif
    except ImportError:
        pass
    else:
        pillow_heif.register_heif_opener()
    _plugins_registered = True


def _probe_raw(path: Path, original_mb: float, preview_dir: Path | None) -> ProbeResult:
    del preview_dir
    try:
        width, height = raw_dimensions(path)
    except RawDecodeError as error:
        return ProbeResult(
            None,
            f"Unsupported RAW file {path.name}: {error}",
            reason=IMPORT_REASON_CORRUPTED,
        )

    entry = QueueFile(
        name=path.name,
        ext=INPUT_EXTENSIONS[path.suffix.lower()],
        dims=f"{width} × {height} px",
        width=width,
        height=height,
        original_mb=original_mb,
        thumbnail=None,
        status="queued",
        source=path,
        is_raw=True,
    )
    return ProbeResult(entry, f"Imported RAW file {path.name}")
