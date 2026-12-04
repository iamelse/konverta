"""Modal settings dialog covering preferences and local-privacy controls."""

from __future__ import annotations

from PySide6.QtCore import QSize, Qt, Signal
from PySide6.QtGui import QColor
from PySide6.QtWidgets import (
    QComboBox,
    QDialog,
    QFileDialog,
    QFormLayout,
    QFrame,
    QGraphicsDropShadowEffect,
    QHBoxLayout,
    QLabel,
    QLayout,
    QLineEdit,
    QMessageBox,
    QScrollArea,
    QSpinBox,
    QStackedWidget,
    QVBoxLayout,
    QWidget,
)

from app.core.config import AppSettings
from app.core.constants import CONTROL_HEIGHT, SETTINGS_LAYOUT, SPACING
from app.core.processing import DESTINATION_FORMATS, PRESET_QUALITIES
from app.ui.icons import IconSize, app_icon, apply_pointer_cursors, current_theme
from app.ui.widgets.buttons import AppButton, AppIconButton, ButtonSize, ButtonVariant
from app.ui.widgets.controls import AccentCheckBox, Divider, GlyphLabel, set_property

THEME_MODES = (("Dark", "dark"), ("Light", "light"), ("Follow system", "system"))
DENSITIES = (("Comfortable", "comfortable"), ("Compact", "compact"))
RESIZE_MODES = (("Dimensions", "dimensions"), ("Percent", "percent"))
CLEANUP_POLICIES = (("On exit", "on_exit"), ("On launch", "on_launch"))
NAV_ITEMS = (
    ("General", "tune"),
    ("Appearance", "photo_filter"),
    ("Compression", "bolt"),
    ("Processing", "dashboard"),
    ("Local Privacy", "shield_lock"),
)


class _SettingsPages(QStackedWidget):
    """Stacked pages whose size hint follows the visible page."""

    def sizeHint(self) -> QSize:
        page = self.currentWidget()
        if page is not None:
            return page.sizeHint()
        return super().sizeHint()

    def minimumSizeHint(self) -> QSize:
        return self.sizeHint()


