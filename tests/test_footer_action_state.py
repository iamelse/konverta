"""Tests for the dual-action inspector footer state and layout."""

from __future__ import annotations

from pathlib import Path
from types import SimpleNamespace

from PySide6.QtCore import QRect, Qt
from PySide6.QtGui import QPainter, QPixmap
from PySide6.QtTest import QTest
from PySide6.QtWidgets import (
    QComboBox,
    QDialog,
    QDoubleSpinBox,
    QFormLayout,
    QGridLayout,
    QLabel,
    QLineEdit,
    QMessageBox,
    QPushButton,
    QScrollArea,
    QSizePolicy,
    QStackedWidget,
    QWidget,
)

from app.core.config import AppSettings
from app.core.constants import (
    BUTTON_MIN_WIDTH,
    BUTTON_SIZES,
    BUTTON_TONES,
    CONTROL_HEIGHT,
    SETTINGS_LAYOUT,
    SPACING,
    THEMES_DIR,
)
from app.ui.dialogs.settings_dialog import SettingsDialog
from app.ui.icons import IconSize
from app.ui.main_window import MainWindow
from app.ui.pages.compress import InspectorPanel
from app.ui.widgets.buttons import AppButton, ButtonSize, ButtonVariant
from app.ui.widgets.controls import AccentCheckBox, IconTextButton, IconToolButton
from app.ui.widgets.file_table import QueueFile
from main import apply_configured_theme


def make_file(name: str, *, status: str = "queued", note: str = "") -> QueueFile:
    """Build a queue entry with a real source path for footer state tests."""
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
        source=Path(name),
    )


def make_state(
    panel: InspectorPanel,
    files: list[QueueFile],
    *,
    import_workers: list[object] | None = None,
    export_worker: SimpleNamespace | None = None,
) -> SimpleNamespace:
    """Build the minimal MainWindow shape used by the footer state helper."""
    return SimpleNamespace(
        inspector=panel,
        queue=SimpleNamespace(all_files=files, selected_files=files),
        _import_workers=import_workers or [],
        _export_worker=export_worker,
    )


def test_inspector_action_state_uses_all_and_selected_actions(qapp: object) -> None:
    del qapp
    panel = InspectorPanel()

    panel.set_action_state(
        can_export=False,
        running=False,
        export_hint="Import at least one image before compressing",
    )
    assert not panel.export_button.isEnabled()
    assert panel.export_button.text() == "Compress all"
    assert "Import at least one image" in panel.export_button.toolTip()
    assert panel.export_selected_button.isHidden()
    assert not hasattr(panel, "cancel_button")
    assert not hasattr(panel, "retry_button")

    panel.set_action_state(can_export=False, running=True, all_count=2, selected_count=1)
    assert not panel.export_button.isEnabled()
    assert panel.export_button.text() == "Compress all (2)"
    assert panel.export_button.toolTip() == "No export available"
    assert panel.export_selected_button.text() == "Compress selected (1)"
    assert not panel.export_selected_button.isEnabled()
    assert not panel.export_selected_button.isHidden()

    panel.set_action_state(
        can_export=True,
        can_export_selected=True,
        running=False,
        all_count=2,
        selected_count=1,
        export_hint="Compress ready files",
        selected_hint="Compress 1 selected file",
    )
    assert panel.export_button.isEnabled()
    assert panel.export_button.text() == "Compress all (2)"
    assert panel.export_button.toolTip() == "Compress ready files (Ctrl+Enter)"
    assert panel.export_selected_button.isEnabled()
    assert panel.export_selected_button.toolTip() == "Compress 1 selected file (Ctrl+Enter)"


def test_footer_keeps_primary_action_and_secondary_selected_action(qapp: object) -> None:
    del qapp
    panel = InspectorPanel()
    footer = panel.findChild(QWidget, "InspectorFooter")
    assert footer is not None
    layout = footer.layout()
    assert layout is not None

    assert layout.count() == 2
    assert layout.itemAt(0).widget() is panel.export_button
    assert layout.itemAt(1).widget() is panel.export_selected_button
    assert layout.spacing() == SPACING["xs"]
    margins = layout.contentsMargins()
    assert (margins.left(), margins.top(), margins.right(), margins.bottom()) == (
        SPACING["panel"],
        SPACING["sm"],
        SPACING["panel"],
        SPACING["md"],
    )
    assert isinstance(panel.export_button, AppButton)
    assert panel.export_button.property("variant") == "primary"
    assert panel.export_button.minimumHeight() == CONTROL_HEIGHT["action"]
    assert panel.export_button.sizePolicy().horizontalPolicy() == QSizePolicy.Policy.Expanding
    assert isinstance(panel.export_selected_button, AppButton)
    assert panel.export_selected_button.property("variant") == "ghost"
    assert panel.export_selected_button.minimumHeight() == CONTROL_HEIGHT["segment"]
    assert panel.export_selected_button.sizePolicy().horizontalPolicy() == QSizePolicy.Policy.Expanding


