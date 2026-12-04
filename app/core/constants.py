"""Static design tokens and application metadata for Konverta.

The colour palettes mirror ``docs/DESIGN.md`` and are the single source of truth
for custom-painted widgets. The Qt style sheets in ``app/ui/themes`` carry the
same values for the parts that QSS can style.
"""

from __future__ import annotations

import sys
from pathlib import Path

APP_NAME = "Konverta"
APP_VERSION = "1.0.0"
ORG_NAME = "Konverta"
WINDOW_TITLE = "Konverta — Local Image Compression"


def _resource_root() -> Path:
    """Return the directory containing bundled application resources."""
    bundle_dir = getattr(sys, "_MEIPASS", None)
    if bundle_dir:
        return Path(bundle_dir)
    return Path(__file__).resolve().parents[2]


PROJECT_ROOT = _resource_root()
ASSETS_DIR = PROJECT_ROOT / "assets"
FONTS_DIR = ASSETS_DIR / "fonts"
SAMPLES_DIR = ASSETS_DIR / "samples"
THEMES_DIR = PROJECT_ROOT / "app" / "ui" / "themes"

FONT_SANS = "Inter"
FONT_MONO = "JetBrains Mono"

ICONS_DIR = ASSETS_DIR / "icons"

FONT_FILES = (
    FONTS_DIR / "Inter-Variable.ttf",
    FONTS_DIR / "JetBrainsMono-Variable.ttf",
)

ICON_ASSETS: dict[str, str] = {
    "app_icon": "app-icon.svg",
    "photo_filter": "app-logo.svg",
    "shield_lock": "local-shield.svg",
    "dark_mode": "theme-dark.svg",
    "light_mode": "theme-light.svg",
    "minimize": "window-minimize.svg",
    "maximize": "window-maximize.svg",
    "restore": "window-restore.svg",
    "crop_square": "window-maximize.svg",
    "close": "close.svg",
    "add_photo_alternate": "add-image.svg",
    "create_new_folder": "add-folder.svg",
    "playlist_remove": "clear-queue.svg",
    "layers": "layers.svg",
    "drive_folder_upload": "folder-upload.svg",
    "check_circle": "success.svg",
    "broken_image": "error.svg",
    "remove": "zoom-out.svg",
    "add": "zoom-in.svg",
    "compare_arrows": "compare.svg",
    "folder": "output-folder.svg",
    "bolt": "compress.svg",
    "image": "add-image.svg",
    "tune": "settings.svg",
    "settings": "settings.svg",
    "history": "restart-alt.svg",
    "dashboard": "layers.svg",
    "swap_horiz": "compare.svg",
    "memory": "memory.svg",
    "speed": "compress.svg",
    "link": "aspect-lock.svg",
    "link_off": "link-off.svg",
    "search": "search.svg",
    "filter_alt": "settings.svg",
    "select_all": "select-all.svg",
    "delete": "delete.svg",
    "delete_sweep": "clear-queue.svg",
    "rotate_90_degrees_ccw": "rotate-ccw.svg",
    "rotate_90_degrees_cw": "rotate-cw.svg",
    "restart_alt": "restart-alt.svg",
}

SUPPORTED_FORMATS: tuple[str, ...] = (
    "WebP",
    "AVIF",
    "JPEG",
    "PNG",
    "TIFF",
    "HEIC",
    "BMP",
)

RAW_EXTENSIONS: frozenset[str] = frozenset({".arw", ".cr2", ".nef", ".raf", ".rw2", ".dng", ".orf"})

INPUT_EXTENSIONS: dict[str, str] = {
    ".jpg": "JPG",
    ".jpeg": "JPG",
    ".png": "PNG",
    ".webp": "WebP",
    ".avif": "AVIF",
    ".tif": "TIFF",
    ".tiff": "TIFF",
    ".bmp": "BMP",
    ".heic": "HEIC",
    ".heif": "HEIC",
    **{ext: ext.lstrip(".").upper() for ext in RAW_EXTENSIONS},
}

IMAGE_DIALOG_FILTER = "Images (" + " ".join(f"*{ext}" for ext in INPUT_EXTENSIONS) + ")"

MAX_IMPORT_FILE_MB = 2048
MAX_IMPORT_FILE_BYTES = MAX_IMPORT_FILE_MB * 1024 * 1024

SPACING: dict[str, int] = {
    "xs": 4,
    "tight": 6,
    "sm": 8,
    "md": 12,
    "lg": 16,
    "xl": 24,
    "panel": 16,
}

CONTROL_HEIGHT: dict[str, int] = {
    "segment": 28,
    "field": 30,
    "action": 36,
}

