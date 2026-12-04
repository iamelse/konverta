"""Application entry point for the Konverta desktop UI."""

from __future__ import annotations

import os
import sys
from importlib.util import find_spec
from pathlib import Path
from typing import TYPE_CHECKING

if TYPE_CHECKING:
    from PySide6.QtWidgets import QApplication

    from app.core.config import AppSettings

PROJECT_ROOT = Path(__file__).resolve().parent


def _venv_python() -> Path:
    """Return the local virtual environment interpreter for this platform."""
    if os.name == "nt":
        return PROJECT_ROOT / ".venv" / "Scripts" / "python.exe"
    return PROJECT_ROOT / ".venv" / "bin" / "python"


def _ensure_interpreter() -> None:
    """Re-exec into the bundled virtual environment when dependencies live there."""
    if getattr(sys, "frozen", False) or find_spec("PySide6") is not None:
        return

    venv_python = _venv_python()
    install_command = (
        ".venv\\Scripts\\pip install -r requirements.txt"
        if os.name == "nt"
        else ".venv/bin/pip install -r requirements.txt"
    )
    if not venv_python.is_file():
        raise SystemExit(
            f"PySide6 is missing. Set up the local environment first:\n  python -m venv .venv\n  {install_command}"
        )

    if Path(sys.executable).resolve() == venv_python.resolve():
        raise SystemExit(f"PySide6 is missing in the local environment. Run:\n  {install_command}")

    os.execv(str(venv_python), [str(venv_python), *sys.argv])


def apply_configured_theme(app: QApplication, settings: AppSettings) -> None:
    """Apply the configured theme after resolving ``system`` to dark or light."""
    from app.ui.theme import apply_theme

    apply_theme(app, settings.resolved_theme())


def main() -> int:
    """Create the Qt application, apply theme and fonts, and show the window."""
    _ensure_interpreter()

    if os.name == "nt":
        windows_dir = os.environ.get("WINDIR", r"C:\Windows")
        os.environ.setdefault("QT_QPA_FONTDIR", str(Path(windows_dir) / "Fonts"))

    from PySide6.QtCore import QThreadPool
    from PySide6.QtWidgets import QApplication

    from app.core.config import AppSettings
    from app.core.constants import APP_NAME, ORG_NAME
    from app.ui.icons import app_icon
    from app.ui.main_window import MainWindow
    from app.ui.theme import configure_application_font, load_fonts

    QThreadPool.globalInstance().setMaxThreadCount(max(1, min(4, os.cpu_count() or 1)))

    app = QApplication(sys.argv)
    app.setApplicationName(APP_NAME)
    app.setOrganizationName(ORG_NAME)
    app.setApplicationDisplayName(APP_NAME)

    load_fonts()
    configure_application_font(app)
    app.setWindowIcon(app_icon())

    settings = AppSettings()
    apply_configured_theme(app, settings)

    window = MainWindow(settings)
    window.show()
    return app.exec()


if __name__ == "__main__":
    raise SystemExit(main())
