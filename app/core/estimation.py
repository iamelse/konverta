"""Compatibility helpers backed by the shared estimation service."""

from __future__ import annotations

from app.core.processing import ProcessingOptions
from app.services.estimation_service import EstimationService

LOSSLESS_FORMATS = frozenset({"PNG", "TIFF", "BMP"})

_SERVICE = EstimationService()


def estimate_size_mb(original_mb: float, fmt: str, quality: int) -> float:
    """Estimate compressed size from a format and quality."""
    if original_mb < 0:
        raise ValueError(f"original_mb must be non-negative, got {original_mb}")
    if not 1 <= quality <= 100:
        raise ValueError(f"quality must be 1-100, got {quality}")
    return _SERVICE.estimate_simple(original_mb, fmt, quality)


def estimate_with_options(original_mb: float, options: ProcessingOptions) -> float:
    """Estimate output size using the full processing configuration."""
    return _SERVICE.estimate_legacy(original_mb, options)


def savings_percent(original_mb: float, estimated_mb: float) -> float:
    """Return the percentage saved between two sizes, clamped at zero."""
    if original_mb <= 0:
        return 0.0
    return max(0.0, (1 - estimated_mb / original_mb) * 100)


def format_size(megabytes: float) -> str:
    """Format a size in megabytes as ``MB`` or ``KB`` for display."""
    if megabytes >= 1:
        return f"{megabytes:.2f} MB"
    return f"{megabytes * 1024:.0f} KB"
