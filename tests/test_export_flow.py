"""Tests for the modal export workflow driven by real export lifecycle states."""

from __future__ import annotations

from pathlib import Path
from types import SimpleNamespace

from PySide6.QtTest import QSignalSpy
from PySide6.QtWidgets import QApplication, QGraphicsBlurEffect, QLabel, QPushButton, QWidget

from app.services.compression_service import ProcessResult
from app.ui.dialogs.export_dialog import ExportDialog, ExportFlowState, ExportPhase
from app.ui.main_window import MainWindow
from app.ui.widgets.controls import GlyphLabel
from app.ui.widgets.file_table import QueueFile
from app.workers.base import WorkerOutcome


def make_file(name: str, *, status: str = "queued", note: str = "", parent: Path) -> QueueFile:
    """Build a queue entry with a source path for export-flow tests."""
    source = parent / name
    return QueueFile(
        name=name,
        ext="PNG",
        dims="32 × 24 px",
        width=32,
        height=24,
        original_mb=1.0,
        thumbnail=None,
        status=status,
        note=note,
        source=source,
    )


def make_preview() -> SimpleNamespace:
    """Build the minimal preview surface used by export handlers."""
    return SimpleNamespace(set_status=lambda _text: None, set_progress=lambda *_args: None)


def test_selecting_validates_destination_and_emits_request(qapp: object, tmp_path: Path) -> None:
    del qapp
    dialog = ExportDialog()
    dialog.apply_state(ExportFlowState(phase=ExportPhase.SELECTING, destination=""))

    assert not dialog.select_export_button.isEnabled()
    assert "existing folder" in dialog.path_error.text()

    dialog.path_edit.setText(str(tmp_path))
    assert dialog.select_export_button.isEnabled()
    assert dialog.path_error.text() == ""
    spy = QSignalSpy(dialog.destination_requested)
    dialog.select_export_button.click()
    assert spy.count() == 1
    assert spy.at(0)[0] == str(tmp_path)


def test_progress_uses_real_counts_and_cancel_signal(qapp: object) -> None:
    del qapp
    dialog = ExportDialog()
    dialog.apply_state(
        ExportFlowState(
            phase=ExportPhase.PROCESSING,
            done=2,
            total=4,
            message="Compressing first.png...",
        )
    )

    assert dialog.progress.minimum() == 0
    assert dialog.progress.maximum() == 4
    assert dialog.progress.value() == 2
    assert dialog.progress_status.text() == "Compressing first.png..."
    spy = QSignalSpy(dialog.cancel_requested)
    dialog.cancel_export_button.click()
    assert spy.count() == 1

    dialog.apply_state(
        ExportFlowState(
            phase=ExportPhase.PROCESSING,
            total=0,
            message="Compressing first.png...",
            cancelling=True,
        )
    )
    assert dialog.progress.maximum() == 0
    assert not dialog.cancel_export_button.isEnabled()
    assert dialog.cancel_export_button.text() == "Cancelling..."


def test_result_states_render_required_content(qapp: object, tmp_path: Path) -> None:
    del qapp
    dialog = ExportDialog()
    title = dialog.findChild(QLabel, "ExportDialogTitle")
    assert title is not None
    assert not hasattr(dialog, "_icon")
    assert not dialog.findChildren(GlyphLabel)

    dialog.apply_state(
        ExportFlowState(
            phase=ExportPhase.COMPLETED,
            destination=str(tmp_path),
            message="Exported 2 file(s).",
        )
    )
    assert dialog.phase is ExportPhase.COMPLETED
    assert title.text() == "Export Completed"
    assert str(tmp_path) in dialog.completed_destination.text()
    done_button = dialog.findChild(QPushButton, "ExportDoneButton")
    assert done_button is not None
    assert done_button.isEnabled()

    dialog.apply_state(
        ExportFlowState(
            phase=ExportPhase.FAILED,
            message="Exported 1 file(s); 1 failed.",
            error="RuntimeError: encoder failed",
            can_retry=True,
        )
    )
    assert title.text() == "Export Failed"
    assert dialog.failed_error.text() == "RuntimeError: encoder failed"
    assert dialog.retry_button.isEnabled()

    dialog.apply_state(ExportFlowState(phase=ExportPhase.FAILED, can_retry=False))
    assert not dialog.retry_button.isEnabled()

    dialog.apply_state(
        ExportFlowState(
            phase=ExportPhase.CANCELLED,
            message="Export cancelled with 1 file(s) remaining.",
        )
    )
    assert title.text() == "Export Cancelled"
    assert "cancelled" in dialog.cancelled_summary.text()


def test_processing_modal_resists_close_until_forced(qapp: object) -> None:
    del qapp
    dialog = ExportDialog()
    dialog.apply_state(ExportFlowState(phase=ExportPhase.PROCESSING, total=1))
    dialog.show()

    dialog.close()
    assert dialog.isVisible()

    dialog.close_now()
    assert not dialog.isVisible()


