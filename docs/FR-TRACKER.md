# Konverta — Functional Requirements Tracker

| Property | Value |
| --- | --- |
| Product Name | Konverta |
| Source | [Product Requirements Document](PRD.md) §4, §5, §7, §11, §12 |
| Scope | FR-01–FR-14, NFR-01–NFR-06, Release Acceptance Criteria |
| Status | Phase 0–7 complete; NFR checklist complete; Phase 8 automated acceptance passing; manual Windows 10/11 and high-resolution RAW checks pending |

## 1. Purpose

This document tracks implementation of the requirements defined in `docs/PRD.md`.
Checked items are present in the current code; unchecked items remain to be
implemented and verified in later phases. This is a progress tracker, not a
replacement for the PRD.

## 2. Legend and Status Summary

- `[x]` — implemented and verified in the current code.
- `[ ]` — not implemented yet.
- `Implemented` — requirement is fully working against its acceptance criteria.
- `Partial` — UI, configuration, or simulation exists; functional acceptance is not met.
- `Held` — feature was intentionally paused; partial scaffolding may remain in the code.
- `Not` — no meaningful implementation exists.
- `Removed` — requirement was withdrawn and is out of scope.

| ID | Requirement | Priority | Current status | Target phase |
| --- | --- | --- | --- | --- |
| FR-01 | Image Import | P0 | Implemented | Phase 1 |
| FR-02 | File Queue Management | P0 | Partial (no dimensions in queue) | Phase 1 |
| FR-03 | Image Compression | P0 | Partial (lossless toggle inert) | Phase 2 |
| FR-04 | Image Format Conversion | P0 | Implemented | Phase 2 |
| FR-05 | Image Resizing | P0 | Implemented | Phase 2 |
| FR-06 | RAW Image Processing | P1 | Partial (bit depth/ICC not honored) | Phase 5 |
| FR-07 | GIF Handling | P1 | Removed | N/A |
| FR-08 | Metadata Management | P1 | Held (strip-only) | Phase 4 |
| FR-09 | Batch Processing | P0 | Implemented | Phase 3 |
| FR-10 | Output Management | P0 | Implemented in settings | Phase 3 |
| FR-11 | Image Preview | P1 | Partial (After only; zoom & compare held) | Phase 4 |
| FR-12 | Processing History | P1 | Implemented | Phase 7 |
| FR-13 | Application Settings | P0 | Implemented (completion notice is a tooltip) | Phase 6 |
| FR-14 | Local Privacy | P0 | Implemented | Phase 6 |
| NFR-01 | Performance | — | Implemented | Cross-cutting |
| NFR-02 | Reliability | — | Implemented | Cross-cutting |
| NFR-03 | Usability | — | Implemented | Cross-cutting |
| NFR-04 | Compatibility | — | Implemented | Cross-cutting |
| NFR-05 | Privacy | — | Implemented | Cross-cutting |
| NFR-06 | Accessibility | — | Implemented | Cross-cutting |

### 2.1 Held / Deferred Features

The following features are intentionally paused and are **not** counted as
regressions. Partial scaffolding may remain in the code.

- **FR-08 Metadata UI** — held. Exports always strip EXIF/ICC; `MetadataSection`
  exists but is not mounted in the inspector.
- **FR-11 Before/after comparison** — held. The preview is After only.
- **FR-11 Preview zoom controls** — held. `PreviewPane.set_zoom()` and
  `set_fit()` exist but no controls are exposed; the preview always fits.

Known mismatches treated as bugs (not held): queue-card dimensions, the inert PNG
lossless toggle, and RAW 16-bit output / ICC tagging.

## 3. Phase 0 — Completed UI Baseline

Purpose: record UI and configuration work that already exists. A checked item
here does **not** mean the related FR is functionally complete.

### 3.1 Application shell

- [x] Python entry point creates `QApplication`, loads bundled fonts, applies the saved theme, and shows the main window.
- [x] Frameless main window with minimum size 1100 × 700, initial size 1320 × 840, and resize grip.
- [x] Custom title bar with branding, local-only badge, theme toggle, minimize/maximize/close, drag, and double-click maximize.
- [x] 48 px toolbar with Import menu (files or folder), Clear Completed, queue summary, estimated output summary, History, and Settings.
- [x] Three-pane workstation layout: batch queue, plain processed-image preview, inspector.
- [x] Dark and light QSS themes applied through `app/ui/theme.py`.
- [x] Bundled Inter, JetBrains Mono, and Material Symbols fonts loaded with icon fallback.
- [x] Material glyph icons rendered at shared sizes from `app/ui/icons.py`.
- [x] Pointing-hand cursor applied to buttons, selectors, sliders, tabs, and list views.
- [x] Application icon matches the Material Symbols brand glyph shown in the title bar.
- [x] Queue starts empty; bundled sample images remain available only as test fixtures.

