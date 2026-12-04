"""Reusable inspector sections used by the right-hand settings pane."""

from __future__ import annotations

from collections.abc import Mapping

from PySide6.QtCore import Qt, Signal
from PySide6.QtGui import QIntValidator
from PySide6.QtWidgets import (
    QComboBox,
    QDoubleSpinBox,
    QFileDialog,
    QFormLayout,
    QGridLayout,
    QHBoxLayout,
    QLabel,
    QLineEdit,
    QPushButton,
    QSlider,
    QStackedWidget,
    QVBoxLayout,
    QWidget,
)

from app.core.constants import CONTROL_HEIGHT, SPACING, SUPPORTED_FORMATS
from app.core.processing import (
    LOSSY_FORMATS,
    METADATA_POLICIES,
    PRESET_QUALITIES,
    RAW_COLOR_SPACES,
    RAW_WHITE_BALANCE,
    TIFF_COMPRESSION,
    MetadataOptions,
    RawOptions,
    ResizeOptions,
    rotated_size,
)
from app.core.transform import output_size
from app.ui.icons import IconSize
from app.ui.theme import mono_font
from app.ui.widgets.controls import AccentCheckBox, GlyphLabel, IconToolButton, set_property
from app.ui.widgets.toggle import ToggleSwitch


def section_header(title: str, trailing: QWidget | None = None) -> QWidget:
    """Return a section title row with an optional trailing widget."""
    row = QWidget()
    layout = QHBoxLayout(row)
    layout.setContentsMargins(0, 0, 0, 0)
    layout.setSpacing(8)
    label = QLabel(title)
    label.setProperty("role", "title")
    layout.addWidget(label)
    layout.addStretch(1)
    if trailing is not None:
        layout.addWidget(trailing)
    return row


def _muted(text: str) -> QLabel:
    label = QLabel(text)
    label.setProperty("role", "label-sm")
    return label


def _field_label(text: str) -> QLabel:
    label = QLabel(text)
    label.setProperty("role", "label")
    return label