def test_sidebar_sections_share_spacing_tokens(qapp: object) -> None:
    del qapp
    panel = InspectorPanel()
    scroll = panel.findChild(QScrollArea)
    assert scroll is not None
    content = scroll.widget()
    assert content is not None
    layout = content.layout()
    assert layout is not None

    margins = layout.contentsMargins()
    assert (margins.left(), margins.top(), margins.right(), margins.bottom()) == (
        SPACING["panel"],
        SPACING["md"],
        SPACING["panel"],
        SPACING["md"],
    )
    assert layout.spacing() == SPACING["tight"]
    for section in (panel.format_section, panel.compression, panel.resize, panel.raw):
        assert section.layout().spacing() == SPACING["tight"]


def test_sidebar_field_labels_use_consistent_role(qapp: object) -> None:
    del qapp
    panel = InspectorPanel()
    expected = {
        "Width (px)",
        "Height (px)",
        "Scale factor",
        "Compression effort",
        "White balance",
        "Exposure",
    }
    labels = {label.text(): label for label in panel.findChildren(QLabel)}

    assert {text: labels[text].property("role") for text in expected} == dict.fromkeys(expected, "label")


def test_sidebar_controls_use_compact_height_tokens(qapp: object) -> None:
    del qapp
    panel = InspectorPanel()

    format_buttons = [
        button
        for button in panel.format_section.findChildren(QPushButton)
        if button.property("variant") == "format"
    ]
    preset_buttons = [
        button
        for button in panel.compression.findChildren(QPushButton)
        if button.property("variant") == "preset"
    ]
    segment_buttons = [
        button
        for button in panel.resize.findChildren(QPushButton)
        if button.property("variant") == "segment"
    ]
    inputs = [
        *panel.resize.findChildren(QLineEdit),
        *panel.findChildren(QComboBox),
        *panel.raw.findChildren(QDoubleSpinBox),
    ]

    assert format_buttons
    assert preset_buttons
    assert segment_buttons
    assert inputs
    assert {button.minimumHeight() for button in format_buttons} == {CONTROL_HEIGHT["field"]}
    assert {button.minimumHeight() for button in preset_buttons} == {CONTROL_HEIGHT["field"]}
    assert {button.minimumHeight() for button in segment_buttons} == {CONTROL_HEIGHT["segment"]}
    assert {widget.minimumHeight() for widget in inputs} == {CONTROL_HEIGHT["field"]}


def test_sidebar_grid_spacing_uses_tight_token(qapp: object) -> None:
    del qapp
    panel = InspectorPanel()

    format_grid = panel.format_section.findChild(QGridLayout, "FormatGrid")
    preset_grid = panel.compression.findChild(QGridLayout, "PresetGrid")
    assert format_grid is not None
    assert preset_grid is not None
    assert format_grid.spacing() == SPACING["tight"]
    assert preset_grid.spacing() == SPACING["tight"]


def test_raw_section_uses_aligned_compact_form(qapp: object) -> None:
    del qapp
    panel = InspectorPanel()
    form = panel.raw.findChild(QFormLayout, "RawForm")

    assert form is not None
    assert form.horizontalSpacing() == SPACING["sm"]
    assert form.verticalSpacing() == SPACING["tight"]
    assert bool(form.labelAlignment() & Qt.AlignmentFlag.AlignLeft)

    titles = {"White balance", "Exposure", "Color space", "Development depth"}
    labels = [label for label in panel.raw.findChildren(QLabel) if label.text() in titles]
    assert len(labels) == len(titles)
    assert all(not label.wordWrap() for label in labels)