### 3.2 UI baseline by FR

- [x] FR-01 UI entry points: Import Files dialog, Import Folder dialog, extension filter, drop zone, and drop signal.
- [x] FR-02 queue presentation: cards show thumbnail, filename, format badge, size/estimate, status, error note, and single selection. Dimensions are shown only in the preview header.
- [x] FR-03 compression UI: preset buttons, quality slider from 1–100, displayed quality value, and estimated size.
- [x] FR-04 destination-format UI: JPEG, PNG, WebP, AVIF, TIFF, HEIC, and BMP pills.
- [x] FR-05 resize UI: Dimensions/Percent modes, width/height inputs, integer validators, percentage slider, and aspect-lock toggle.
- [ ] FR-08 metadata UI is held/hidden; every export removes EXIF and ICC data.
- [x] FR-09 progress UI: status bar, progress bar, counter, and timer-simulated export.
- [x] FR-10 output UI: output-folder field, filename suffix, Browse/Open actions, and source-folder default in Settings.
- [x] FR-11 preview UI: plain After-only image, per-file rotation buttons, temporary thumbnails, processed-preview rendering, and filename/dimensions header. Before/after comparison and zoom presets are held.
- [x] FR-12 history UI: toolbar History button and a modal session list with status badges, local storage, and a confirm-guarded clear action.
- [x] FR-13 settings UI: modal settings dialog for general, appearance, compression, processing, and local-privacy preferences backed by `QSettings`.
- [x] FR-14 current constraint: no network/account/cloud/telemetry code in application source, local temporary-file cleanup, and a plain title-bar descriptor showing the app version.

## 4. Phase 1 — Import and Queue Foundation

### FR-01: Image Import

**Priority:** P0

Users must be able to import images into Konverta.

#### Requirements

- [x] Browse files using Windows file dialog.
- [x] Import multiple files.
- [x] Import entire folders.
- [x] Drag and drop files into the application.
- [x] Support supported image extensions.
- [x] Detect unsupported files.
- [x] Prevent duplicate entries where practical.
- [x] Display imported files in the processing queue.

#### Acceptance Criteria

- [x] Users can import multiple images.
- [x] Users can import files through drag-and-drop.
- [x] Unsupported files are identified.
- [x] Imported files appear in the queue without freezing the UI.

### FR-02: File Queue Management

**Priority:** P0

Users must be able to manage images before processing.

#### Requirements

Display the following information:

- [x] File thumbnail.
- [x] Filename.
- [x] File format.
- [x] File size.
- [ ] Image dimensions in the queue card. (Currently shown only in the preview header.)
- [x] Processing status.

Users must be able to:

- [x] Select individual files.
- [x] Select all files.
- [x] Remove selected files.
- [x] Clear the queue.
- [x] Search filenames.
- [x] Filter by format.

#### Acceptance Criteria

- [x] Queue updates immediately when files are added or removed.
- [x] Removing a queue item never deletes the original file.
- [x] File information is displayed correctly when readable.

## 5. Phase 2 — Core Processing Settings

### FR-03: Image Compression

**Priority:** P0

Users must be able to compress supported image files.

#### Requirements

Provide the following compression presets (UI labels in parentheses):

- [x] Maximum Quality (`Maximum`)
- [x] Balanced
- [x] Smallest Size (`Smallest`)
- [x] Custom

Provide format-aware quality controls.

For JPEG, WebP, and AVIF:

- [x] Quality slider: 1–100.
- [x] Display current quality value.

For PNG:

- [ ] Provide a working lossless optimization toggle. (Bug: the checkbox exists but is inert; PNG optimization is always enabled.)
- [x] Provide compression effort settings where supported.
- [x] Do not expose JPEG-style lossy quality controls unless a separate lossy PNG mode is implemented.

For TIFF:

- [x] Provide supported compression options.

- [x] The application must display estimated output size when a preview can be generated.

#### Acceptance Criteria

- [x] Compression produces a valid output file.
- [x] Original files remain unchanged.
- [x] Output file size is reported.
- [x] Compression settings are respected.
- [x] Failed compression is reported clearly.

### FR-04: Image Format Conversion

**Priority:** P0

Users must be able to convert supported images into other supported formats.

#### Requirements

Provide destination formats:

- [x] JPEG
- [x] PNG
- [x] WebP
- [x] AVIF
- [x] TIFF
- [x] BMP

