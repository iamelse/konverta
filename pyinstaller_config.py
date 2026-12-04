"""Shared PyInstaller resource configuration for Konverta builds."""

from __future__ import annotations

from pathlib import Path

import pillow_heif
from PyInstaller.utils.hooks import collect_all

NATIVE_LIB_PATTERNS = (
    "libheif-*.dll",
    "libde265-*.dll",
    "libx265-*.dll",
    "libstdc++-6-*.dll",
    "libgcc_s_seh-1-*.dll",
    "libwinpthread-1-*.dll",
)

EXCLUDED_MODULES = (
    "pyvips",
    "exiftool",
    "tkinter",
    "pytest",
    "PySide6.QtWebEngineCore",
    "PySide6.QtWebEngineWidgets",
    "PySide6.QtWebChannel",
    "PySide6.QtWebSockets",
    "PySide6.QtPdf",
    "PySide6.QtPdfWidgets",
    "PySide6.QtQml",
    "PySide6.QtQuick",
    "PySide6.QtQuick3D",
    "PySide6.QtCharts",
    "PySide6.QtDataVisualization",
    "PySide6.QtMultimedia",
    "PySide6.QtMultimediaWidgets",
    "PySide6.QtSql",
    "PySide6.QtTest",
    "PySide6.QtDesigner",
    "PySide6.QtUiTools",
    "PySide6.QtHelp",
    "PySide6.QtSerialPort",
    "PySide6.QtBluetooth",
    "PySide6.QtNfc",
    "PySide6.QtPositioning",
    "PySide6.QtSensors",
)


def _unique(items):
    """Drop duplicate resources while preserving their first occurrence."""
    seen = set()
    result = []
    for item in items:
        key = item if isinstance(item, str) else (Path(item[0]).name, item[1])
        if key in seen:
            continue
        seen.add(key)
        result.append(item)
    return result


def resource_config(root: Path) -> tuple[list, list, list[str], list[str]]:
    """Return datas, binaries, hidden imports and exclusions for a build."""
    site_packages = Path(pillow_heif.__file__).resolve().parent.parent
    rawpy_datas, rawpy_binaries, rawpy_hiddenimports = collect_all("rawpy")

    heif_binaries = [(str(path), ".") for path in sorted(site_packages.glob("_pillow_heif*.pyd"))]
    for pattern in NATIVE_LIB_PATTERNS:
        heif_binaries.extend((str(path), ".") for path in sorted(site_packages.glob(pattern)))

    datas = _unique(
        rawpy_datas
        + [
            (str(root / "assets" / "fonts"), "assets/fonts"),
            (str(root / "assets" / "icons"), "assets/icons"),
            (str(root / "app" / "ui" / "themes"), "app/ui/themes"),
            (str(root / "THIRD_PARTY_NOTICES.md"), "."),
            (str(root / "LICENSE"), "."),
        ]
    )
    binaries = _unique(rawpy_binaries + heif_binaries)
    hiddenimports = _unique(rawpy_hiddenimports + ["_pillow_heif", "pillow_heif", "PIL._avif", "PySide6.QtSvg"])
    return datas, binaries, hiddenimports, list(EXCLUDED_MODULES)
