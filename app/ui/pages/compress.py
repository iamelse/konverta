"""Right-hand inspector pane: format, compression, resize, and export."""

from __future__ import annotations

from collections.abc import Mapping

from PySide6.QtCore import Qt, Signal
from PySide6.QtWidgets import (
    QFrame,
    QScrollArea,
    QSizePolicy,
    QVBoxLayout,
    QWidget,
)

from app.core.constants import SPACING
from app.core.processing import MetadataOptions, ProcessingOptions
from app.ui.widgets.buttons import AppButton, ButtonSize, ButtonVariant
from app.ui.widgets.controls import Divider
from app.ui.widgets.file_table import QueueFile
from app.ui.widgets.inspector_sections import (
    CompressionSection,
    FormatSection,
    RawSection,
    ResizeSection,
)


class InspectorPanel(QWidget):
    """Collects export settings and exposes the primary export action."""

    format_changed = Signal(str)
    quality_changed = Signal(int)
    settings_changed = Signal()
    export_requested = Signal()
    export_selected_requested = Signal()
    cancel_requested = Signal()
    retry_requested = Signal()

    def __init__(
        self,
        theme: str = "dark",
        available_formats: Mapping[str, bool] | None = None,
        output_dir: str = "",
        filename_suffix: str = "",
        parent: QWidget | None = None,
    ) -> None:
        super().__init__(parent)
        self.setObjectName("RightPane")
        self.setMinimumWidth(300)
        self.setMaximumWidth(380)
        self._theme = theme
        self._output_dir = output_dir
        self._filename_suffix = filename_suffix

        root = QVBoxLayout(self)
        root.setContentsMargins(0, 0, 0, 0)
        root.setSpacing(0)
        root.addWidget(self._build_scroll(available_formats), 1)
        root.addWidget(self._build_footer())
        self._all_ready_count = 0
        self._selected_ready_count = 0
        self.set_action_state(can_export=False, running=False)

        self.format_section.format_changed.connect(self.format_changed)
        self.format_section.format_changed.connect(self.settings_changed)
        self.compression.quality_changed.connect(self.quality_changed)
        self.compression.quality_changed.connect(self.settings_changed)
        self.compression.preset_changed.connect(self.settings_changed)
        self.compression.png_effort_changed.connect(self.settings_changed)
        self.compression.tiff_compression_changed.connect(self.settings_changed)
        self.resize.settings_changed.connect(self.settings_changed)
        self.raw.settings_changed.connect(self.settings_changed)
        self.raw.setEnabled(False)

    def _build_scroll(self, available_formats: Mapping[str, bool] | None) -> QScrollArea:
        scroll = QScrollArea()
        scroll.setWidgetResizable(True)
        scroll.setFrameShape(QFrame.Shape.NoFrame)
        scroll.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)

        content = QWidget()
        column = QVBoxLayout(content)
        column.setContentsMargins(SPACING["panel"], SPACING["md"], SPACING["panel"], SPACING["md"])
        column.setSpacing(SPACING["tight"])

        self.format_section = FormatSection("WebP")
        self.compression = CompressionSection(82, self._theme)
        self.resize = ResizeSection()
        self.raw = RawSection()
        if available_formats:
            self.format_section.set_available(available_formats)

        sections = (
            self.format_section,
            self.compression,
            self.resize,
            self.raw,
        )
        for index, section in enumerate(sections):
            if index > 0:
                column.addWidget(Divider())
            column.addWidget(section)
        column.addStretch(1)
        scroll.setWidget(content)
        return scroll

    def _build_footer(self) -> QWidget:
        footer = QWidget()
        footer.setObjectName("InspectorFooter")
        footer.setSizePolicy(QSizePolicy.Policy.Preferred, QSizePolicy.Policy.Fixed)
        layout = QVBoxLayout(footer)
        layout.setContentsMargins(SPACING["panel"], SPACING["sm"], SPACING["panel"], SPACING["md"])
        layout.setSpacing(SPACING["xs"])

        self.export_button = AppButton(
            "Compress all",
            variant=ButtonVariant.PRIMARY,
            size=ButtonSize.ACTION,
        )
        self.export_button.setObjectName("ExportButton")
        self.export_button.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Fixed)
        self.export_button.setEnabled(False)
        self.export_button.clicked.connect(self.export_requested)
        layout.addWidget(self.export_button)

        self.export_selected_button = AppButton(
            "Compress selected",
            variant=ButtonVariant.GHOST,
            size=ButtonSize.COMPACT,
        )
        self.export_selected_button.setObjectName("ExportSelectedButton")
        self.export_selected_button.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Fixed)
        self.export_selected_button.setEnabled(False)
        self.export_selected_button.setHidden(True)
        self.export_selected_button.clicked.connect(self.export_selected_requested)
        layout.addWidget(self.export_selected_button)
        return footer

    @property
    def current_format(self) -> str:
        """Return the selected target format."""
        return self.format_section.current_format

    @property
    def quality(self) -> int:
        """Return the selected compression quality."""
        return self.compression.quality

    @property
    def output_directory(self) -> str:
        """Return the configured output directory."""
        return self._output_dir

    def options(self, overwrite: bool = False) -> ProcessingOptions:
        """Return a complete, validated-on-use processing configuration."""
        return ProcessingOptions(
            fmt=self.current_format,
            quality=self.quality,
            preset=self.compression.preset,
            png_effort=self.compression.png_effort,
            tiff_compression=self.compression.tiff_compression,
            resize=self.resize.options,
            metadata=MetadataOptions(),
            raw=self.raw.options,
            output_dir=self._output_dir,
            filename_suffix=self._filename_suffix,
            overwrite=overwrite,
        )

    def set_output_config(self, output_dir: str, filename_suffix: str) -> None:
        """Apply output settings restored from the settings dialog."""
        self._output_dir = output_dir
        self._filename_suffix = filename_suffix

    def set_original_dimensions(self, width: int, height: int, rotation: int = 0) -> None:
        """Update the resize section with the selected file's dimensions."""
        self.resize.set_original_dimensions(width, height, rotation)

    def set_source_info(self, file: QueueFile | None) -> None:
        """Enable source-specific controls for the selected file."""
        self.raw.setEnabled(bool(file is not None and file.is_raw))

    def set_action_state(
        self,
        *,
        can_export: bool,
        running: bool,
        can_export_selected: bool = False,
        all_count: int = 0,
        selected_count: int = 0,
        export_hint: str = "",
        selected_hint: str = "",
    ) -> None:
        """Apply consistent enabled, count, and tooltip state to both footer actions."""
        self._all_ready_count = all_count
        self._selected_ready_count = selected_count
        all_label = f"Compress all ({all_count})" if all_count else "Compress all"
        selected_label = f"Compress selected ({selected_count})" if selected_count else "Compress selected"
        self.export_button.setText(all_label)
        self.export_button.setEnabled(can_export)
        export_tooltip = export_hint or ("Compress ready files" if can_export else "No export available")
        if can_export:
            export_tooltip = f"{export_tooltip} (Ctrl+Enter)"
        self.export_button.setToolTip(export_tooltip)
        self.export_selected_button.setText(selected_label)
        self.export_selected_button.setEnabled(can_export_selected)
        self.export_selected_button.setVisible(selected_count > 0)
        selected_tooltip = selected_hint or (
            "Compress selected ready files" if can_export_selected else "Select ready files to compress"
        )
        if can_export_selected:
            selected_tooltip = f"{selected_tooltip} (Ctrl+Enter)"
        self.export_selected_button.setToolTip(selected_tooltip)

    def set_export_active(self, active: bool) -> None:
        """Toggle both export actions while a batch is running."""
        self.set_action_state(
            can_export=not active and self._all_ready_count > 0,
            can_export_selected=not active and self._selected_ready_count > 0,
            running=active,
            all_count=self._all_ready_count,
            selected_count=self._selected_ready_count,
        )

    def set_theme(self, theme: str) -> None:
        """Track the active theme for theme-aware controls."""
        self._theme = theme
        self.compression.set_theme(theme)