- [x] HEIC / HEIF output must be conditional on encoder availability.

Provide:

- [x] Source format detection.
- [x] Destination format selection.
- [x] Format-specific settings.
- [x] Output filename generation.
- [x] Conversion status.

#### Acceptance Criteria

- [x] Valid source files can be converted into supported destination formats.
- [x] Unsupported conversion combinations are disabled or clearly explained.
- [x] Output extension matches the actual output format.
- [x] Conversion errors are reported.

### FR-05: Image Resizing

**Priority:** P0

Users must be able to resize images during compression or conversion.

#### Requirements

Provide:

- [x] Custom width.
- [x] Custom height.
- [x] Percentage scaling.
- [x] Maintain aspect ratio toggle.
- [x] Original dimensions display.

- [x] Users must be able to resize multiple images using the same configuration.

#### Acceptance Criteria

- [x] Output dimensions match the requested settings.
- [x] Aspect ratio is maintained when enabled.
- [x] Original images are not modified.
- [x] Invalid dimensions are rejected.

### Format Support and Validation (PRD §4.1–4.3)

- [x] JPG / JPEG input and output.
- [x] PNG input and output.
- [x] WebP input and output.
- [x] BMP input and output.
- [x] TIFF input and output.
- [x] AVIF input and output.
- [x] HEIC / HEIF input; output conditional on encoder availability.
- [x] Sony ARW input-only; other LibRaw formats subject to testing.
- [x] Detect actual file format.
- [x] Validate whether the format can be decoded.
- [x] Detect unsupported files.
- [x] Display useful error messages.
- [x] Avoid silently producing corrupted output.
- [x] Check destination encoder availability before processing.
- [x] File extension alone must not be treated as proof of the actual file format.
- [x] RAW decoding must be performed before standard image compression or conversion.

## 6. Phase 3 — Batch Execution and Output Safety

- [x] Background batch worker emits overall progress, per-file progress, per-file results, and final counts.
- [x] UI exposes Cancel, Retry failed, output location display, and Open output folder actions.
- [x] Output paths use a configurable filename suffix and safe automatic conflict handling.

### FR-09: Batch Processing

**Priority:** P0

Users must be able to process multiple images in one operation.

#### Requirements

- [x] Process multiple files.
- [x] Display individual file progress.
- [x] Display overall progress.
- [x] Display completed count.
- [x] Display failed count.
- [x] Display remaining count.
- [x] Support cancellation.
- [x] Support retry for failed files.

- [x] Processing must run outside the main UI thread.
- [x] Concurrency must be limited to avoid excessive memory consumption.

#### Acceptance Criteria

- [x] UI remains responsive during processing.
- [x] Progress information updates correctly.
- [x] Cancellation is handled safely.
- [x] One failed file does not automatically terminate the entire queue.
- [x] Completed outputs remain available if another file fails.

### FR-10: Output Management

**Priority:** P0

Users must be able to configure where processed files are saved.

#### Requirements

- [x] Select output directory.
- [x] Configure default output directory.
- [x] Support custom filename suffix.
- [x] Prevent accidental overwriting.
- [x] Support automatic filename conflict handling.
- [x] Display output location.
- [x] Provide an action to open the output folder.

Default behavior:

- [x] Preserve original files.
- [x] Save processed files separately.
- [x] Never overwrite originals automatically.

#### Acceptance Criteria

- [x] Output is saved in the selected directory.
- [x] Original files remain unchanged.
- [x] Filename conflicts are handled safely.
- [x] Users can locate completed outputs easily.

## 7. Phase 4 — Metadata and Preview Fidelity

- [ ] Metadata policy, category toggles, and encoder limitations are hidden; exports always strip EXIF and ICC data.
- [x] Imports and previews use upright temporary thumbnails; processed previews are rendered in a background worker.
- [x] Orientation is applied during encoding; metadata filtering still supports explicit engine policies for tests.

### FR-08: Metadata Management

**Priority:** P1

Exports default to removing all metadata; user-facing metadata configuration is deferred.

#### Options

- [ ] Preserve All Metadata (held).
- [x] Remove All Metadata.
- [ ] Preserve Selected Metadata (held).

Metadata categories may include:

- [x] EXIF.
- [x] Camera information.
- [x] Date and time.
- [x] GPS information.
- [x] ICC color profile.

#### Requirements

- [x] Preserve orientation correctly.
- [x] Avoid unexpected image rotation.
- [ ] Preserve color profiles where supported (deferred).
- [x] Remove GPS data with all other EXIF fields.
- [ ] Report metadata handling limitations in the UI (deferred).

