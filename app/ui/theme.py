"""Font loading, application font configuration, and theme application."""

from __future__ import annotations

from PySide6.QtGui import QFont, QFontDatabase
from PySide6.QtWidgets import QApplication

from app.core.constants import FONT_FILES, FONT_MONO, FONT_SANS, THEMES_DIR


def load_fonts() -> set[str]:
    """Register the bundled fonts with Qt and return the loaded family names.

    Missing font files are skipped so the application still starts with the
    platform fallback fonts.
    """
    families: set[str] = set()
    for path in FONT_FILES:
        if not path.exists():
            continue
        font_id = QFontDatabase.addApplicationFont(str(path))
        if font_id != -1:
            families.update(QFontDatabase.applicationFontFamilies(font_id))
    return families


def configure_application_font(app: QApplication) -> None:
    """Set the default application font."""
    font = QFont()
    font.setFamily(FONT_SANS)
    font.setPixelSize(13)
    app.setFont(font)


def mono_font(pixel_size: int = 11, weight: int = 500) -> QFont:
    """Return a JetBrains Mono font for numeric readouts."""
    font = QFont()
    font.setFamily(FONT_MONO)
    font.setPixelSize(pixel_size)
    font.setWeight(QFont.Weight(weight))
    return font


def apply_theme(app: QApplication, name: str) -> None:
    """Load ``app/ui/themes/<name>.qss`` and apply it to ``app``.

    Raises:
        ValueError: If ``name`` is not ``"dark"`` or ``"light"``.
        FileNotFoundError: If the style sheet file is missing.
    """
    if name not in {"dark", "light"}:
        raise ValueError(f"Unknown theme: {name!r}")
    path = THEMES_DIR / f"{name}.qss"
    if not path.exists():
        raise FileNotFoundError(f"Theme style sheet not found: {path}")
    app.setProperty("konvertaTheme", name)
    app.setStyleSheet(path.read_text(encoding="utf-8"))