def test_export_opens_selecting_with_configured_destination(qapp: object, tmp_path: Path) -> None:
    del qapp
    dialog = ExportDialog()
    ready = make_file("ready.png", parent=tmp_path)
    fake = SimpleNamespace(
        _export_worker=None,
        _export_entries=[],
        _export_dialog=None,
        _settings=SimpleNamespace(output_directory=str(tmp_path)),
        preview=make_preview(),
        queue=SimpleNamespace(all_files=[ready]),
        _export_dialog_instance=lambda: dialog,
    )
    fake._begin_export = lambda files: MainWindow._begin_export(fake, files)

    MainWindow._on_export(fake)

    assert dialog.phase is ExportPhase.SELECTING
    assert dialog.path_edit.text() == str(tmp_path)
    assert fake._export_entries == [(ready, ready.source)]


def test_export_selected_uses_selected_files_only(qapp: object, tmp_path: Path) -> None:
    del qapp
    dialog = ExportDialog()
    selected = make_file("selected.png", parent=tmp_path)
    other = make_file("other.png", parent=tmp_path)
    unselected = make_file("unselected.png", parent=tmp_path)
    fake = SimpleNamespace(
        _export_worker=None,
        _export_entries=[],
        _export_dialog=None,
        _settings=SimpleNamespace(output_directory=str(tmp_path)),
        preview=make_preview(),
        queue=SimpleNamespace(all_files=[selected, other, unselected], selected_files=[selected, other]),
        _export_dialog_instance=lambda: dialog,
    )
    fake._begin_export = lambda files: MainWindow._begin_export(fake, files)

    MainWindow._on_export_selected(fake)

    assert dialog.phase is ExportPhase.SELECTING
    assert fake._export_entries == [(selected, selected.source), (other, other.source)]


def test_destination_and_retry_reuse_last_export_config(qapp: object, tmp_path: Path) -> None:
    del qapp
    entries: list[tuple[QueueFile, Path]] = []
    calls: list[tuple[object, str]] = []
    fake = SimpleNamespace(
        _export_worker=None,
        _export_entries=entries,
        _start_export=lambda _entries, *, output_dir: calls.append((_entries, output_dir)),
    )

    MainWindow._on_export_destination(fake, str(tmp_path))
    assert calls == [(entries, str(tmp_path))]

    ready = make_file("ready.png", parent=tmp_path)
    failed = make_file("failed.png", status="error", note="encoder failed", parent=tmp_path)
    options = object()
    retry_calls: list[tuple[object, object, str]] = []
    retry_fake = SimpleNamespace(
        _export_entries=[(ready, ready.source), (failed, failed.source)],
        _export_options=options,
        _export_output_dir=str(tmp_path),
        _export_dialog=None,
        _start_export=lambda _entries, *, options, output_dir: retry_calls.append(
            (_entries, options, output_dir)
        ),
    )

    MainWindow._on_export_retry(retry_fake)

    assert retry_calls == [([(failed, failed.source)], options, str(tmp_path))]


def test_retry_reopens_selection_when_destination_invalid(qapp: object, tmp_path: Path) -> None:
    del qapp
    failed = make_file("failed.png", status="error", note="encoder failed", parent=tmp_path)
    select_calls: list[bool] = []
    start_calls: list[object] = []
    fake = SimpleNamespace(
        _export_entries=[(failed, failed.source)],
        _export_output_dir=str(tmp_path / "missing"),
        _export_dialog=None,
        _show_export_selecting=lambda: select_calls.append(True),
        _start_export=lambda **_kwargs: start_calls.append(True),
    )

    MainWindow._on_export_retry(fake)

    assert select_calls == [True]
    assert start_calls == []


def test_finished_export_uses_failed_state_for_partial_failure(qapp: object, tmp_path: Path) -> None:
    del qapp
    dialog = ExportDialog()
    ready = make_file("ready.png", status="done", parent=tmp_path)
    failed = make_file("failed.png", status="error", note="encoder failed", parent=tmp_path)
    fake = SimpleNamespace(
        _export_dialog=dialog,
        _export_entries=[(ready, ready.source), (failed, failed.source)],
        _export_worker=None,
        _last_output_dir=str(tmp_path),
        _settings=SimpleNamespace(completion_notification=False, output_directory=str(tmp_path)),
        preview=make_preview(),
        _overwrite_export=True,
        queue=SimpleNamespace(update_files=lambda _files: None),
        _refresh_summary=lambda: None,
        _refresh_footer_state=lambda: None,
        _export_output_dir=str(tmp_path),
        _export_cancel_requested=True,
        _show_export_cancelled=lambda state: dialog.apply_state(state),
        _show_export_failed_state=lambda state: dialog.apply_state(state),
        _show_export_completed=lambda state: dialog.apply_state(state),
    )
    result = ProcessResult(failed.source, None, 0, 0, 0, "encoder failed", "Failed: failed.png")

    MainWindow._on_export_finished(fake, WorkerOutcome("export", result=[result]))

    assert dialog.phase is ExportPhase.FAILED
    assert "encoder failed" in dialog.failed_error.text()
    assert dialog.retry_button.isEnabled()
    assert not fake._export_cancel_requested