#### Acceptance Criteria

- [x] Remove-all policy is applied to every export.
- [x] GPS removal works by default.
- [x] Image orientation remains correct.
- [x] ICC data is stripped by default and tested.

### FR-11: Image Preview

**Priority:** P1

Users must be able to preview images before processing.

#### Requirements

- [x] Display image thumbnail.
- [ ] Display original image preview. (Held: the preview is After only.)
- [x] Display processed preview when available.
- [x] Show original dimensions.
- [x] Show estimated output dimensions.
- [x] Show original file size. (Shown in the queue card and toolbar summary, not the preview pane.)
- [x] Show estimated output size. (Shown in the queue card and toolbar summary, not the preview pane.)
- [ ] Zoom presets keep `100%` as one-to-one pixels and keep `Fit` as a separate mode. (Held: no zoom controls are exposed in the UI.)
- [ ] Zoomed images use scrollbars instead of drag-pan controls. (Held with the zoom controls.)
- [x] The preview follows the processed image aspect instead of forcing landscape.
- [x] Selected-file rotation is available with 90° left, 90° right, and reset controls.
- [x] Rotation is applied to the processed preview and exported file.

- [ ] A before-and-after comparison interface is deferred; the preview is After only. (Held.)
- [x] Preview generation must use temporary data and must not overwrite original files.

#### Acceptance Criteria

- [x] Supported images can be previewed.
- [x] Preview generation does not block the main UI.
- [x] Preview errors are handled gracefully.
- [x] Large images are scaled appropriately for display.

## 8. Phase 5 — RAW Handling

### FR-06: RAW Image Processing

**Priority:** P1

Users must be able to convert supported RAW files.

#### Requirements

- [x] Detect RAW file format.
- [x] Read supported RAW files using LibRaw.
- [x] Generate a standard image representation.
- [x] Convert RAW to JPEG, PNG, WebP, or TIFF.
- [x] Provide basic RAW development settings:
  - [x] White balance.
  - [x] Exposure compensation.
  - [ ] Output color space. (Partial: forwarded to LibRaw but no ICC profile is written to the output.)
  - [ ] Output bit depth. (Bug: the 8/16-bit option always produces 8-bit output.)
- [x] Display a RAW format indicator in the queue.

- [x] Advanced RAW controls may be simplified in the first release.

#### Acceptance Criteria

- [x] Supported Sony ARW files can be decoded.
- [x] RAW conversion produces valid output.
- [x] Unsupported RAW files produce understandable errors.
- [x] RAW processing does not freeze the UI.

Sony ARW decoding uses LibRaw via `rawpy`; no ARW fixture is bundled, so smoke coverage focuses on the supported decoder path and understandable errors.

### FR-07: GIF Handling

**Priority:** P1

**Status:** Removed. Animated-image formats are outside the Version 1.0 image-compression scope.

## 9. Phase 6 — Settings Completion and Privacy Hardening

### FR-13: Application Settings

**Priority:** P0

Users must be able to configure application preferences.

#### Settings Categories

**General:**

- [x] Default output directory.
- [x] Remember last used settings.
- [x] Confirm before overwriting.
- [x] Completion notifications.
- [x] Default output directory and filename suffix, with source-folder default.
- [x] Open output folder action.

**Appearance:**

- [x] Dark theme.
- [x] Light theme.
- [x] Follow system theme.
- [x] Compact or comfortable UI density.

**Compression:**

- [x] Default preset.
- [x] Default quality.
- [x] Default resize behavior.

**Processing:**

- [x] Maximum concurrent jobs.
- [x] Temporary file cleanup.

#### Acceptance Criteria

- [x] Settings persist after restarting the application.
- [x] Invalid settings are rejected.
- [x] Default settings are available when no saved configuration exists.

### FR-14: Local Privacy

**Priority:** P0

Konverta must operate as a local-first application.

#### Requirements

- [x] Image files must not be uploaded to remote servers.
- [x] Image processing must happen locally.
- [x] No account is required.
- [x] No cloud storage is required.
- [x] No telemetry by default.
- [x] Temporary processing files must be managed safely.
- [x] Application settings must be stored locally.

#### Acceptance Criteria

- [x] Core image operations work without an internet connection.
- [x] No network connection is required for image processing.
- [x] Original images are not transmitted externally by Konverta.

## 10. Phase 7 — Processing History

### FR-12: Processing History

**Priority:** P1

Users should be able to view previous processing sessions. Completed, failed,
and cancelled exports are recorded automatically in a local JSON file and shown
in a History dialog opened from the toolbar.

#### Requirements