class SettingsDialog(QDialog):
    """Edit and validate all persisted application preferences."""

    open_output_requested = Signal()

    def __init__(self, settings: AppSettings, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self._settings = settings
        self._nav_buttons: list[AppButton] = []
        self.setObjectName("SettingsDialog")
        self.setWindowTitle("Konverta Settings")
        self.setWindowIcon(app_icon())
        self.setModal(True)
        self.setAttribute(Qt.WidgetAttribute.WA_TranslucentBackground, True)
        self.setWindowFlag(Qt.WindowType.FramelessWindowHint, True)
        self.resize(SETTINGS_LAYOUT["width"], SETTINGS_LAYOUT["height"])
        self.setMinimumWidth(SETTINGS_LAYOUT["min_width"])
        self.setMaximumHeight(SETTINGS_LAYOUT["max_height"])

        root = QVBoxLayout(self)
        shadow = SETTINGS_LAYOUT["shadow"]
        root.setContentsMargins(shadow, shadow, shadow, shadow)
        root.setSpacing(0)
        frame = QFrame()
        frame.setObjectName("SettingsFrame")
        self._apply_shadow(frame)
        root.addWidget(frame)

        shell = QVBoxLayout(frame)
        shell.setContentsMargins(0, 0, 0, 0)
        shell.setSpacing(0)
        shell.addWidget(self._build_header())
        shell.addWidget(Divider())
        shell.addLayout(self._build_body(), 1)
        shell.addWidget(Divider())
        shell.addWidget(self._build_footer())

        self._load()
        apply_pointer_cursors(self)

    def values(self) -> dict[str, object]:
        """Return the current form values keyed by settings keys."""
        return {
            "output/directory": self.output_dir.text().strip(),
            "output/suffix": self.filename_suffix.text().strip(),
            "general/remember_settings": self.remember.isChecked(),
            "general/confirm_overwrite": self.confirm_overwrite.isChecked(),
            "general/completion_notification": self.completion_notification.isChecked(),
            "appearance/theme": THEME_MODES[self.theme_mode.currentIndex()][1],
            "appearance/density": DENSITIES[self.density.currentIndex()][1],
            "compression/format": self.output_format.currentText(),
            "compression/preset": self.preset.currentText(),
            "compression/quality": self.quality.value(),
            "resize/mode": RESIZE_MODES[self.resize_mode.currentIndex()][1],
            "resize/width": self.resize_width.value(),
            "resize/height": self.resize_height.value(),
            "resize/scale_percent": self.resize_percent.value(),
            "resize/lock_aspect": self.lock_aspect.isChecked(),
            "processing/max_jobs": self.max_jobs.value(),
            "processing/temp_cleanup": CLEANUP_POLICIES[self.temp_cleanup.currentIndex()][1],
        }

    @staticmethod
    def _apply_shadow(frame: QFrame) -> None:
        effect = QGraphicsDropShadowEffect(frame)
        effect.setBlurRadius(24)
        effect.setOffset(0, 8)
        effect.setColor(QColor(0, 0, 0, 170) if current_theme() == "dark" else QColor(20, 22, 30, 80))
        frame.setGraphicsEffect(effect)

    def _build_header(self) -> QWidget:
        header = QWidget()
        header.setObjectName("SettingsHeader")
        header.setFixedHeight(SETTINGS_LAYOUT["header_height"])
        layout = QHBoxLayout(header)
        layout.setContentsMargins(
            SETTINGS_LAYOUT["content_margin"], SPACING["sm"], SPACING["md"], SPACING["sm"]
        )
        layout.setSpacing(SPACING["sm"])

        icon = QLabel()
        icon.setObjectName("SettingsHeaderIcon")
        icon.setFixedSize(28, 28)
        icon.setPixmap(app_icon().pixmap(24, 24))
        layout.addWidget(icon)

        title = QLabel("Konverta Settings")
        title.setObjectName("SettingsHeaderTitle")
        layout.addWidget(title)
        layout.addStretch(1)

        close_button = AppIconButton(
            "close",
            variant=ButtonVariant.GHOST,
            size=ButtonSize.ICON_SM,
            tooltip="Close settings",
        )
        close_button.setObjectName("SettingsCloseButton")
        close_button.clicked.connect(self.reject)
        layout.addWidget(close_button)
        return header

    def _build_body(self) -> QHBoxLayout:
        body = QHBoxLayout()
        body.setContentsMargins(0, 0, 0, 0)
        body.setSpacing(0)
        body.addWidget(self._build_navigation())

        self._pages = _SettingsPages()
        self._pages.setObjectName("SettingsPages")
        for page in (
            self._build_general(),
            self._build_appearance(),
            self._build_compression(),
            self._build_processing(),
            self._build_privacy(),
        ):
            self._pages.addWidget(page)

        self._scroll = QScrollArea()
        self._scroll.setObjectName("SettingsScrollArea")
        self._scroll.setWidgetResizable(True)
        self._scroll.setFrameShape(QFrame.Shape.NoFrame)
        self._scroll.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        self._scroll.setVerticalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAsNeeded)
        self._scroll.setWidget(self._pages)
        body.addWidget(self._scroll, 1)
        return body

    def _build_navigation(self) -> QWidget:
        navigation = QWidget()
        navigation.setObjectName("SettingsNav")
        navigation.setFixedWidth(SETTINGS_LAYOUT["sidebar_width"])
        layout = QVBoxLayout(navigation)
        layout.setContentsMargins(SPACING["sm"], SPACING["lg"], SPACING["sm"], SPACING["lg"])
        layout.setSpacing(SPACING["xs"])

        for index, (label, glyph) in enumerate(NAV_ITEMS):
            button = AppButton(
                label,
                icon=glyph,
                variant=ButtonVariant.GHOST,
                size=ButtonSize.ACTION,
                icon_size=IconSize.SM,
                checkable=True,
                auto_exclusive=True,
            )
            button.setObjectName("SettingsNavButton")
            button.setFixedHeight(SETTINGS_LAYOUT["nav_item_height"])
            button.clicked.connect(lambda _checked=False, row=index: self._show_page(row))
            layout.addWidget(button)
            self._nav_buttons.append(button)
        layout.addStretch(1)
        self._nav_buttons[0].setChecked(True)
        return navigation

    def _show_page(self, index: int) -> None:
        self._pages.setCurrentIndex(index)
        self._pages.adjustSize()
        self._scroll.verticalScrollBar().setValue(0)

    def _build_footer(self) -> QWidget:
        footer = QWidget()
        footer.setObjectName("SettingsFooter")
        footer.setFixedHeight(SETTINGS_LAYOUT["footer_height"])
        layout = QHBoxLayout(footer)
        layout.setContentsMargins(
            SETTINGS_LAYOUT["content_margin"], SPACING["sm"], SETTINGS_LAYOUT["content_margin"], SPACING["sm"]
        )
        layout.setSpacing(SPACING["sm"])

        self.reset_button = AppButton("Reset to defaults", variant=ButtonVariant.DANGER, size=ButtonSize.FIELD)
        self.reset_button.setObjectName("SettingsResetButton")
        self.reset_button.clicked.connect(self._reset)
        layout.addWidget(self.reset_button)
        layout.addStretch(1)

        self.cancel_button = AppButton("Cancel", variant=ButtonVariant.OUTLINE, size=ButtonSize.FIELD)
        self.cancel_button.setObjectName("SettingsCancelButton")
        self.cancel_button.set_min_width_token("dialog-cancel")
        self.cancel_button.clicked.connect(self.reject)
        layout.addWidget(self.cancel_button)

        self.save_button = AppButton("Save Settings", variant=ButtonVariant.PRIMARY, size=ButtonSize.FIELD)
        self.save_button.setObjectName("SettingsSaveButton")
        self.save_button.set_min_width_token("primary-action")
        self.save_button.clicked.connect(self._apply)
        layout.addWidget(self.save_button)
        return footer

    def _build_general(self) -> QWidget:
        page, column = self._page("General", "Output location and export behaviour")

        section, body = self._section("Output Location", "Configure where processed images are saved.")
        form = self._form()
        directory_row = QHBoxLayout()
        directory_row.setContentsMargins(0, 0, 0, 0)
        directory_row.setSpacing(SPACING["sm"])
        self.output_dir = QLineEdit()
        self.output_dir.setPlaceholderText("Same folder as source")
        self.output_dir.setFixedHeight(CONTROL_HEIGHT["field"])
        browse = AppButton(
            "Browse",
            icon="folder",
            variant=ButtonVariant.GHOST,
            size=ButtonSize.FIELD,
            icon_size=IconSize.SM,
        )
        browse.setFixedHeight(CONTROL_HEIGHT["field"])
        browse.clicked.connect(self._browse_output)
        directory_row.addWidget(self.output_dir, 1)
        directory_row.addWidget(browse)
        self._add_row(form, "Default output directory", directory_row, self.output_dir)
        body.addLayout(form)
        column.addWidget(section)

        section, body = self._section("Filename Settings", "Choose the suffix appended to exported filenames.")
        form = self._form()
        suffix_row = QHBoxLayout()
        suffix_row.setContentsMargins(0, 0, 0, 0)
        suffix_row.setSpacing(SPACING["sm"])
        self.filename_suffix = QLineEdit()
        self.filename_suffix.setPlaceholderText("e.g. _min")
        self.filename_suffix.setFixedHeight(CONTROL_HEIGHT["field"])
        open_output = AppButton(
            "Open output",
            icon="folder",
            variant=ButtonVariant.GHOST,
            size=ButtonSize.FIELD,
            icon_size=IconSize.SM,
        )
        open_output.setFixedHeight(CONTROL_HEIGHT["field"])
        open_output.clicked.connect(self._emit_open_output)
        suffix_row.addWidget(self.filename_suffix, 1)
        suffix_row.addWidget(open_output)
        self._add_row(form, "Filename suffix", suffix_row, self.filename_suffix)
        body.addLayout(form)
        column.addWidget(section)

        section, body = self._section("Preferences", "Remember choices and control export confirmations.")
        self.remember = self._preference("Remember last used settings")
        self.confirm_overwrite = self._preference("Confirm before overwriting existing files")
        self.completion_notification = self._preference("Show completion notifications")
        for checkbox in (self.remember, self.confirm_overwrite, self.completion_notification):
            body.addWidget(checkbox)
        column.addWidget(section)
        column.addStretch(1)
        return page

    def _build_appearance(self) -> QWidget:
        page, column = self._page("Appearance", "Theme and interface density")
        section, body = self._section("Interface", "Choose the palette and spacing used across Konverta.")
        form = self._form()
        self.theme_mode = self._combo([label for label, _ in THEME_MODES])
        self._add_row(form, "Theme", self.theme_mode)
        self.density = self._combo([label for label, _ in DENSITIES])
        self._add_row(form, "UI density", self.density)
        body.addLayout(form)
        column.addWidget(section)
        column.addStretch(1)
        return page

    def _build_compression(self) -> QWidget:
        page, column = self._page("Compression", "Defaults for new export jobs")

        section, body = self._section("Export Defaults", "Applied whenever a new batch is started.")
        form = self._form()
        self.output_format = self._combo(sorted(DESTINATION_FORMATS))
        self._add_row(form, "Default format", self.output_format)
        self.preset = self._combo(list(PRESET_QUALITIES))
        self._add_row(form, "Default preset", self.preset)
        self.quality = self._spin(1, 100, "%")
        self._add_row(form, "Default quality", self.quality)
        body.addLayout(form)
        column.addWidget(section)

        section, body = self._section("Resize", "Control output dimensions for new jobs.")
        form = self._form()
        self.resize_mode = self._combo([label for label, _ in RESIZE_MODES])
        self._add_row(form, "Resize mode", self.resize_mode)
        self.resize_width = self._spin(1, 20000)
        self._add_row(form, "Width", self.resize_width)
        self.resize_height = self._spin(1, 20000)
        self._add_row(form, "Height", self.resize_height)
        self.resize_percent = self._spin(10, 100, "%")
        self._add_row(form, "Scale", self.resize_percent)
        body.addLayout(form)
        self.lock_aspect = self._preference("Lock aspect ratio")
        body.addWidget(self.lock_aspect)
        column.addWidget(section)
        column.addStretch(1)
        return page

    def _build_processing(self) -> QWidget:
        page, column = self._page("Processing", "Concurrency and temporary files")

        section, body = self._section("Concurrency", "Limit how many images are processed at once.")
        form = self._form()
        self.max_jobs = self._spin(1, 16)
        self._add_row(form, "Maximum concurrent jobs", self.max_jobs)
        body.addLayout(form)
        column.addWidget(section)

        section, body = self._section("Temporary Files", "Choose when preview files are removed.")
        form = self._form()
        self.temp_cleanup = self._combo([label for label, _ in CLEANUP_POLICIES])
        self._add_row(form, "Temporary file cleanup", self.temp_cleanup)
        body.addLayout(form)
        column.addWidget(section)
        column.addStretch(1)
        return page

    def _build_privacy(self) -> QWidget:
        page, column = self._page("Local Privacy", "No cloud, no account, no telemetry")
        section, body = self._section("Local Processing", "Your images and preferences stay on this device.")
        notes = (
            ("shield_lock", "Images are decoded, processed, and written on this device."),
            ("link_off", "Konverta requires no account, cloud storage, or network connection."),
            ("check_circle", "Telemetry is disabled; no usage data is collected or sent."),
            ("folder", "Preferences stay in local QSettings; previews use temporary local files."),
        )
        for icon, text in notes:
            row = QHBoxLayout()
            row.setContentsMargins(0, 0, 0, 0)
            row.setSpacing(SPACING["sm"])
            glyph = GlyphLabel(icon, IconSize.SM, "primary")
            glyph.setFixedSize(20, 20)
            label = QLabel(text)
            label.setObjectName("SettingsPrivacyText")
            label.setWordWrap(True)
            row.addWidget(glyph, 0)
            row.addWidget(label, 1)
            body.addLayout(row)
        column.addWidget(section)
        column.addStretch(1)
        return page

    @staticmethod
    def _page(title: str, subtitle: str) -> tuple[QWidget, QVBoxLayout]:
        page = QWidget()
        page.setObjectName("SettingsPage")
        column = QVBoxLayout(page)
        column.setContentsMargins(
            SETTINGS_LAYOUT["content_margin"],
            SETTINGS_LAYOUT["content_margin"],
            SETTINGS_LAYOUT["content_margin"],
            SETTINGS_LAYOUT["content_margin"],
        )
        column.setSpacing(SPACING["lg"])
        heading = QLabel(title)
        heading.setObjectName("SettingsHeading")
        column.addWidget(heading)
        caption = QLabel(subtitle)
        caption.setObjectName("SettingsCaption")
        column.addWidget(caption)
        return page, column

    @staticmethod
    def _section(title: str, description: str) -> tuple[QWidget, QVBoxLayout]:
        section = QWidget()
        section.setObjectName("SettingsSection")
        column = QVBoxLayout(section)
        column.setContentsMargins(SPACING["lg"], SPACING["md"], SPACING["lg"], SPACING["md"])
        column.setSpacing(SPACING["sm"])
        heading = QLabel(title)
        heading.setObjectName("SettingsSectionTitle")
        column.addWidget(heading)
        caption = QLabel(description)
        caption.setObjectName("SettingsSectionDescription")
        caption.setWordWrap(True)
        column.addWidget(caption)
        divider = Divider()
        divider.setObjectName("SettingsSectionDivider")
        column.addWidget(divider)
        return section, column

    @staticmethod
    def _form() -> QFormLayout:
        form = QFormLayout()
        form.setLabelAlignment(Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignVCenter)
        form.setFieldGrowthPolicy(QFormLayout.FieldGrowthPolicy.ExpandingFieldsGrow)
        form.setContentsMargins(0, SPACING["xs"], 0, 0)
        form.setHorizontalSpacing(SPACING["lg"])
        form.setVerticalSpacing(SPACING["sm"])
        return form

    @staticmethod
    def _add_row(
        form: QFormLayout,
        label: str,
        field: QLayout | QWidget,
        buddy: QWidget | None = None,
    ) -> None:
        label_widget = QLabel(label)
        label_widget.setObjectName("SettingsFieldLabel")
        target = buddy if buddy is not None else (field if isinstance(field, QWidget) else None)
        if target is not None:
            label_widget.setBuddy(target)
            target.setAccessibleName(label)
        form.addRow(label_widget, field)

    @staticmethod
    def _combo(items: list[str]) -> QComboBox:
        combo = QComboBox()
        combo.addItems(items)
        combo.setFixedHeight(CONTROL_HEIGHT["field"])
        return combo

    @staticmethod
    def _spin(low: int, high: int, suffix: str = "") -> QSpinBox:
        spin = QSpinBox()
        spin.setRange(low, high)
        if suffix:
            spin.setSuffix(suffix)
        spin.setFixedHeight(CONTROL_HEIGHT["field"])
        return spin

    def _preference(self, text: str) -> AccentCheckBox:
        checkbox = AccentCheckBox(text, current_theme())
        set_property(checkbox, "role", "settings-preference")
        checkbox.setMinimumHeight(SETTINGS_LAYOUT["nav_item_height"])
        return checkbox

    def _browse_output(self) -> None:
        selected = QFileDialog.getExistingDirectory(self, "Choose default output folder", self.output_dir.text())
        if selected:
            self.output_dir.setText(selected)

    def _emit_open_output(self) -> None:
        self.open_output_requested.emit()

    def _load(self) -> None:
        settings = self._settings
        self.output_dir.setText(settings.output_directory)
        self.filename_suffix.setText(settings.filename_suffix)
        self.remember.setChecked(settings.remember_settings)
        self.confirm_overwrite.setChecked(settings.confirm_overwrite)
        self.completion_notification.setChecked(settings.completion_notification)
        self._set_combo(self.theme_mode, THEME_MODES, settings.theme)
        self._set_combo(self.density, DENSITIES, settings.density)
        self.output_format.setCurrentText(settings.output_format)
        self.preset.setCurrentText(settings.preset)
        self.quality.setValue(settings.quality)
        self._set_combo(self.resize_mode, RESIZE_MODES, str(settings.value("resize/mode")))
        self.resize_width.setValue(self._int_value("resize/width"))
        self.resize_height.setValue(self._int_value("resize/height"))
        self.resize_percent.setValue(settings._bounded_int("resize/scale_percent", 10, 100))
        self.lock_aspect.setChecked(str(settings.value("resize/lock_aspect")).lower() in {"1", "true"})
        self.max_jobs.setValue(settings.max_jobs)
        self._set_combo(self.temp_cleanup, CLEANUP_POLICIES, settings.temp_cleanup)

    def _int_value(self, key: str) -> int:
        try:
            return int(self._settings.value(key))  # type: ignore[arg-type]
        except (TypeError, ValueError):
            return 1

    @staticmethod
    def _set_combo(combo: QComboBox, options: tuple[tuple[str, str], ...], value: str) -> None:
        for index, (_, key) in enumerate(options):
            if key == value:
                combo.setCurrentIndex(index)
                return
        combo.setCurrentIndex(0)

    def _apply(self) -> None:
        if self.save_button.is_loading:
            return
        self.save_button.set_loading(True)
        values = self.values()
        try:
            self._validate(values)
        except ValueError as error:
            self.save_button.set_loading(False)
            QMessageBox.warning(self, "Invalid settings", str(error))
            return
        for key, value in values.items():
            self._settings.set_value(key, value)
        self.save_button.set_loading(False)
        self.accept()

    def _validate(self, values: dict[str, object]) -> None:
        if any(char in str(values["output/suffix"]) for char in '\\/:*?"<>|'):
            raise ValueError("Filename suffix contains invalid characters")
        if values["compression/format"] not in DESTINATION_FORMATS:
            raise ValueError("Unsupported default format")
        if values["compression/preset"] not in PRESET_QUALITIES:
            raise ValueError("Unsupported default preset")
        if not 1 <= int(values["compression/quality"]) <= 100:
            raise ValueError("Quality must be between 1 and 100")
        if values["resize/mode"] not in {key for _, key in RESIZE_MODES}:
            raise ValueError("Unsupported resize mode")
        if values["resize/mode"] == "dimensions" and (
            int(values["resize/width"]) < 1 or int(values["resize/height"]) < 1
        ):
            raise ValueError("Resize dimensions must be positive")
        if not 10 <= int(values["resize/scale_percent"]) <= 100:
            raise ValueError("Scale must be between 10% and 100%")
        if not 1 <= int(values["processing/max_jobs"]) <= 16:
            raise ValueError("Maximum concurrent jobs must be between 1 and 16")
        if values["appearance/theme"] not in {key for _, key in THEME_MODES}:
            raise ValueError("Unsupported theme mode")
        if values["appearance/density"] not in {key for _, key in DENSITIES}:
            raise ValueError("Unsupported UI density")
        if values["processing/temp_cleanup"] not in {key for _, key in CLEANUP_POLICIES}:
            raise ValueError("Unsupported temporary cleanup policy")

    def _reset(self) -> None:
        self._settings.reset()
        self._load()
