"""Format conversion uses the same validated pipeline as compression."""

from __future__ import annotations

from app.services.compression_service import CompressionService, ProcessResult

__all__ = ["CompressionService", "ConversionService", "ProcessResult"]


class ConversionService(CompressionService):
    """Alias of :class:`CompressionService` for conversion-oriented call sites."""
