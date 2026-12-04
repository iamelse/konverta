"""Tests for RAW dimension probing and decoded orientation consistency."""

from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path

import numpy as np
import pytest

import app.engines.raw_engine as raw_engine_module
from app.engines.raw_engine import RawDecodeError, decode_raw, raw_dimensions


@dataclass(slots=True)
class FakeSizes:
    """RAW metadata with distinct sensor and displayed dimensions."""

    flip: int = 6
    raw_width: int = 6000
    raw_height: int = 4000
    width: int = 5600
    height: int = 3700
    iwidth: int = 5600
    iheight: int = 3700


class FakeRaw:
    """Minimal rawpy context-manager stand-in."""

    def __init__(self, sizes: FakeSizes) -> None:
        self.sizes = sizes

    def __enter__(self) -> FakeRaw:
        return self

    def __exit__(self, *args: object) -> bool:
        return False


@pytest.mark.parametrize(
    ("flip", "expected"),
    [
        (6, (3700, 5600)),
        (5, (3700, 5600)),
        (3, (5600, 3700)),
        (0, (5600, 3700)),
    ],
)
def test_raw_dimensions_follow_orientation_not_sensor_size(monkeypatch: object, flip: int, expected: tuple[int, int]) -> None:
    """Reported dimensions match the upright postprocessed image."""
    monkeypatch.setattr(raw_engine_module.rawpy, "imread", lambda path: FakeRaw(FakeSizes(flip=flip)))

    assert raw_dimensions(Path("sample.arw")) == expected


def test_decoded_raw_size_matches_reported_dimensions(monkeypatch: object) -> None:
    """Full RAW decode uses the same orientation-corrected dimensions as probing."""
    monkeypatch.setattr(raw_engine_module.rawpy, "imread", lambda path: FakeRaw(FakeSizes(flip=6)))
    monkeypatch.setattr(
        raw_engine_module,
        "_postprocess",
        lambda path, settings: np.zeros((5600, 3700, 3), dtype=np.uint8),
    )
    path = Path("sample.arw")

    assert decode_raw(path).size == raw_dimensions(path)


def test_raw_dimensions_reject_invalid_metadata(monkeypatch: object) -> None:
    """Invalid size metadata fails explicitly instead of using sensor margins."""
    sizes = FakeSizes()
    sizes.iwidth = 0
    sizes.iheight = 0
    sizes.width = 0
    sizes.height = 0
    monkeypatch.setattr(raw_engine_module.rawpy, "imread", lambda path: FakeRaw(sizes))

    with pytest.raises(RawDecodeError, match="invalid dimensions"):
        raw_dimensions(Path("sample.arw"))