class FormatSection(QWidget):
    """Target format selection with encoder-aware availability."""

    format_changed = Signal(str)

    def __init__(self, current: str = "WebP", parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self._current = current
        self._buttons: dict[str, QPushButton] = {}
        self._available = dict.fromkeys(SUPPORTED_FORMATS, True)

        layout = QVBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(SPACING["tight"])
        layout.addWidget(section_header("Output Format", _muted(f"{len(SUPPORTED_FORMATS)} formats")))

        grid = QGridLayout()
        grid.setObjectName("FormatGrid")
        grid.setContentsMargins(0, 0, 0, 0)
        grid.setSpacing(SPACING["tight"])
        for index, name in enumerate(SUPPORTED_FORMATS):
            button = QPushButton(name)
            button.setMinimumHeight(CONTROL_HEIGHT["field"])
            button.setProperty("variant", "format")
            button.setCursor(Qt.CursorShape.PointingHandCursor)
            button.clicked.connect(lambda _=False, fmt=name: self.set_format(fmt))
            grid.addWidget(button, index // 4, index % 4)
            self._buttons[name] = button
        layout.addLayout(grid)
        self.set_format(current)

    @property
    def current_format(self) -> str:
        """Return the selected format name."""
        return self._current

    def set_available(self, available: Mapping[str, bool]) -> None:
        """Disable destinations without a usable encoder."""
        self._available.update(available)
        for name, button in self._buttons.items():
            enabled = self._available.get(name, False)
            button.setEnabled(enabled)
            button.setToolTip("" if enabled else f"No encoder available for {name}")
        if not self._available.get(self._current, False):
            fallback = next((name for name, enabled in self._available.items() if enabled), None)
            if fallback is not None:
                self.set_format(fallback)

    def set_format(self, name: str) -> None:
        """Select ``name`` and emit :attr:`format_changed`."""
        if name not in self._buttons:
            if name == "GIF":
                name = "WebP"
            else:
                raise ValueError(f"Unsupported format: {name!r}")
        if not self._available.get(name, True):
            return
        self._current = name
        for candidate, button in self._buttons.items():
            set_property(button, "active", candidate == name)
        self.format_changed.emit(name)


class CompressionSection(QWidget):
    """Format-aware presets, quality, PNG effort, and TIFF compression."""

    quality_changed = Signal(int)
    preset_changed = Signal(str)
    png_effort_changed = Signal(int)
    tiff_compression_changed = Signal(str)

    def __init__(
        self,
        quality: int = 82,
        theme: str = "dark",
        parent: QWidget | None = None,
    ) -> None:
        super().__init__(parent)
        self._preset_buttons: dict[str, QPushButton] = {}
        self._preset = next((name for name, value in PRESET_QUALITIES.items() if value == quality), "Custom")
        self._fmt = "WebP"
        self._theme = theme

        layout = QVBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(SPACING["tight"])
        layout.addWidget(section_header("Compression", _muted("Format-specific")))

        presets = QGridLayout()
        presets.setObjectName("PresetGrid")
        presets.setContentsMargins(0, 0, 0, 0)
        presets.setSpacing(SPACING["tight"])
        names = (*PRESET_QUALITIES, "Custom")
        for index, name in enumerate(names):
            button = QPushButton(name)
            button.setMinimumHeight(CONTROL_HEIGHT["field"])
            button.setProperty("variant", "preset")
            button.setCursor(Qt.CursorShape.PointingHandCursor)
            button.clicked.connect(lambda _=False, preset=name: self._apply_preset(preset))
            presets.addWidget(button, 0, index)
            self._preset_buttons[name] = button
        layout.addLayout(presets)

        self._stack = QStackedWidget()
        self._stack.addWidget(self._build_lossy())
        self._stack.addWidget(self._build_png())
        self._stack.addWidget(self._build_tiff())
        self._stack.addWidget(self._build_plain())
        layout.addWidget(self._stack)

        self._slider.setValue(quality)
        self._value.setText(f"{quality}%")
        self._update_preset_active()
        self.set_format(self._fmt)

    def _build_lossy(self) -> QWidget:
        panel = QWidget()
        layout = QVBoxLayout(panel)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(SPACING["tight"])

        row = QHBoxLayout()
        row.setSpacing(SPACING["tight"])
        label = _field_label("Quality")
        self._value = QLabel()
        self._value.setProperty("role", "primary")
        self._value.setFont(mono_font(11))
        row.addWidget(label)
        row.addStretch(1)
        row.addWidget(self._value)
        layout.addLayout(row)

        self._slider = QSlider(Qt.Orientation.Horizontal)
        self._slider.setRange(1, 100)
        self._slider.valueChanged.connect(self._on_slider)
        layout.addWidget(self._slider)
        return panel

    def _build_png(self) -> QWidget:
        panel = QWidget()
        layout = QVBoxLayout(panel)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(SPACING["tight"])

        self._lossless = AccentCheckBox("Lossless optimization", self._theme)
        self._lossless.setChecked(True)
        layout.addWidget(self._lossless)

        row = QHBoxLayout()
        row.addWidget(_field_label("Compression effort"))
        row.addStretch(1)
        self._effort_value = QLabel("6")
        self._effort_value.setProperty("role", "mono")
        row.addWidget(self._effort_value)
        layout.addLayout(row)

        self._effort = QSlider(Qt.Orientation.Horizontal)
        self._effort.setRange(1, 9)
        self._effort.setValue(6)
        self._effort.valueChanged.connect(lambda value: self._effort_value.setText(str(value)))
        self._effort.valueChanged.connect(self.png_effort_changed.emit)
        layout.addWidget(self._effort)
        return panel

    def _build_tiff(self) -> QWidget:
        panel = QWidget()
        layout = QVBoxLayout(panel)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(SPACING["tight"])
        layout.addWidget(_field_label("Compression"))

        labels = {"none": "None", "deflate": "Deflate", "lzw": "LZW", "packbits": "PackBits"}
        self._tiff = QComboBox()
        self._tiff.setMinimumHeight(CONTROL_HEIGHT["field"])
        for value in TIFF_COMPRESSION:
            self._tiff.addItem(labels[value], value)
        self._tiff.setCurrentText("Deflate")
        self._tiff.currentIndexChanged.connect(
            lambda index: self.tiff_compression_changed.emit(str(self._tiff.itemData(index)))
        )
        layout.addWidget(self._tiff)
        return panel

    def _build_plain(self) -> QWidget:
        panel = QWidget()
        layout = QVBoxLayout(panel)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(SPACING["tight"])
        layout.addWidget(_muted("No format-specific quality controls."))
        return panel

    @property
    def quality(self) -> int:
        """Return the current lossy quality value."""
        return self._slider.value()

    @property
    def preset(self) -> str:
        """Return the active preset name."""
        return self._preset

    @property
    def png_effort(self) -> int:
        """Return the PNG compression effort."""
        return self._effort.value()

    @property
    def tiff_compression(self) -> str:
        """Return the selected TIFF compression mode."""
        return str(self._tiff.currentData() or "deflate")

    def set_format(self, fmt: str) -> None:
        """Show the controls relevant to ``fmt``."""
        self._fmt = fmt
        if fmt in LOSSY_FORMATS:
            self._stack.setCurrentIndex(0)
        elif fmt == "PNG":
            self._stack.setCurrentIndex(1)
        elif fmt == "TIFF":
            self._stack.setCurrentIndex(2)
        else:
            self._stack.setCurrentIndex(3)
        for button in self._preset_buttons.values():
            button.setEnabled(fmt in LOSSY_FORMATS)

    def set_theme(self, theme: str) -> None:
        self._theme = theme
        self._lossless.set_theme(theme)

    def set_quality(self, value: int) -> None:
        """Set the quality from settings and emit the change."""
        value = max(1, min(100, value))
        self._slider.blockSignals(True)
        self._slider.setValue(value)
        self._slider.blockSignals(False)
        self._value.setText(f"{value}%")
        self._preset = next((name for name, preset_value in PRESET_QUALITIES.items() if preset_value == value), "Custom")
        self._update_preset_active()
        self.quality_changed.emit(value)

    def set_png_effort(self, value: int) -> None:
        """Set the PNG compression effort from settings."""
        self._effort.blockSignals(True)
        self._effort.setValue(max(1, min(9, value)))
        self._effort.blockSignals(False)
        self._effort_value.setText(str(self._effort.value()))

    def set_tiff_compression(self, value: str) -> None:
        """Set the TIFF compression mode from settings."""
        index = self._tiff.findData(value)
        if index >= 0:
            self._tiff.setCurrentIndex(index)

    def _apply_preset(self, name: str) -> None:
        if name in PRESET_QUALITIES:
            self._slider.setValue(PRESET_QUALITIES[name])
        self._preset = name
        self._update_preset_active()
        self.preset_changed.emit(name)

    def _on_slider(self, value: int) -> None:
        self._value.setText(f"{value}%")
        self._preset = "Custom"
        self._update_preset_active()
        self.quality_changed.emit(value)
        self.preset_changed.emit("Custom")

    def _update_preset_active(self) -> None:
        for name, button in self._preset_buttons.items():
            set_property(button, "active", name == self._preset)


class ResizeSection(QWidget):
    """Dimension and percentage resize controls."""

    settings_changed = Signal()

    def __init__(self, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self._locked = True
        self._original_width = 0
        self._original_height = 0
        self._rotation = 0
        self._max_width = 0
        self._max_height = 0
        self._clamped_request = False
        self._width_validator = QIntValidator(1, 100000, self)
        self._height_validator = QIntValidator(1, 100000, self)

        layout = QVBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(SPACING["tight"])

        segmented = QWidget()
        segmented.setObjectName("Segmented")
        seg_layout = QHBoxLayout(segmented)
        seg_layout.setContentsMargins(2, 2, 2, 2)
        seg_layout.setSpacing(0)
        self._px_btn = QPushButton("Dimensions")
        self._px_btn.setMinimumHeight(CONTROL_HEIGHT["segment"])
        self._px_btn.setProperty("variant", "segment")
        self._px_btn.clicked.connect(lambda: self._set_mode(0))
        self._pct_btn = QPushButton("Percent")
        self._pct_btn.setMinimumHeight(CONTROL_HEIGHT["segment"])
        self._pct_btn.setProperty("variant", "segment")
        self._pct_btn.clicked.connect(lambda: self._set_mode(1))
        seg_layout.addWidget(self._px_btn)
        seg_layout.addWidget(self._pct_btn)

        self._original_label = _muted("Original: —")
        self._output_label = _muted("Output: —")
        layout.addWidget(section_header("Resize", segmented))
        layout.addWidget(self._original_label)
        layout.addWidget(self._output_label)

        self._stack = QStackedWidget()
        self._stack.addWidget(self._build_dimensions())
        self._stack.addWidget(self._build_percentage())
        layout.addWidget(self._stack)
        self._set_mode(0)

    def _build_dimensions(self) -> QWidget:
        panel = QWidget()
        layout = QVBoxLayout(panel)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(SPACING["tight"])

        row = QHBoxLayout()
        row.setSpacing(SPACING["tight"])
        self._width = QLineEdit("3840")
        self._width.setMinimumHeight(CONTROL_HEIGHT["field"])
        self._width.setValidator(self._width_validator)
        self._width.textChanged.connect(self._on_width_changed)
        self._height = QLineEdit("2560")
        self._height.setMinimumHeight(CONTROL_HEIGHT["field"])
        self._height.setValidator(self._height_validator)
        self._height.textChanged.connect(self._on_height_changed)

        width_column = QVBoxLayout()
        width_column.setSpacing(SPACING["xs"])
        width_column.addWidget(_field_label("Width (px)"))
        width_column.addWidget(self._width)

        self._lock = IconToolButton("link", IconSize.SM, "Lock aspect ratio", 32)
        self._lock.clicked.connect(self._toggle_lock)

        height_column = QVBoxLayout()
        height_column.setSpacing(SPACING["xs"])
        height_column.addWidget(_field_label("Height (px)"))
        height_column.addWidget(self._height)

        row.addLayout(width_column, 1)
        row.addWidget(self._lock, 0, Qt.AlignmentFlag.AlignBottom)
        row.addLayout(height_column, 1)
        layout.addLayout(row)

        self._validation = QLabel("")
        self._validation.setObjectName("ResizeValidation")
        self._validation.setProperty("role", "error")
        self._validation.setWordWrap(True)
        self._validation.hide()
        layout.addWidget(self._validation)
        return panel

    def _build_percentage(self) -> QWidget:
        panel = QWidget()
        layout = QVBoxLayout(panel)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(SPACING["tight"])

        row = QHBoxLayout()
        row.setSpacing(SPACING["tight"])
        row.addWidget(_field_label("Scale factor"))
        row.addStretch(1)
        self._scale_value = QLabel("100%")
        self._scale_value.setProperty("role", "mono")
        row.addWidget(self._scale_value)
        layout.addLayout(row)

        self._scale = QSlider(Qt.Orientation.Horizontal)
        self._scale.setRange(10, 100)
        self._scale.setValue(100)
        self._scale.valueChanged.connect(self._on_scale_changed)
        layout.addWidget(self._scale)
        return panel

    @property
    def options(self) -> ResizeOptions:
        """Return the current resize configuration clamped to the source."""
        width, height = self._clamped_dimensions()
        return ResizeOptions(
            mode="dimensions" if self._stack.currentIndex() == 0 else "percent",
            width=width,
            height=height,
            percent=self._scale.value(),
            lock_aspect=self._locked,
        )

    def set_original_dimensions(self, width: int, height: int, rotation: int = 0) -> None:
        """Show source dimensions and seed locked resizing from their rotated form."""
        self._original_width = max(0, width)
        self._original_height = max(0, height)
        self._rotation = rotation
        self._max_width, self._max_height = (
            rotated_size(self._original_width, self._original_height, self._rotation)
            if self._original_width and self._original_height
            else (0, 0)
        )
        self._width_validator.setTop(max(1, self._max_width))
        self._height_validator.setTop(max(1, self._max_height))
        self._clamped_request = False
        text = f"Original: {width} × {height} px" if width and height else "Original: —"
        self._original_label.setText(text)
        if width and height and self._stack.currentIndex() == 0:
            self._clamp_dimension_fields()
        self.update_output_dimensions()

    def update_output_dimensions(self) -> None:
        """Refresh the estimated output dimensions from the current controls."""
        if not self._original_width or not self._original_height:
            self._output_label.setText("Output: —")
            self._validation.hide()
            return
        width, height = output_size(
            (self._original_width, self._original_height),
            rotation=self._rotation,
            resize=self.options,
        )
        self._output_label.setText(f"Output: {width} × {height} px")
        requested_width = self._to_int(self._width.text())
        requested_height = self._to_int(self._height.text())
        oversized = self._stack.currentIndex() == 0 and (
            self._clamped_request
            or (self._max_width and requested_width > self._max_width)
            or (self._max_height and requested_height > self._max_height)
        )
        self._validation.setText(
            "Output dimensions cannot exceed the original image dimensions." if oversized else ""
        )
        self._validation.setVisible(oversized)

    def set_options(self, options: ResizeOptions) -> None:
        """Restore resize controls from persisted settings."""
        self._set_mode(0 if options.mode == "dimensions" else 1)
        self._locked = options.lock_aspect
        self._lock.set_icon_name("link" if self._locked else "link_off")
        self._width.blockSignals(True)
        self._height.blockSignals(True)
        self._width.setText(str(options.width))
        self._height.setText(str(options.height))
        self._width.blockSignals(False)
        self._height.blockSignals(False)
        self._scale.setValue(max(10, min(100, options.percent)))
        self._clamp_dimension_fields()
        self.update_output_dimensions()

    def _clamped_dimensions(self) -> tuple[int, int]:
        width = max(1, self._to_int(self._width.text()))
        if not self._locked:
            height = max(1, self._to_int(self._height.text()))
            if self._max_width:
                width = min(width, self._max_width)
            if self._max_height:
                height = min(height, self._max_height)
            return width, height
        if self._original_width and self._original_height:
            aspect_width, aspect_height = rotated_size(
                self._original_width,
                self._original_height,
                self._rotation,
            )
            height = max(1, round(width * aspect_height / aspect_width))
        else:
            height = max(1, self._to_int(self._height.text()))
        if self._max_width and self._max_height:
            scale = min(1.0, self._max_width / width, self._max_height / height)
            width = min(self._max_width, max(1, round(width * scale)))
            height = min(self._max_height, max(1, round(height * scale)))
        return width, height

    def _clamp_dimension_fields(self) -> None:
        requested = (self._to_int(self._width.text()), self._to_int(self._height.text()))
        width, height = self._clamped_dimensions()
        self._clamped_request = requested != (width, height)
        self._width.blockSignals(True)
        self._height.blockSignals(True)
        self._width.setText(str(width))
        self._height.setText(str(height))
        self._width.blockSignals(False)
        self._height.blockSignals(False)

    def _set_mode(self, index: int) -> None:
        self._stack.setCurrentIndex(index)
        set_property(self._px_btn, "active", index == 0)
        set_property(self._pct_btn, "active", index == 1)
        self.update_output_dimensions()
        self.settings_changed.emit()

    def _toggle_lock(self) -> None:
        self._locked = not self._locked
        self._lock.set_icon_name("link" if self._locked else "link_off")
        self._lock.setToolTip("Lock aspect ratio" if self._locked else "Unlock aspect ratio")
        self.update_output_dimensions()
        self.settings_changed.emit()

    def _on_width_changed(self, text: str) -> None:
        if not self._locked or not self._original_width:
            return
        requested = self._to_int(text)
        if requested < 1:
            return
        aspect_width, aspect_height = rotated_size(self._original_width, self._original_height, self._rotation)
        width = min(requested, self._max_width or requested)
        height = min(max(1, round(width * aspect_height / aspect_width)), self._max_height or 100000)
        self._clamped_request = width != requested
        self._width.blockSignals(True)
        self._height.blockSignals(True)
        self._width.setText(str(width))
        self._height.setText(str(height))
        self._width.blockSignals(False)
        self._height.blockSignals(False)
        self.update_output_dimensions()
        self.settings_changed.emit()

    def _on_height_changed(self, text: str) -> None:
        if not self._locked or not self._original_height:
            return
        requested = self._to_int(text)
        if requested < 1:
            return
        aspect_width, aspect_height = rotated_size(self._original_width, self._original_height, self._rotation)
        height = min(requested, self._max_height or requested)
        width = min(max(1, round(height * aspect_width / aspect_height)), self._max_width or 100000)
        self._clamped_request = height != requested
        self._width.blockSignals(True)
        self._height.blockSignals(True)
        self._width.setText(str(width))
        self._height.setText(str(height))
        self._width.blockSignals(False)
        self._height.blockSignals(False)
        self.update_output_dimensions()
        self.settings_changed.emit()

    def _on_scale_changed(self, value: int) -> None:
        self._scale_value.setText(f"{value}%")
        self.update_output_dimensions()
        self.settings_changed.emit()

    @staticmethod
    def _to_int(text: str) -> int:
        try:
            return int(text)
        except ValueError:
            return 0


class MetadataSection(QWidget):
    """Metadata policy selector and category toggles."""

    settings_changed = Signal()

    def __init__(self, theme: str = "dark", parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self._toggles: list[ToggleSwitch] = []

        layout = QVBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(10)
        layout.addWidget(section_header("Metadata"))

        self.policy = QComboBox()
        self.policy.addItems(["Preserve all", "Remove all", "Preserve selected"])
        self.policy.setCurrentIndex(METADATA_POLICIES.index("selected"))
        self.policy.currentIndexChanged.connect(self._on_policy_changed)
        layout.addWidget(self.policy)

        self.camera = self._add_row(layout, "Camera information", "Make, model, lens, exposure", True, theme)
        self.date_time = self._add_row(layout, "Date and time", "Capture and modification timestamps", True, theme)
        self.gps = self._add_row(layout, "GPS location", "Coordinates and map data", False, theme)
        self.icc = self._add_row(layout, "ICC color profile", "Embedded display profile", False, theme)
        self.limitations = _muted("Metadata support depends on the output encoder.")
        self.limitations.setWordWrap(True)
        layout.addWidget(self.limitations)

        for toggle in self._toggles:
            toggle.toggled.connect(self.settings_changed)
        self._sync_enabled()

    @property
    def options(self) -> MetadataOptions:
        """Return the current metadata configuration."""
        return MetadataOptions(
            policy=METADATA_POLICIES[self.policy.currentIndex()],
            camera=self.camera.isChecked(),
            date_time=self.date_time.isChecked(),
            gps=self.gps.isChecked(),
            icc=self.icc.isChecked(),
        )

    def set_options(self, options: MetadataOptions) -> None:
        """Restore metadata controls from persisted settings."""
        self.policy.blockSignals(True)
        self.policy.setCurrentIndex(METADATA_POLICIES.index(options.policy))
        self.policy.blockSignals(False)
        for toggle, checked in (
            (self.camera, options.camera),
            (self.date_time, options.date_time),
            (self.gps, options.gps),
            (self.icc, options.icc),
        ):
            toggle.blockSignals(True)
            toggle.setChecked(checked)
            toggle.blockSignals(False)
        self._sync_enabled()

    def set_limitations(self, fmt: str) -> None:
        """Describe metadata limitations for ``fmt``."""
        if fmt == "BMP":
            self.limitations.setText(f"{fmt} cannot store embedded EXIF, GPS, or ICC metadata.")
        elif fmt in {"AVIF", "HEIC"}:
            self.limitations.setText(f"Some EXIF fields may be dropped by the {fmt} encoder.")
        else:
            self.limitations.setText("EXIF/GPS filtering and ICC preservation depend on the output encoder.")

    def _on_policy_changed(self) -> None:
        policy = METADATA_POLICIES[self.policy.currentIndex()]
        if policy in {"all", "none"}:
            for toggle in self._toggles:
                toggle.blockSignals(True)
                toggle.setChecked(policy == "all")
                toggle.blockSignals(False)
        self._sync_enabled()
        self.settings_changed.emit()

    def _sync_enabled(self) -> None:
        enabled = self.policy.currentIndex() == METADATA_POLICIES.index("selected")
        for toggle in self._toggles:
            toggle.setEnabled(enabled)

    def _add_row(
        self,
        layout: QVBoxLayout,
        title: str,
        description: str | None,
        checked: bool,
        theme: str,
    ) -> ToggleSwitch:
        row = QWidget()
        row_layout = QHBoxLayout(row)
        row_layout.setContentsMargins(0, 0, 0, 0)
        row_layout.setSpacing(12)

        text_column = QVBoxLayout()
        text_column.setSpacing(2)
        label = QLabel(title)
        label.setProperty("role", "body")
        text_column.addWidget(label)
        if description:
            text_column.addWidget(_muted(description))

        toggle = ToggleSwitch(checked, theme)
        toggle.setAccessibleName(title)
        self._toggles.append(toggle)

        row_layout.addLayout(text_column, 1)
        row_layout.addWidget(toggle, 0, Qt.AlignmentFlag.AlignTop)
        layout.addWidget(row)
        return toggle

    def set_theme(self, theme: str) -> None:
        """Update all toggles to the new theme."""
        for toggle in self._toggles:
            toggle.set_theme(theme)


class RawSection(QWidget):
    """Simplified RAW development controls."""

    settings_changed = Signal()

    def __init__(self, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        layout = QVBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(SPACING["tight"])
        layout.addWidget(section_header("RAW Development", _muted("LibRaw")))

        form = QFormLayout()
        form.setObjectName("RawForm")
        form.setContentsMargins(0, 0, 0, 0)
        form.setHorizontalSpacing(SPACING["sm"])
        form.setVerticalSpacing(SPACING["tight"])
        form.setLabelAlignment(Qt.AlignmentFlag.AlignLeft | Qt.AlignmentFlag.AlignVCenter)
        form.setFieldGrowthPolicy(QFormLayout.FieldGrowthPolicy.ExpandingFieldsGrow)

        self.white_balance = QComboBox()
        self.white_balance.addItems(["Camera", "Auto", "Neutral"])
        self.exposure = QDoubleSpinBox()
        self.exposure.setRange(-2.0, 2.0)
        self.exposure.setDecimals(1)
        self.exposure.setSingleStep(0.25)
        self.exposure.setSuffix(" EV")
        self.color_space = QComboBox()
        self.color_space.addItems(RAW_COLOR_SPACES)
        self.bit_depth = QComboBox()
        self.bit_depth.addItems(["8-bit", "16-bit"])
        for control in (self.white_balance, self.exposure, self.color_space, self.bit_depth):
            control.setMinimumHeight(CONTROL_HEIGHT["field"])

        def field_label(text: str) -> QLabel:
            label = _field_label(text)
            label.setWordWrap(False)
            return label

        form.addRow(field_label("White balance"), self.white_balance)
        form.addRow(field_label("Exposure"), self.exposure)
        form.addRow(field_label("Color space"), self.color_space)
        form.addRow(field_label("Development depth"), self.bit_depth)

        self.limitations = _muted("Encoders may write 8-bit output even with 16-bit development.")
        self.limitations.setWordWrap(True)
        form.addRow("", self.limitations)
        layout.addLayout(form)

        self.white_balance.currentIndexChanged.connect(self.settings_changed)
        self.exposure.valueChanged.connect(self.settings_changed)
        self.color_space.currentIndexChanged.connect(self.settings_changed)
        self.bit_depth.currentIndexChanged.connect(self.settings_changed)

    @property
    def options(self) -> RawOptions:
        """Return the current RAW development configuration."""
        return RawOptions(
            white_balance=RAW_WHITE_BALANCE[self.white_balance.currentIndex()],
            exposure=self.exposure.value(),
            color_space=RAW_COLOR_SPACES[self.color_space.currentIndex()],
            bit_depth=(8, 16)[self.bit_depth.currentIndex()],
        )

    def set_options(self, options: RawOptions) -> None:
        """Restore RAW controls from persisted settings."""
        self.white_balance.blockSignals(True)
        self.exposure.blockSignals(True)
        self.color_space.blockSignals(True)
        self.bit_depth.blockSignals(True)
        self.white_balance.setCurrentIndex(RAW_WHITE_BALANCE.index(options.white_balance))
        self.exposure.setValue(options.exposure)
        self.color_space.setCurrentIndex(RAW_COLOR_SPACES.index(options.color_space))
        self.bit_depth.setCurrentIndex((8, 16).index(options.bit_depth))
        self.white_balance.blockSignals(False)
        self.exposure.blockSignals(False)
        self.color_space.blockSignals(False)
        self.bit_depth.blockSignals(False)


class OutputFolderSection(QWidget):
    """Output directory, filename suffix, and output-folder action."""

    open_requested = Signal()
    settings_changed = Signal()

    def __init__(self, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        layout = QVBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(8)
        layout.addWidget(section_header("Output Folder"))

        row = QHBoxLayout()
        row.setSpacing(8)
        row.addWidget(GlyphLabel("folder", IconSize.SM, "muted"))
        self._path = QLineEdit()
        self._path.setPlaceholderText("Choose output folder")
        self._path.textChanged.connect(self._on_path_changed)
        row.addWidget(self._path, 1)
        browse = QPushButton("Browse")
        browse.clicked.connect(self._browse)
        row.addWidget(browse)
        layout.addLayout(row)

        suffix_row = QHBoxLayout()
        suffix_row.setSpacing(8)
        suffix_row.addWidget(_field_label("Filename suffix"))
        self._suffix = QLineEdit()
        self._suffix.setPlaceholderText("e.g. _optimized")
        self._suffix.textChanged.connect(self._on_suffix_changed)
        suffix_row.addWidget(self._suffix, 1)
        layout.addLayout(suffix_row)

        self._location = _muted("Output: Same folder as source")
        layout.addWidget(self._location)

        open_button = QPushButton("Open output folder")
        open_button.setProperty("variant", "ghost")
        open_button.clicked.connect(self.open_requested)
        layout.addWidget(open_button)

        hint = _muted("Originals remain untouched on disk.")
        layout.addWidget(hint)

    @property
    def path(self) -> str:
        """Return the selected output directory."""
        return self._path.text()

    @property
    def suffix(self) -> str:
        """Return the filename suffix appended before the output extension."""
        return self._suffix.text()

    def set_path(self, path: str) -> None:
        """Set the output directory text."""
        self._path.setText(path)

    def set_suffix(self, suffix: str) -> None:
        """Set the filename suffix text."""
        self._suffix.setText(suffix)

    def set_location(self, text: str) -> None:
        """Display the resolved output location."""
        self._location.setText(f"Output: {text}")

    def _on_path_changed(self, text: str) -> None:
        self.set_location(text or "Same folder as source")
        self.settings_changed.emit()

    def _on_suffix_changed(self, _text: str) -> None:
        self.settings_changed.emit()

    def _browse(self) -> None:
        directory = QFileDialog.getExistingDirectory(self, "Choose output folder", self._path.text())
        if directory:
            self._path.setText(directory)