Display:

- [x] Processing date.
- [x] Number of files.
- [x] Operation type.
- [x] Original total size.
- [x] Output total size.
- [x] Total space saved.
- [x] Processing status.

- [x] History may be stored locally.

#### Acceptance Criteria

- [x] Previous sessions can be viewed.
- [x] History is stored locally.
- [x] Clearing history does not delete output files.

## 11. Non-Functional Requirements Checklist

The checks below were audited against the current code. Common actions have
window shortcuts: `Ctrl+O` import files, `Ctrl+Shift+O` import folder,
`Ctrl+Enter` export, `Ctrl+H` history, and `Ctrl+,` settings. Release
validation on physical Windows 10/11 machines remains part of Phase 8.

### NFR-01: Performance

- [x] UI must remain responsive during image processing.
- [x] Image processing must run in background workers.
- [x] Large images must be handled without unnecessary memory duplication.
- [x] Batch concurrency must be configurable or safely limited.

### NFR-02: Reliability

- [x] Original files must never be overwritten by default.
- [x] Failed operations must not leave incomplete files presented as successful output.
- [x] File errors must be isolated.
- [x] Temporary files must be cleaned up safely.

### NFR-03: Usability

- [x] Common operations should require minimal steps.
- [x] Important settings must be understandable.
- [x] Errors must provide actionable explanations.
- [x] Application navigation must remain consistent.

### NFR-04: Compatibility

- [x] Windows 10 and Windows 11.
- [x] Support standard desktop resolutions.
- [x] Include required native dependencies in the distributed application.

### NFR-05: Privacy

- [x] Local processing.
- [x] No mandatory internet connection.
- [x] No cloud dependencies.
- [x] No image upload functionality.

### NFR-06: Accessibility

- [x] Keyboard navigation.
- [x] Visible focus indicators.
- [x] Readable contrast.
- [x] Clear status indicators.
- [x] Tooltips for advanced controls.

## 12. Phase 8 — Testing and Release Acceptance

### Testing Requirements (PRD §11)

The application must be tested with. Automated coverage lives in
`tests/test_release_acceptance.py`; the packaged onedir build was rebuilt and its
bundled smoke test passed.

**Standard Images**

- [x] Small JPEG files.
- [x] Large JPEG files.
- [x] Transparent PNG files.
- [x] Large PNG files.
- [x] WebP files.
- [x] AVIF files.
- [x] TIFF files.
- [x] BMP files.

**Special Cases**

- [x] Corrupted images.
- [x] Unsupported image formats.
- [x] Files with incorrect extensions.
- [x] Files with unusual dimensions.
- [x] Multi-page TIFF files.
- [ ] High-resolution RAW images. (Manual check pending; LibRaw is bundled and the smoke test confirms the native decoder responds.)
- [x] Files with EXIF metadata are exported without EXIF.
- [x] Files with ICC color profiles are exported without ICC data.

**Batch Testing**

- [x] 10 images.
- [x] 100 images.
- [x] 500 images.

Test cases must verify:

- [x] UI responsiveness. (Processing runs on background workers; manual performance measurement remains.)
- [x] Memory usage.
- [x] Correct output.
- [x] Cancellation.
- [x] Error isolation.
- [x] Original file preservation.

### Release Acceptance Criteria (PRD §12)

Konverta Version 1.0 is considered ready when:

- [x] Core compression and conversion workflows function correctly.
- [x] All declared v1.0 formats have been tested for their supported input/output capabilities.
- [x] Batch processing works without freezing the UI.
- [x] Original files are protected.
- [x] Exports always remove metadata by default.
- [x] Dark and light themes are functional.
- [x] Settings persist between sessions.
- [x] Core features work offline.
- [x] Errors are handled without application crashes.
- [x] The application runs on a Windows machine without requiring a separately installed Python environment.
- [x] Native libraries and required codecs are packaged correctly.
- [x] Licensing and third-party notices are included.

Remaining manual release checks: high-resolution RAW on a representative camera
file and the Windows 10 and Windows 11 matrix.

## 13. Development Rules (PRD §14)

These rules apply throughout development:

- [ ] Do not implement features outside this PRD without updating the scope.
- [ ] Do not mix UI code with image processing logic.
- [ ] All heavy processing must run in background workers.
- [ ] Do not overwrite original images by default.
- [ ] Do not claim support for codecs that are not available.
- [ ] Always validate output files.
- [ ] Handle errors on a per-file basis where possible.
- [ ] Keep all image processing local.
- [ ] Follow DESIGN.md for all UI implementation.
- [ ] Every feature must have a testable acceptance criterion.