SETTINGS_LAYOUT: dict[str, int] = {
    "width": 760,
    "min_width": 720,
    "height": 560,
    "max_height": 620,
    "header_height": 56,
    "footer_height": 56,
    "sidebar_width": 184,
    "nav_item_height": 36,
    "content_margin": 24,
    "shadow": 12,
}

BUTTON_SIZES: dict[str, int] = {
    "compact": CONTROL_HEIGHT["segment"],
    "field": CONTROL_HEIGHT["field"],
    "action": CONTROL_HEIGHT["action"],
    "icon-sm": 28,
    "icon-md": 32,
}

BUTTON_MIN_WIDTH: dict[str, int] = {
    "dialog-cancel": 80,
    "primary-action": 112,
}

BUTTON_TONES: dict[str, str] = {
    "primary": "on-primary",
    "secondary": "default",
    "outline": "default",
    "ghost": "muted",
    "danger": "error",
    "disabled": "muted",
    "active": "primary",
}


RADIUS: dict[str, int] = {
    "sm": 4,
    "default": 6,
    "md": 8,
    "lg": 12,
    "full": 9999,
}

LIGHT_COLORS: dict[str, str] = {
    "success": "#15803D",
    "on-success": "#FFFFFF",
    "warning": "#B45309",
    "on-warning": "#FFFFFF",
    "primary": "#004AC6",
    "on-primary": "#FFFFFF",
    "primary-container": "#2563EB",
    "on-primary-container": "#EEEFFF",
    "secondary": "#495C95",
    "on-secondary": "#FFFFFF",
    "secondary-container": "#ACBFFF",
    "on-secondary-container": "#394C84",
    "tertiary": "#943700",
    "on-tertiary": "#FFFFFF",
    "tertiary-container": "#BC4800",
    "on-tertiary-container": "#FFEDE6",
    "error": "#BA1A1A",
    "on-error": "#FFFFFF",
    "error-solid": "#BA1A1A",
    "on-error-solid": "#FFFFFF",
    "error-container": "#FFDAD6",
    "on-error-container": "#93000A",
    "background": "#FAF8FF",
    "on-background": "#191B23",
    "surface": "#FAF8FF",
    "surface-dim": "#D9D9E5",
    "surface-bright": "#FAF8FF",
    "surface-container-lowest": "#FFFFFF",
    "surface-container-low": "#F3F3FE",
    "surface-container": "#EDEDF9",
    "surface-container-high": "#E7E7F3",
    "surface-container-highest": "#E1E2ED",
    "on-surface": "#191B23",
    "surface-variant": "#DFE1F4",
    "on-surface-variant": "#434655",
    "outline": "#737686",
    "outline-variant": "#C3C6D7",
    "inverse-surface": "#2E3039",
    "inverse-on-surface": "#F0F0FB",
    "inverse-primary": "#B4C5FF",
}

DARK_COLORS: dict[str, str] = {
    "success": "#15803D",
    "on-success": "#FFFFFF",
    "warning": "#B45309",
    "on-warning": "#FFFFFF",
    "primary": "#B4C5FF",
    "on-primary": "#002A78",
    "primary-container": "#2563EB",
    "on-primary-container": "#EEEFFF",
    "secondary": "#B4C5FF",
    "on-secondary": "#182D63",
    "secondary-container": "#33467E",
    "on-secondary-container": "#A4B6F5",
    "tertiary": "#FFB596",
    "on-tertiary": "#581E00",
    "tertiary-container": "#BC4800",
    "on-tertiary-container": "#FFEDE6",
    "error": "#FFB4AB",
    "on-error": "#690005",
    "error-solid": "#BA1A1A",
    "on-error-solid": "#FFFFFF",
    "error-container": "#93000A",
    "on-error-container": "#FFDAD6",
    "background": "#11131B",
    "on-background": "#E1E2ED",
    "surface": "#11131B",
    "surface-dim": "#11131B",
    "surface-bright": "#373942",
    "surface-container-lowest": "#0C0E16",
    "surface-container-low": "#191B23",
    "surface-container": "#1D1F27",
    "surface-container-high": "#282A32",
    "surface-container-highest": "#32343D",
    "on-surface": "#E1E2ED",
    "surface-variant": "#434655",
    "on-surface-variant": "#C3C6D7",
    "outline": "#8D90A0",
    "outline-variant": "#434655",
    "inverse-surface": "#E1E2ED",
    "inverse-on-surface": "#2E3039",
    "inverse-primary": "#0053DB",
}


def palette(theme: str) -> dict[str, str]:
    """Return the colour palette for ``theme`` (``"dark"`` or ``"light"``)."""
    return DARK_COLORS if theme == "dark" else LIGHT_COLORS
