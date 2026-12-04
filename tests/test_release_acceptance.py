"""Release-acceptance coverage for formats, special cases, and batch exports."""

from __future__ import annotations

import hashlib
import shutil
import tracemalloc
from pathlib import Path

import pytest
from PIL import Image, ImageCms

from app.core.processing import ProcessingOptions
from app.engines.pillow_engine import available_formats, ensure_plugins
from app.services.compression_service import CompressionService
from app.services.import_service import (
    IMPORT_REASON_CORRUPTED,
    IMPORT_REASON_UNSUPPORTED,
    probe_path,
)
from app.workers.base import WorkerOutcome
from app.workers.processing_worker import ProcessingWorker

SOURCE_FORMATS = (
    ("JPEG", ".jpg"),
    ("PNG", ".png"),
    ("WebP", ".webp"),
    ("AVIF", ".avif"),
    ("TIFF", ".tiff"),
    ("BMP", ".bmp"),
    ("HEIF", ".heic"),
)
OUTPUT_FORMATS = ("JPEG", "PNG", "WebP", "AVIF", "TIFF", "BMP", "HEIC")


def _service(tmp_path: Path, fmt: str = "WebP") -> CompressionService:
    return CompressionService(ProcessingOptions(fmt=fmt, output_dir=str(tmp_path / "output")))


