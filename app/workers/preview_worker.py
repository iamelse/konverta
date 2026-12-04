"""Background worker that renders processed previews without blocking the UI."""

from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path

from PySide6.QtCore import QRunnable

from app.core.processing import ProcessingOptions
from app.services.preview_service import (
    DEFAULT_PREVIEW_SIZE,
    PreviewResult,
    generate_processed_preview,
    generate_thumbnail,
)
from app.workers.base import WorkerError, WorkerOutcome, WorkerSignals, worker_error
from app.workers.cancellation import CancelledError, CancelToken


@dataclass(slots=True)
class PreviewRequest:
    """Identity and processing configuration for one preview request."""

    source: Path
    identity: str
    token: int
    options: ProcessingOptions
    directory: Path
    thumbnail: Path | None = None
    maximum: tuple[int, int] = DEFAULT_PREVIEW_SIZE


@dataclass(slots=True)
class PreviewOutcome:
    """Result emitted for one preview request."""

    request: PreviewRequest
    path: Path | None = None
    width: int = 0
    height: int = 0
    error: str = ""
    cancelled: bool = False

    @property
    def source(self) -> Path:
        """Return the source associated with the request."""
        return self.request.source

    @property
    def token(self) -> int:
        """Return the request generation token."""
        return self.request.token

    @property
    def identity(self) -> str:
        """Return the selected-file identity at request time."""
        return self.request.identity

    @property
    def ok(self) -> bool:
        """Return whether a usable preview path was produced."""
        return self.path is not None and not self.error and not self.cancelled


class PreviewSignals(WorkerSignals):
    """Signals emitted by :class:`PreviewWorker`."""


class PreviewWorker(QRunnable):
    """Generate a processed preview for one source file."""

    def __init__(
        self,
        source: Path,
        options: ProcessingOptions,
        directory: Path,
        token: int,
        identity: str = "",
        thumbnail: Path | None = None,
        maximum: tuple[int, int] = DEFAULT_PREVIEW_SIZE,
    ) -> None:
        super().__init__()
        self.setAutoDelete(False)
        self._cancel = CancelToken()
        self.request = PreviewRequest(
            source=source,
            identity=identity or str(source),
            token=token,
            options=options,
            directory=directory,
            thumbnail=thumbnail,
            maximum=maximum,
        )
        self.signals = PreviewSignals()

    @property
    def token(self) -> int:
        """Return the request token used to discard stale previews."""
        return self.request.token

    @property
    def identity(self) -> str:
        """Return the selected-file identity at request time."""
        return self.request.identity

    @property
    def cancelled(self) -> bool:
        """Return whether cancellation was requested."""
        return self._cancel.cancelled

    def cancel(self) -> None:
        """Request cooperative cancellation."""
        self._cancel.cancel()

    def run(self) -> None:
        """Render the preview and emit a predictable success/failure outcome."""
        outcome = PreviewOutcome(self.request)
        source_text = str(self.request.source)
        reported_error: WorkerError | None = None
        try:
            self._cancel.checkpoint()
            result: PreviewResult = generate_processed_preview(
                self.request.source,
                self.request.directory,
                self.request.options,
                self.request.thumbnail,
                self._cancel.checkpoint,
                self.request.maximum,
            )
            self._cancel.checkpoint()
            outcome.path = result.path
            outcome.width = result.width
            outcome.height = result.height
            if result.error or result.path is None:
                message = result.error or "no preview output was produced"
                outcome.error = message
                reported_error = WorkerError("preview", source_text, message)
                self.signals.error.emit(reported_error)
            else:
                self.signals.completed.emit(outcome)
        except CancelledError:
            outcome.cancelled = True
        except Exception as error:
            reported_error = worker_error("preview", error, source_text)
            outcome.error = reported_error.message
            self.signals.error.emit(reported_error)
        finally:
            final = WorkerOutcome("preview", outcome.ok, outcome.cancelled, reported_error, outcome)
            self.signals.finished.emit(final)


@dataclass(slots=True)
class ThumbnailRequest:
    """Identity and cache location for one lazily generated queue thumbnail."""

    source: Path
    directory: Path
    token: int


@dataclass(slots=True)
class ThumbnailOutcome:
    """Result emitted for one queue thumbnail request."""

    request: ThumbnailRequest
    path: Path | None = None
    error: str = ""
    cancelled: bool = False

    @property
    def source(self) -> Path:
        """Return the source associated with the request."""
        return self.request.source

    @property
    def token(self) -> int:
        """Return the request token used to discard stale results."""
        return self.request.token

    @property
    def ok(self) -> bool:
        """Return whether a usable thumbnail path was produced."""
        return self.path is not None and not self.error and not self.cancelled


class ThumbnailSignals(WorkerSignals):
    """Signals emitted by :class:`ThumbnailWorker`."""


class ThumbnailWorker(QRunnable):
    """Generate one queue thumbnail without blocking the UI."""

    def __init__(self, source: Path, directory: Path, token: int) -> None:
        super().__init__()
        self.setAutoDelete(False)
        self._cancel = CancelToken()
        self.request = ThumbnailRequest(source=source, directory=directory, token=token)
        self.signals = ThumbnailSignals()

    @property
    def token(self) -> int:
        """Return the request token used to discard stale thumbnails."""
        return self.request.token

    @property
    def cancelled(self) -> bool:
        """Return whether cancellation was requested."""
        return self._cancel.cancelled

    def cancel(self) -> None:
        """Request cooperative cancellation."""
        self._cancel.cancel()

    def run(self) -> None:
        """Generate the thumbnail and emit a predictable success/failure outcome."""
        outcome = ThumbnailOutcome(self.request)
        source_text = str(self.request.source)
        reported_error: WorkerError | None = None
        try:
            self._cancel.checkpoint()
            path = generate_thumbnail(self.request.source, self.request.directory)
            self._cancel.checkpoint()
            if path is None:
                outcome.error = "no thumbnail output was produced"
                reported_error = WorkerError("thumbnail", source_text, outcome.error)
                self.signals.error.emit(reported_error)
            else:
                outcome.path = path
                self.signals.completed.emit(outcome)
        except CancelledError:
            outcome.cancelled = True
        except Exception as error:
            reported_error = worker_error("thumbnail", error, source_text)
            outcome.error = reported_error.message
            self.signals.error.emit(reported_error)
        finally:
            final = WorkerOutcome("thumbnail", outcome.ok, outcome.cancelled, reported_error, outcome)
            self.signals.finished.emit(final)
