"""Generate the Windows application icon from the SVG source."""

from __future__ import annotations

from io import BytesIO
from pathlib import Path

from PIL import Image
from PySide6.QtCore import QBuffer, QByteArray, QIODevice, QRectF
from PySide6.QtGui import QImage, QPainter
from PySide6.QtSvg import QSvgRenderer

ROOT = Path(__file__).resolve().parents[1]
SOURCE = ROOT / "assets" / "icons" / "app-icon.svg"
DESTINATION = ROOT / "assets" / "icon.ico"
SIZES = (16, 24, 32, 48, 64, 128, 256)


def render_png(renderer: QSvgRenderer, size: int) -> bytes:
    """Render the SVG at ``size`` pixels and return PNG bytes."""
    image = QImage(size, size, QImage.Format.Format_ARGB32)
    image.fill(0)
    painter = QPainter(image)
    renderer.render(painter, QRectF(0, 0, size, size))
    painter.end()
    buffer = QBuffer()
    buffer.open(QIODevice.OpenModeFlag.WriteOnly)
    image.save(buffer, "PNG")
    buffer.close()
    return bytes(buffer.data())


def main() -> int:
    """Write a multi-resolution ``.ico`` file used for the packaged executable."""
    renderer = QSvgRenderer(QByteArray(SOURCE.read_bytes()))
    if not renderer.isValid():
        raise SystemExit(f"Cannot render SVG icon: {SOURCE}")
    with BytesIO(render_png(renderer, max(SIZES))) as stream:
        source = Image.open(stream).convert("RGBA")
        source.save(DESTINATION, format="ICO", sizes=[(size, size) for size in SIZES])
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
