"""Runtime smoke checks for a built Konverta bundle."""

from __future__ import annotations

import tempfile
from pathlib import Path

import rawpy

from app.core.constants import ASSETS_DIR, FONT_FILES, ICONS_DIR, THEMES_DIR
from app.core.processing import ProcessingOptions
from app.engines.pillow_engine import available_formats, decode, encode, ensure_plugins

FORMATS = ("JPEG", "PNG", "WebP", "AVIF", "HEIC")


def check(condition: bool, message: str) -> None:
    """Print a passing check or fail the smoke test."""
    if not condition:
        raise AssertionError(message)
    print(f"OK: {message}")


def main() -> int:
    """Verify bundled resources, codecs, and the native RAW decoder."""
    check(ASSETS_DIR.is_dir(), "bundled assets directory")
    check((ICONS_DIR / "app-icon.svg").is_file(), "bundled SVG icons")
    check(all(path.is_file() for path in FONT_FILES), "bundled fonts")
    check((THEMES_DIR / "dark.qss").is_file(), "bundled dark theme")

    ensure_plugins()
    formats = available_formats()
    for name in FORMATS:
        check(formats.get(name, False), f"{name} encoder available")

    source = ASSETS_DIR / "samples" / "alpine_lake.jpg"
    check(source.is_file(), "bundled sample image")
    image = decode(source)
    check(image.width > 0 and image.height > 0, "JPEG decode")

    with tempfile.TemporaryDirectory() as directory:
        for name in FORMATS:
            destination = Path(directory) / f"roundtrip{ProcessingOptions(fmt=name).extension}"
            encode(image, destination, ProcessingOptions(fmt=name))
            check(destination.is_file() and destination.stat().st_size > 0, f"{name} encode")
            check(decode(destination).width == image.width, f"{name} decode")

    try:
        rawpy.imread(str(source))
    except Exception:
        check(True, "LibRaw native decoder responds")
    else:
        raise AssertionError("LibRaw unexpectedly decoded a JPEG file")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