def test_cancel_requests_worker_stop_and_freezes_progress(qapp: object, tmp_path: Path) -> None:
    del qapp

    class FakeWorker:
        def __init__(self) -> None:
            self.cancelled = False

        def cancel(self) -> None:
            self.cancelled = True

    dialog = ExportDialog()
    worker = FakeWorker()
    fake = SimpleNamespace(
        _export_worker=worker,
        _export_dialog=dialog,
        _export_output_dir=str(tmp_path),
        _export_progress_done=1,
        _export_progress_total=2,
        preview=make_preview(),
        _refresh_footer_state=lambda: None,
        _show_export_processing=lambda message: dialog.apply_state(
            ExportFlowState(
                phase=ExportPhase.PROCESSING,
                done=1,
                total=2,
                message=message,
                cancelling=True,
            )
        ),
    )

    MainWindow._on_cancel_export(fake)

    assert worker.cancelled
    assert dialog.phase is ExportPhase.PROCESSING
    assert dialog.state.cancelling
    assert not dialog.cancel_export_button.isEnabled()


def test_selecting_modal_is_compact_and_responsive(qapp: QApplication, tmp_path: Path) -> None:
    parent = QWidget()
    parent.resize(1280, 800)
    parent.show()
    dialog = ExportDialog(parent)
    dialog.apply_state(ExportFlowState(phase=ExportPhase.SELECTING, destination=str(tmp_path)))
    dialog.show()
    qapp.processEvents()

    card = dialog.findChild(QWidget, "ExportDialog")
    assert card is not None
    assert 480 <= card.width() <= 520
    assert card.height() <= 260
    assert card.height() < dialog.height() // 2

    parent.resize(400, 600)
    qapp.processEvents()
    assert card.width() <= dialog.geometry().width() - 32


def test_selecting_content_grouping_and_footer_alignment(qapp: QApplication, tmp_path: Path) -> None:
    parent = QWidget()
    parent.resize(1280, 800)
    parent.show()
    dialog = ExportDialog(parent)
    dialog.apply_state(ExportFlowState(phase=ExportPhase.SELECTING, destination=str(tmp_path)))
    dialog.show()
    qapp.processEvents()

    field_label = dialog.findChild(QLabel, "ExportPathLabel")
    footer = dialog.findChild(QWidget, "ExportDialogFooter")
    assert field_label is not None
    assert footer is not None
    assert field_label.geometry().bottom() <= dialog.path_edit.geometry().top()
    assert dialog.path_error.isHidden()

    dialog.path_edit.setText(str(tmp_path / "missing"))
    qapp.processEvents()

    assert not dialog.path_error.isHidden()
    assert dialog.path_error.geometry().top() - dialog.path_edit.geometry().bottom() <= 8
    assert dialog.path_error.geometry().bottom() <= footer.geometry().top()
    assert dialog.select_cancel_button.geometry().right() < dialog.select_export_button.geometry().left()
    assert dialog.select_export_button.geometry().right() <= footer.geometry().right()


def test_selecting_modal_is_centered_in_app_viewport(qapp: QApplication, tmp_path: Path) -> None:
    parent = QWidget()
    parent.resize(1280, 800)
    parent.show()
    dialog = ExportDialog(parent)
    dialog.apply_state(ExportFlowState(phase=ExportPhase.SELECTING, destination=str(tmp_path)))
    dialog.show()
    qapp.processEvents()

    card = dialog.findChild(QWidget, "ExportDialog")
    assert card is not None
    assert abs(card.geometry().center().x() - dialog.rect().center().x()) <= 1
    assert abs(card.geometry().center().y() - dialog.rect().center().y()) <= 1


def test_open_modal_blurs_app_background_only(qapp: QApplication) -> None:
    parent = QWidget()
    root = QWidget(parent)
    root.setObjectName("Root")
    parent.show()
    dialog = ExportDialog(parent)

    dialog.show()
    qapp.processEvents()

    effect = root.graphicsEffect()
    assert isinstance(effect, QGraphicsBlurEffect)
    assert effect.blurRadius() == 4
    assert dialog.graphicsEffect() is None
    card = dialog.findChild(QWidget, "ExportDialog")
    assert card is not None
    assert card.graphicsEffect() is None

    dialog.close()
    qapp.processEvents()
    assert root.graphicsEffect() is None