def _hash(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def _write(path: Path, fmt: str, size: tuple[int, int] = (64, 48), mode: str = "RGB") -> Path:
    color = (220, 30, 40) if mode == "RGB" else (220, 30, 40, 120)
    Image.new(mode, size, color).save(path, format=fmt)
    return path


@pytest.mark.parametrize(("fmt", "suffix"), SOURCE_FORMATS)
def test_standard_input_formats_export_correctly(tmp_path: Path, fmt: str, suffix: str) -> None:
    ensure_plugins()
    source = tmp_path / f"input{suffix}"
    try:
        _write(source, fmt)
    except (KeyError, OSError, ValueError):
        pytest.skip(f"Pillow cannot encode {fmt} input in this environment")

    result = _service(tmp_path, "PNG").process(source)

    assert result.ok, result.error
    with Image.open(result.output) as output:
        assert output.size == (64, 48)


@pytest.mark.parametrize("fmt", OUTPUT_FORMATS)
def test_declared_output_formats_round_trip(tmp_path: Path, fmt: str) -> None:
    formats = available_formats()
    if not formats.get(fmt, False):
        pytest.skip(f"{fmt} encoder is unavailable")

    source = _write(tmp_path / "input.png", "PNG")
    result = _service(tmp_path, fmt).process(source)

    assert result.ok, result.error
    assert result.output is not None and result.output.stat().st_size > 0
    with Image.open(result.output) as output:
        output.verify()


def test_large_jpeg_and_png_inputs(tmp_path: Path) -> None:
    size = (2400, 1600)
    for fmt, suffix in (("JPEG", ".jpg"), ("PNG", ".png")):
        source = tmp_path / f"large{suffix}"
        Image.effect_noise(size, 40).convert("RGB").save(source, format=fmt)
        result = _service(tmp_path, "WebP").process(source)
        assert result.ok, result.error
        assert (result.width, result.height) == size


def test_transparent_png_is_composited_for_jpeg(tmp_path: Path) -> None:
    source = _write(tmp_path / "alpha.png", "PNG", mode="RGBA")

    jpeg = _service(tmp_path, "JPEG").process(source)
    assert jpeg.ok, jpeg.error
    with Image.open(jpeg.output) as output:
        assert output.mode == "RGB"

    png = _service(tmp_path, "PNG").process(source)
    assert png.ok, png.error
    with Image.open(png.output) as output:
        assert output.mode == "RGBA"


def test_corrupted_images_are_reported_without_crashing(tmp_path: Path) -> None:
    source = tmp_path / "broken.png"
    source.write_bytes(b"this is not an image")

    probe = probe_path(source, set())
    assert probe.reason == IMPORT_REASON_CORRUPTED
    assert probe.file is None

    result = _service(tmp_path).process(source)
    assert not result.ok
    assert result.error


def test_unsupported_and_mismatched_extensions_are_rejected(tmp_path: Path) -> None:
    text = tmp_path / "notes.txt"
    text.write_text("hello", encoding="utf-8")
    assert probe_path(text, set()).reason == IMPORT_REASON_UNSUPPORTED

    disguised = tmp_path / "actually_png.jpg"
    _write(disguised, "PNG")
    probe = probe_path(disguised, set())
    assert probe.reason == IMPORT_REASON_UNSUPPORTED
    assert "Format mismatch" in probe.message


@pytest.mark.parametrize("size", [(1, 1), (4096, 8), (8, 4096)])
def test_unusual_dimensions_export_correctly(tmp_path: Path, size: tuple[int, int]) -> None:
    source = _write(tmp_path / f"edge_{size[0]}x{size[1]}.png", "PNG", size=size)

    result = _service(tmp_path, "PNG").process(source)

    assert result.ok, result.error
    assert 0 < result.width <= size[0]
    assert 0 < result.height <= size[1]


def test_multipage_tiff_uses_the_first_frame(tmp_path: Path) -> None:
    first = Image.new("RGB", (80, 60), (10, 20, 30))
    second = Image.new("RGB", (40, 30), (200, 210, 220))
    source = tmp_path / "pages.tiff"
    first.save(source, save_all=True, append_images=[second])

    probe = probe_path(source, set())
    assert probe.file is not None
    assert (probe.file.width, probe.file.height) == (80, 60)

    result = _service(tmp_path, "PNG").process(source)
    assert result.ok, result.error
    assert (result.width, result.height) == (80, 60)


def test_exif_and_icc_are_stripped_by_default(tmp_path: Path) -> None:
    profile = ImageCms.ImageCmsProfile(ImageCms.createProfile("sRGB")).tobytes()
    exif = Image.Exif()
    exif[271] = "KonvertaTest"
    exif[306] = "2026:01:01 00:00:00"
    source = tmp_path / "metadata.jpg"
    Image.new("RGB", (64, 48), (30, 60, 90)).save(
        source,
        format="JPEG",
        exif=exif.tobytes(),
        icc_profile=profile,
    )
    with Image.open(source) as original:
        assert original.getexif()
        assert original.info.get("icc_profile")

    result = _service(tmp_path, "JPEG").process(source)

    assert result.ok, result.error
    with Image.open(result.output) as output:
        assert not output.getexif()
        assert "icc_profile" not in output.info


@pytest.mark.parametrize("count", [10, 100, 500])
def test_batch_exports_every_file_and_preserves_originals(tmp_path: Path, count: int) -> None:
    source_dir = tmp_path / "sources"
    source_dir.mkdir()
    base = _write(source_dir / "base.png", "PNG", size=(16, 16))
    sources = [base]
    for index in range(1, count):
        copy = source_dir / f"image_{index:03d}.png"
        shutil.copyfile(base, copy)
        sources.append(copy)
    before = {path: _hash(path) for path in sources}

    service = _service(tmp_path, "WebP")
    results = [service.process(path) for path in sources]

    assert all(result.ok for result in results)
    assert len(list((tmp_path / "output").glob("*.webp"))) == count
    assert all(_hash(path) == digest for path, digest in before.items())


def test_batch_memory_usage_stays_bounded(tmp_path: Path) -> None:
    source = _write(tmp_path / "source.png", "PNG", size=(32, 24))
    service = _service(tmp_path, "WebP")
    sources = []
    for index in range(100):
        copy = tmp_path / f"copy_{index:03d}.png"
        shutil.copyfile(source, copy)
        sources.append(copy)

    tracemalloc.start()
    try:
        for path in sources:
            assert service.process(path).ok
        _current, peak = tracemalloc.get_traced_memory()
    finally:
        tracemalloc.stop()

    assert peak < 128 * 1024 * 1024


def test_worker_isolates_errors_and_keeps_going(qapp: object, recorder: object, tmp_path: Path) -> None:
    del qapp
    good = _write(tmp_path / "good.png", "PNG")
    broken = tmp_path / "broken.png"
    broken.write_bytes(b"not an image")
    entries = [(good, 0), (broken, 0), (good, 0)]
    worker = ProcessingWorker(_service(tmp_path), entries)
    worker.signals.finished.connect(recorder)

    worker.run()

    outcome = recorder.calls[-1][0]
    assert isinstance(outcome, WorkerOutcome)
    results = outcome.result
    assert len(results) == 3
    assert sum(result.ok for result in results) == 2
    assert sum(not result.ok for result in results) == 1


def test_worker_cancellation_writes_no_partial_outputs(qapp: object, recorder: object, tmp_path: Path) -> None:
    del qapp
    source = _write(tmp_path / "source.png", "PNG")
    worker = ProcessingWorker(_service(tmp_path), [(source, 0), (source, 0)])
    worker.cancel()
    worker.signals.finished.connect(recorder)

    worker.run()

    outcome = recorder.calls[-1][0]
    assert isinstance(outcome, WorkerOutcome)
    assert outcome.cancelled
    assert not list((tmp_path / "output").glob("*"))
