"""Tests for lazy queue thumbnail generation."""

from __future__ import annotations

from pathlib import Path

from app.services.import_service import probe_path
from app.services.preview_service import generate_thumbnail
from app.ui.widgets.file_table import QueueItemCard
from app.workers.preview_worker import ThumbnailOutcome, ThumbnailWorker


def test_import_defers_thumbnail_generation(tmp_path: Path, make_image: object) -> None:
    """Probing a file does not decode or write a thumbnail eagerly."""
    source: Path = make_image("deferred.png")

    result = probe_path(source, set(), tmp_path)

    assert result.file is not None
    assert result.file.thumbnail is None
    assert not (tmp_path / "thumbs").exists()


def test_thumbnail_worker_generates_cached_thumbnail(
    tmp_path: Path,
    make_image: object,
    recorder: object,
) -> None:
    """The lazy worker produces a usable thumbnail path."""
    source: Path = make_image("worker.png", (80, 60))
    worker = ThumbnailWorker(source, tmp_path, 7)
    worker.signals.completed.connect(recorder)

    worker.run()

    assert len(recorder.calls) == 1  # type: ignore[attr-defined]
    outcome = recorder.calls[0][0]  # type: ignore[attr-defined]
    assert isinstance(outcome, ThumbnailOutcome)
    assert outcome.ok
    assert outcome.path is not None and outcome.path.is_file()


def test_queue_card_replaces_loading_placeholder(
    qapp: object,
    tmp_path: Path,
    make_image: object,
    make_queue_file: object,
) -> None:
    """A generated thumbnail replaces the card's loading placeholder."""
    del qapp
    source: Path = make_image("card.png", (80, 60))
    card = QueueItemCard(make_queue_file(source))
    assert card._thumbnail_widget.objectName() == "QueueThumbLoading"

    thumbnail = generate_thumbnail(source, tmp_path)
    assert thumbnail is not None
    card.set_thumbnail(thumbnail)

    assert card._thumbnail_widget.objectName() == "QueueThumb"
