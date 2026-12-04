"""Application service for compression, conversion, and resizing exports."""

from __future__ import annotations

from collections.abc import Callable
from dataclasses import dataclass, replace
from pathlib import Path

from app.core.cancellation import CancelledError
from app.core.processing import ProcessingOptions
from app.engines.pillow_engine import available_formats, process


@dataclass(slots=True)
class ProcessResult:
    """Outcome of processing one source image."""

    source: Path
    output: Path | None
    output_bytes: int
    width: int
    height: int
    error: str = ""
    message: str = ""

    @property
    def ok(self) -> bool:
        """Return ``True`` when a valid output file was produced."""
        return self.output is not None and not self.error


class CompressionService:
    """Process source files with a fixed, validated configuration."""

    def __init__(self, options: ProcessingOptions) -> None:
        options.validate()
        available = available_formats()
        if not available.get(options.fmt, False):
            raise ValueError(f"No encoder is available for {options.fmt}")
        self._options = options

    @property
    def options(self) -> ProcessingOptions:
        """Return the configuration used by this service."""
        return self._options

    def process(
        self,
        source: Path,
        rotation: int = 0,
        cancellation: Callable[[], None] | None = None,
    ) -> ProcessResult:
        """Process ``source`` with an optional rotation and cancellation checkpoint."""
        if cancellation is not None:
            cancellation()
        if not source.is_file():
            return ProcessResult(source, None, 0, 0, 0, "Source file is missing", "Missing file")
        options = replace(self._options, rotation=rotation) if rotation else self._options
        try:
            if cancellation is not None:
                cancellation()
            destination = options.output_path(source)
            output_bytes, width, height = process(source, destination, options, cancellation)
        except CancelledError:
            raise
        except Exception as error:
            message = f"{type(error).__name__}: {error}"
            return ProcessResult(source, None, 0, 0, 0, message, f"Failed: {source.name}")
        return ProcessResult(
            source,
            destination,
            output_bytes,
            width,
            height,
            message=f"Exported {source.name}",
        )
