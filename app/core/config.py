"""Persisted application settings backed by ``QSettings``."""

from __future__ import annotations

from PySide6.QtCore import QSettings, Qt
from PySide6.QtGui import QGuiApplication

from app.core.constants import APP_NAME, ORG_NAME, SUPPORTED_FORMATS

DEFAULTS: dict[str, object] = {
    "general/remember_settings": True,
    "general/confirm_overwrite": False,
    "general/completion_notification": True,
    "appearance/theme": "dark",
    "appearance/density": "comfortable",
    "layout/queue_width": 280,
    "output/directory": "",
    "output/suffix": "",
    "compression/format": "WebP",
    "compression/quality": 82,
    "compression/preset": "Balanced",
    "compression/png_effort": 6,
    "compression/tiff_compression": "deflate",
    "resize/mode": "dimensions",
    "resize/width": 3840,
    "resize/height": 2560,
    "resize/scale_percent": 100,
    "resize/lock_aspect": True,
    "raw/white_balance": "camera",
    "raw/exposure": 0.0,
    "raw/color_space": "sRGB",
    "raw/bit_depth": 8,
    "processing/max_jobs": 4,
    "processing/temp_cleanup": "on_exit",
}


class AppSettings:
    """Typed accessor around :class:`QSettings` with sensible defaults."""

    def __init__(self) -> None:
        self._store = QSettings(ORG_NAME, APP_NAME)
        self._session: dict[str, object] = {}

    def value(self, key: str) -> object:
        """Return the stored value for ``key``, falling back to its default."""
        if key in self._session:
            return self._session[key]
        return self._store.value(key, DEFAULTS.get(key))

    def set_value(self, key: str, value: object) -> None:
        """Persist ``value`` under ``key`` unless settings memory is disabled."""
        if not key.startswith("general/") and not self.remember_settings:
            self._session[key] = value
            return
        self._session.pop(key, None)
        self._store.setValue(key, value)
        self._store.sync()

    def reset(self) -> None:
        """Clear all saved preferences and restore factory defaults locally."""
        self._session.clear()
        self._store.clear()
        for key, value in DEFAULTS.items():
            self._store.setValue(key, value)
        self._store.sync()

    @staticmethod
    def _as_bool(value: object) -> bool:
        return str(value).lower() in {"1", "true", "yes"}

    def _choice(self, key: str, allowed: set[str] | tuple[str, ...]) -> str:
        value = str(self.value(key))
        return value if value in allowed else str(DEFAULTS[key])

    def _bounded_int(self, key: str, low: int, high: int) -> int:
        try:
            value = int(self.value(key))  # type: ignore[arg-type]
        except (TypeError, ValueError):
            value = int(DEFAULTS[key])
        return max(low, min(high, value))

    @property
    def remember_settings(self) -> bool:
        """Return whether UI changes should be persisted between sessions."""
        return self._as_bool(self.value("general/remember_settings"))

    @remember_settings.setter
    def remember_settings(self, enabled: bool) -> None:
        self.set_value("general/remember_settings", enabled)

    @property
    def confirm_overwrite(self) -> bool:
        """Return whether exports should ask before replacing existing files."""
        return self._as_bool(self.value("general/confirm_overwrite"))

    @confirm_overwrite.setter
    def confirm_overwrite(self, enabled: bool) -> None:
        self.set_value("general/confirm_overwrite", enabled)

    @property
    def completion_notification(self) -> bool:
        """Return whether completed batches should show a notification."""
        return self._as_bool(self.value("general/completion_notification"))

    @completion_notification.setter
    def completion_notification(self, enabled: bool) -> None:
        self.set_value("general/completion_notification", enabled)

    @property
    def theme(self) -> str:
        """Return the configured theme mode (``dark``, ``light``, or ``system``)."""
        return self._choice("appearance/theme", {"dark", "light", "system"})

    @theme.setter
    def theme(self, name: str) -> None:
        if name not in {"dark", "light", "system"}:
            raise ValueError(f"Unknown theme: {name!r}")
        self.set_value("appearance/theme", name)

    def resolved_theme(self) -> str:
        """Resolve ``system`` to the current OS colour scheme."""
        if self.theme != "system":
            return self.theme
        scheme = QGuiApplication.styleHints().colorScheme()
        if scheme == Qt.ColorScheme.Light:
            return "light"
        return "dark"

    @property
    def density(self) -> str:
        """Return the configured UI density."""
        return self._choice("appearance/density", {"comfortable", "compact"})

    @density.setter
    def density(self, value: str) -> None:
        if value not in {"comfortable", "compact"}:
            raise ValueError(f"Unknown density: {value!r}")
        self.set_value("appearance/density", value)

    @property
    def queue_width(self) -> int:
        """Return the persisted width of the left queue pane."""
        return self._bounded_int("layout/queue_width", 240, 400)

    @queue_width.setter
    def queue_width(self, value: int) -> None:
        self.set_value("layout/queue_width", max(240, min(400, value)))

    @property
    def max_jobs(self) -> int:
        """Return the bounded concurrency limit for background jobs."""
        return self._bounded_int("processing/max_jobs", 1, 16)

    @max_jobs.setter
    def max_jobs(self, value: int) -> None:
        if not 1 <= value <= 16:
            raise ValueError(f"max jobs must be 1-16, got {value}")
        self.set_value("processing/max_jobs", value)

    @property
    def temp_cleanup(self) -> str:
        """Return when temporary preview files should be removed."""
        return self._choice("processing/temp_cleanup", {"on_exit", "on_launch"})

    @temp_cleanup.setter
    def temp_cleanup(self, value: str) -> None:
        if value not in {"on_exit", "on_launch"}:
            raise ValueError(f"Unknown temp cleanup policy: {value!r}")
        self.set_value("processing/temp_cleanup", value)

    @property
    def output_directory(self) -> str:
        """Return the configured output directory (may be empty)."""
        return str(self.value("output/directory") or "")

    @output_directory.setter
    def output_directory(self, path: str) -> None:
        self.set_value("output/directory", path)

    @property
    def filename_suffix(self) -> str:
        """Return the persisted suffix appended to exported filenames."""
        return str(self.value("output/suffix") or "")

    @filename_suffix.setter
    def filename_suffix(self, value: str) -> None:
        self.set_value("output/suffix", value)

    @property
    def quality(self) -> int:
        """Return the persisted compression quality (1-100)."""
        try:
            quality = int(self.value("compression/quality"))  # type: ignore[arg-type]
        except (TypeError, ValueError):
            return 82
        return max(1, min(100, quality))

    @quality.setter
    def quality(self, value: int) -> None:
        if not 1 <= value <= 100:
            raise ValueError(f"quality must be 1-100, got {value}")
        self.set_value("compression/quality", value)

    @property
    def output_format(self) -> str:
        """Return the persisted destination format, migrating stale values."""
        fmt = str(self.value("compression/format") or "WebP")
        return fmt if fmt in SUPPORTED_FORMATS else "WebP"

    @output_format.setter
    def output_format(self, fmt: str) -> None:
        if fmt not in SUPPORTED_FORMATS:
            raise ValueError(f"Unsupported output format: {fmt!r}")
        self.set_value("compression/format", fmt)

    @property
    def preset(self) -> str:
        """Return the persisted compression preset name."""
        return str(self.value("compression/preset") or "Balanced")

    @preset.setter
    def preset(self, name: str) -> None:
        self.set_value("compression/preset", name)

    @property
    def png_effort(self) -> int:
        """Return the persisted PNG compression effort (1-9)."""
        try:
            effort = int(self.value("compression/png_effort"))  # type: ignore[arg-type]
        except (TypeError, ValueError):
            return 6
        return max(1, min(9, effort))

    @png_effort.setter
    def png_effort(self, value: int) -> None:
        if not 1 <= value <= 9:
            raise ValueError(f"PNG effort must be 1-9, got {value}")
        self.set_value("compression/png_effort", value)

    @property
    def tiff_compression(self) -> str:
        """Return the persisted TIFF compression mode."""
        return str(self.value("compression/tiff_compression") or "deflate")

    @tiff_compression.setter
    def tiff_compression(self, value: str) -> None:
        self.set_value("compression/tiff_compression", value)