def test_refresh_footer_state_uses_queue_and_worker_state(qapp: object) -> None:
    del qapp
    panel = InspectorPanel()
    failed = make_file("failed.png", status="error", note="encoder failed")
    state = make_state(panel, [make_file("ready.png"), failed])

    MainWindow._refresh_footer_state(state)
    assert panel.export_button.isEnabled()
    assert panel.export_button.text() == "Compress all (1)"
    assert panel.export_selected_button.isEnabled()
    assert panel.export_selected_button.text() == "Compress selected (1)"

    state._import_workers = [object()]
    MainWindow._refresh_footer_state(state)
    assert not panel.export_button.isEnabled()
    assert not panel.export_selected_button.isEnabled()
    assert "Wait for import" in panel.export_button.toolTip()

    state._import_workers = []
    state._export_worker = SimpleNamespace(cancelled=False)
    MainWindow._refresh_footer_state(state)
    assert not panel.export_button.isEnabled()
    assert not panel.export_selected_button.isEnabled()
    assert panel.export_button.text() == "Compress all (1)"
    assert "in progress" in panel.export_button.toolTip()

    state._export_worker = None
    state.queue.all_files = [failed]
    state.queue.selected_files = [failed]
    MainWindow._refresh_footer_state(state)
    assert not panel.export_button.isEnabled()
    assert "Import at least one image" in panel.export_button.toolTip()
    assert panel.export_selected_button.isHidden()


def test_refresh_footer_state_tracks_selected_scope(qapp: object) -> None:
    del qapp
    panel = InspectorPanel()
    first = make_file("first.png")
    second = make_file("second.png")
    state = make_state(panel, [first, second])
    state.queue.selected_files = [first]

    MainWindow._refresh_footer_state(state)

    assert panel.export_button.text() == "Compress all (2)"
    assert panel.export_selected_button.text() == "Compress selected (1)"
    assert not panel.export_selected_button.isHidden()
    assert panel.export_selected_button.toolTip() == "Compress selected ready files (Ctrl+Enter)"

    state.queue.selected_files = []
    MainWindow._refresh_footer_state(state)

    assert panel.export_selected_button.isHidden()
    assert not panel.export_selected_button.isEnabled()


def test_compression_uses_accessible_accent_checkbox(qapp: object) -> None:
    del qapp
    panel = InspectorPanel()
    checkbox = panel.compression._lossless

    assert isinstance(checkbox, AccentCheckBox)
    assert checkbox.objectName() == "AccentCheckBox"
    assert checkbox.accessibleName() == "Lossless optimization"
    assert checkbox.isChecked()


def test_accent_checkbox_toggles_from_keyboard(qapp: object) -> None:
    del qapp
    checkbox = AccentCheckBox("Lossless optimization")
    checkbox.setChecked(True)

    QTest.keyClick(checkbox, Qt.Key.Key_Space)

    assert not checkbox.isChecked()

    QTest.keyClick(checkbox, Qt.Key.Key_Space)

    assert checkbox.isChecked()

    checkbox.setChecked(False)
    checkbox.resize(checkbox.sizeHint())
    checkbox.show()
    QTest.mouseClick(checkbox, Qt.MouseButton.LeftButton, pos=checkbox.rect().center())

    assert checkbox.isChecked()


def test_accent_checkbox_checked_indicator_paints(qapp: object) -> None:
    del qapp
    checkbox = AccentCheckBox("Lossless optimization")
    checkbox.resize(checkbox.sizeHint())
    checkbox._set_check_progress(1.0)
    pixmap = QPixmap(checkbox.size())
    pixmap.fill(Qt.GlobalColor.transparent)

    painter = QPainter(pixmap)
    checkbox._paint_indicator(painter, QRect(3, 3, 18, 18))
    painter.end()

    assert not pixmap.isNull()


def test_sidebar_control_height_targets(qapp: object) -> None:
    """Field, segment, and action controls use the compact target heights."""
    del qapp
    assert CONTROL_HEIGHT["field"] == 30
    assert CONTROL_HEIGHT["segment"] == 28
    assert CONTROL_HEIGHT["action"] == 36


def test_sidebar_theme_state_rules_keep_selection_on_hover() -> None:
    """Both themes keep focus and selected formats, presets, and segments on hover."""
    selectors = (
        '#Root #RightPane QPushButton:focus',
        'QPushButton[variant="format"][active="true"]:enabled:hover',
        'QPushButton[variant="preset"][active="true"]:enabled:hover',
        'QPushButton[variant="segment"][active="true"]:enabled:hover',
    )
    for theme in ("dark", "light"):
        source = (THEMES_DIR / f"{theme}.qss").read_text(encoding="utf-8")
        for selector in selectors:
            assert selector in source


def test_export_selected_button_is_styled_in_both_themes() -> None:
    """Both themes keep the secondary export action visually subordinate."""
    for theme in ("dark", "light"):
        source = (THEMES_DIR / f"{theme}.qss").read_text(encoding="utf-8")
        assert "#ExportSelectedButton" in source
        assert "min-height: 28px;" in source


