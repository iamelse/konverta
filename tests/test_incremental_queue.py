"""Tests for incremental queue card updates."""

from __future__ import annotations

from app.ui.widgets.file_table import QueueFile
from app.ui.widgets.sidebar import BatchQueuePanel


def make_file(name: str) -> QueueFile:
    """Build a simple queue entry for sidebar tests."""
    return QueueFile(
        name=name,
        ext="PNG",
        dims="32 × 24 px",
        width=32,
        height=24,
        original_mb=1.0,
        thumbnail=None,
    )


def test_add_files_reuses_existing_cards(qapp: object) -> None:
    """Adding files appends cards without rebuilding existing widgets."""
    del qapp
    panel = BatchQueuePanel()
    first = make_file("first.png")
    second = make_file("second.png")
    panel.add_files([first])

    card_before = panel._cards[first]

    panel.add_files([second])

    assert panel._cards[first] is card_before
    assert panel._cards[second] is not card_before
    assert len(panel._cards) == 2


def test_status_change_updates_only_affected_card(qapp: object) -> None:
    """A status change refreshes one card and leaves other cards untouched."""
    del qapp
    panel = BatchQueuePanel()
    first = make_file("first.png")
    second = make_file("second.png")
    panel.add_files([first, second])

    untouched = panel._cards[second]._detail.text()
    first.status = "done"
    first.output_bytes = 1024 * 1024

    panel.update_files([first])

    assert "output" in panel._cards[first]._detail.text()
    assert panel._cards[second]._detail.text() == untouched


def test_filtering_hides_cards_without_recreating_them(qapp: object) -> None:
    """Search filters existing card visibility instead of rebuilding the list."""
    del qapp
    panel = BatchQueuePanel()
    first = make_file("alpha.png")
    second = make_file("beta.png")
    panel.add_files([first, second])

    card_before = panel._cards[second]

    panel._search.setText("alpha")

    assert panel._cards[second] is card_before
    assert panel._cards[second].isHidden()
    assert not panel._cards[first].isHidden()
