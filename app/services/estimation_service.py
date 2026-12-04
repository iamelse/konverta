"""Centralized size estimation for Konverta queue and toolbar displays."""

from __future__ import annotations

from dataclasses import dataclass
from typing import TYPE_CHECKING

from app.core.processing import ProcessingOptions, rotated_size
from app.core.transform import output_size

if TYPE_CHECKING:
    from app.ui.widgets.file_table import QueueFile

_BYTES_PER_MB = 1024 * 1024
_TIFF_FACTORS = {"none": 0.7, "deflate": 0.38, "lzw": 0.42, "packbits": 0.5}
_SOURCE_FACTORS = {
    "JPEG": 0.85,
    "JPG": 0.85,
    "PNG": 1.25,
    "WEBP": 0.80,
    "AVIF": 0.70,
    "HEIC": 0.70,
    "TIFF": 1.50,
    "BMP": 1.80,
    "ARW": 3.00,
    "CR2": 3.00,
    "NEF": 3.00,
    "RAF": 3.00,
}


@dataclass(slots=True)
class SizeEstimate:
    """A displayed output size and whether it is an actual exported size."""

    mb: float
    is_actual: bool = False

    @property
    def label(self) -> str:
        """Return the label used by queue cards."""
        return "output" if self.is_actual else "estimated"


class EstimationService:
    """Estimate exported size using one shared heuristic for all UI components."""

    def estimate_file(self, file: QueueFile, options: ProcessingOptions) -> SizeEstimate:
        """Return an actual output size when known, otherwise a heuristic estimate."""
        if file.output_bytes is not None:
            return SizeEstimate(file.output_bytes / _BYTES_PER_MB, True)
        return SizeEstimate(
            self.estimate(
                file.original_mb,
                file.ext,
                options,
                width=file.width,
                height=file.height,
            )
        )

    def estimate(
        self,
        original_mb: float,
        source_format: str,
        options: ProcessingOptions,
        width: int = 0,
        height: int = 0,
    ) -> float:
        """Estimate output megabytes for one source file and processing configuration."""
        factor = self._target_factor(options)
        source_factor = _SOURCE_FACTORS.get(source_format.upper(), 1.0)
        pixel_factor = self._pixel_factor(width, height, options)
        return max(0.02, original_mb * source_factor * factor * pixel_factor)

    def estimate_simple(self, original_mb: float, fmt: str, quality: int) -> float:
        """Estimate size from a format and quality without dimension information."""
        options = ProcessingOptions(fmt=fmt, quality=quality)
        return max(0.18, original_mb * self._target_factor(options))

    def estimate_legacy(self, original_mb: float, options: ProcessingOptions) -> float:
        """Estimate size from options without dimension information."""
        return self.estimate(original_mb, "", options)

    def _target_factor(self, options: ProcessingOptions) -> float:
        if options.fmt == "PNG":
            return 0.45 - (options.png_effort - 1) * 0.012
        if options.fmt == "TIFF":
            return _TIFF_FACTORS.get(options.tiff_compression, 0.38)
        if options.fmt == "BMP":
            return 0.35
        return (options.quality / 100) * 0.14

    def _pixel_factor(self, width: int, height: int, options: ProcessingOptions) -> float:
        if width < 1 or height < 1:
            return 1.0
        rotated_width, rotated_height = rotated_size(width, height, options.rotation)
        target_width, target_height = output_size(
            (width, height),
            rotation=options.rotation,
            resize=options.resize,
        )
        return (target_width * target_height) / (rotated_width * rotated_height)