def test_settings_dialog_uses_two_column_shell(qapp: object, settings: AppSettings) -> None:
    """The settings dialog keeps a fixed sidebar beside internally scrolling pages."""
    del qapp
    dialog = SettingsDialog(settings)

    title = dialog.findChild(QLabel, "SettingsHeaderTitle")
    navigation = dialog.findChild(QWidget, "SettingsNav")
    scroll = dialog.findChild(QScrollArea, "SettingsScrollArea")
    pages = dialog.findChild(QStackedWidget, "SettingsPages")
    buttons = dialog.findChildren(QPushButton, "SettingsNavButton")

    assert title is not None and title.text() == "Konverta Settings"
    assert navigation is not None and scroll is not None and pages is not None
    assert navigation.width() == SETTINGS_LAYOUT["sidebar_width"]
    assert 720 <= SETTINGS_LAYOUT["width"] <= 800
    assert 170 <= SETTINGS_LAYOUT["sidebar_width"] <= 190
    assert [button.text() for button in buttons] == [
        "General",
        "Appearance",
        "Compression",
        "Processing",
        "Local Privacy",
    ]
    assert all(button.isCheckable() for button in buttons)
    assert buttons[0].isChecked()

    buttons[2].click()
    assert pages.currentIndex() == 2
    assert dialog.save_button.text() == "Save Settings"


def test_settings_dialog_save_preserves_preferences(settings: AppSettings) -> None:
    """Refactoring the visual shell keeps every settings key wired to persistence."""
    dialog = SettingsDialog(settings)
    dialog.output_dir.setText("C:/out")
    dialog.filename_suffix.setText("_min")
    dialog.confirm_overwrite.setChecked(True)
    dialog.quality.setValue(70)
    dialog.max_jobs.setValue(3)

    dialog.save_button.click()

    assert dialog.result() == QDialog.DialogCode.Accepted
    assert settings.output_directory == "C:/out"
    assert settings.filename_suffix == "_min"
    assert settings.confirm_overwrite is True
    assert settings.quality == 70
    assert settings.max_jobs == 3
    assert settings.value("compression/format") == dialog.output_format.currentText()


def test_settings_shell_theme_rules_exist_in_both_themes() -> None:
    """Both themes style the settings shell, navigation states, and preference rows."""
    selectors = (
        "#SettingsFrame",
        "#SettingsHeader",
        "QPushButton#SettingsNavButton:checked",
        "#SettingsSection",
        "#SettingsFooter",
        "#SettingsFooter QPushButton",
        "QCheckBox[role=\"settings-preference\"]",
    )
    for theme in ("dark", "light"):
        source = (THEMES_DIR / f"{theme}.qss").read_text(encoding="utf-8")
        for selector in selectors:
            assert selector in source
        assert "border-radius: 12px;" in source
        assert "min-height: 36px;" in source
        assert "max-height: 30px;" in source


def test_app_button_exposes_semantic_variant_and_size_api(qapp: object) -> None:
    """The shared button exposes semantic roles, allowed sizes, and derived glyph tones."""
    del qapp
    button = AppButton(
        "Save Settings",
        icon="check_circle",
        variant=ButtonVariant.PRIMARY,
        size=ButtonSize.ACTION,
    )

    assert button.property("role") == "app-button"
    assert button.property("variant") == "primary"
    assert button.property("buttonSize") == "action"
    assert button.minimumHeight() == BUTTON_SIZES["action"]
    assert button.property("glyphName") == "check_circle"
    assert button.property("glyphTone") == BUTTON_TONES["primary"]

    button.set_active(True)
    assert button.property("active") == "true"
    assert button.property("glyphTone") == BUTTON_TONES["active"]

    button.set_variant(ButtonVariant.DANGER)
    assert button.property("variant") == "danger"
    assert button.property("glyphTone") == BUTTON_TONES["danger"]

    button.set_size(ButtonSize.COMPACT)
    assert button.minimumHeight() == BUTTON_SIZES["compact"]

    button.setEnabled(False)
    assert button.property("glyphTone") == BUTTON_TONES["disabled"]


