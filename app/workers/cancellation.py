"""Backward-compatible imports for cooperative cancellation primitives."""

from __future__ import annotations

from app.core.cancellation import CancelledError, CancelToken

__all__ = ["CancelToken", "CancelledError"]