def test_app_button_loading_disables_and_preserves_width(qapp: object) -> None:
    """Loading blocks interaction, keeps the caption, and restores the original width."""
    del qapp
    button = AppButton(
        "Save Settings",
        icon="check_circle",
        variant=ButtonVariant.PRIMARY,
        size=ButtonSize.ACTION,
    )
    button.set_min_width_token("primary-action")
    original_width = button.minimumWidth()

    button.set_loading(True)

    assert button.is_loading
    assert button.property("loading") == "true"
    assert not button.isEnabled()
    assert button.minimumWidth() >= original_width
    assert button.text() == "Save Settings"
    assert "loading" in button.accessibleDescription()
    assert button.property("glyphTone") == BUTTON_TONES["disabled"]

    button.setEnabled(True)
    assert not button.isEnabled()

    button.set_loading(False)

    assert not button.is_loading
    assert button.isEnabled()
    assert button.minimumWidth() == original_width
    assert button.accessibleDescription() == ""


def test_settings_buttons_use_shared_semantic_variants(qapp: object, settings: AppSettings) -> None:
    """The Settings pilot uses the shared component instead of raw colour variants."""
    del qapp
    dialog = SettingsDialog(settings)
    nav_buttons = dialog.findChildren(QPushButton, "SettingsNavButton")

    assert dialog.reset_button.property("variant") == "danger"
    assert dialog.cancel_button.property("variant") == "outline"
    assert dialog.save_button.property("variant") == "primary"
    assert dialog.save_button.property("role") == "app-button"
    assert dialog.save_button.icon().isNull()
    assert dialog.save_button.property("glyphName") == ""
    assert dialog.save_button.minimumWidth() == BUTTON_MIN_WIDTH["primary-action"]
    assert dialog.cancel_button.minimumWidth() == BUTTON_MIN_WIDTH["dialog-cancel"]
    assert all(
        button.minimumHeight() == BUTTON_SIZES["field"]
        for button in (dialog.reset_button, dialog.cancel_button, dialog.save_button)
    )
    assert all(button.property("variant") == "ghost" for button in nav_buttons)
    assert nav_buttons[0].property("active") == "true"


def test_settings_save_validation_failure_clears_loading(
    monkeypatch: object, settings: AppSettings
) -> None:
    """Invalid settings stop the loading state so the dialog stays usable."""
    monkeypatch.setattr(QMessageBox, "warning", lambda *args: None)
    dialog = SettingsDialog(settings)
    dialog.filename_suffix.setText("bad/suffix")

    dialog.save_button.click()

    assert not dialog.save_button.is_loading
    assert dialog.save_button.isEnabled()
    assert dialog.result() == QDialog.DialogCode.Rejected


def test_icon_button_wrappers_preserve_legacy_api(qapp: object) -> None:
    """Existing glyph-button call sites keep their names, captions, and tone mapping."""
    del qapp
    text_button = IconTextButton("folder", "Browse", IconSize.SM)

    assert text_button._name == "folder"
    assert text_button.text() == "Browse"
    assert text_button.property("variant") == "secondary"

    text_button.set_icon_text("check_circle", "Apply", "primary")

    assert text_button.text() == "Apply"
    assert text_button.property("glyphName") == "check_circle"
    assert text_button.property("glyphTone") == "on-primary"

    tool_button = IconToolButton("close", IconSize.MD, "Close window", tone="muted")

    assert tool_button._name == "close"
    assert tool_button.accessibleName() == "Close window"
    assert tool_button.property("variant") == "ghost"

    tool_button.set_icon_name("menu")

    assert tool_button._name == "menu"
    assert tool_button.property("glyphName") == "menu"


def test_semantic_button_theme_rules_exist_in_both_themes() -> None:
    """Both themes style every semantic variant plus focus, disabled, and loading states."""
    selectors = (
        'QPushButton[variant="secondary"]',
        'QPushButton[variant="outline"]',
        'QPushButton[variant="danger"]',
        'QPushButton[role="app-button"]:focus',
        'QPushButton[loading="true"]',
        'QToolButton[role="app-button"]:focus',
        "#SettingsResetButton:disabled",
        "#SettingsCancelButton:disabled",
        "#SettingsSaveButton:disabled",
    )
    for theme in ("dark", "light"):
        source = (THEMES_DIR / f"{theme}.qss").read_text(encoding="utf-8")
        for selector in selectors:
            assert selector in source


def test_startup_applies_resolved_system_theme(qapp: object, settings: AppSettings) -> None:
    """The entry point resolves Follow system before loading a stylesheet."""
    settings.theme = "system"
    apply_configured_theme(qapp, settings)

    assert qapp.property("konvertaTheme") == settings.resolved_theme()
    assert qapp.property("konvertaTheme") in {"dark", "light"}

    settings.theme = "light"
    apply_configured_theme(qapp, settings)

    assert qapp.property("konvertaTheme") == "light"



