# Konverta — Product Requirements Document (PRD)

| Property | Value |
| --- | --- |
| Product Name | Konverta |
| Version | 1.0.0 |
| Document Version | 1.0 |
| Product Type | Windows Desktop Application |
| Platform | Windows 10 / Windows 11 |
| Application Type | Local-first Image Processing |
| Development Language | Python |
| UI Framework | PySide6 |
| Primary Image Engine | libvips |
| RAW Processing | rawpy / LibRaw |
| Status | MVP Specification |

## 1. Product Overview

### 1.1 Introduction

Konverta is a professional Windows desktop application designed to compress, convert, resize, and manage image files locally.

The application aims to simplify image processing workflows for photographers, designers, content creators, and general computer users.

Unlike online image compression services, Konverta processes images directly on the user's computer without requiring cloud uploads, online accounts, or remote image processing.

### 1.2 Product Vision

Build a fast, reliable, easy-to-use, and privacy-focused desktop image processing application.

Konverta should provide essential image compression and conversion capabilities through a clean and professional interface.

### 1.3 Main Objectives

- Compress images while maintaining acceptable visual quality.
- Convert images between commonly used formats.
- Process multiple images in one operation.
- Support standard image formats and selected RAW formats.
- Provide simple and understandable compression settings.
- Keep all image processing local.
- Provide a modern desktop experience.
- Protect original files from accidental modification.

## 2. Target Users

### 2.1 Primary Users

**Photographers**

- Compress photography collections.
- Convert RAW files into standard formats.
- Resize images for sharing or delivery.
- Remove photographic metadata from exports by default.

**Designers**

- Optimize images for design projects.
- Convert between PNG, JPEG, WebP, and AVIF.
- Prepare assets for websites and applications.

**Content Creators**

- Reduce image sizes before uploading content.
- Batch-process images.
- Convert images into different formats.

**General Users**

- Compress personal photos.
- Convert image formats.
- Reduce storage usage.

## 3. Product Scope

### 3.1 Included in Version 1.0

The first release MUST include:

- Image compression.
- Image format conversion.
- Batch image processing.
- Drag-and-drop importing.
- File queue management.
- Image resizing.
- Compression quality settings.
- Basic image preview.
- Default metadata removal.
- Output folder and filename suffix configuration in Settings.
- Processing progress.
- Error handling.
- Local-only processing.
- Dark and light themes.

### 3.2 Excluded from Version 1.0

The following features are outside the initial release scope:

- Cloud storage integration.
- Online image processing.
- User accounts and authentication.
- AI image enhancement.
- Background removal.
- Image upscaling using AI.
- Advanced photo editing.
- Image watermarking.
- Video conversion.
- PDF conversion.
- Cloud synchronization.
- Mobile applications.

These features may be considered for future versions.

## 4. Supported Image Formats

### 4.1 Standard Formats

| Format | Input | Output | Priority |
| --- | --- | --- | --- |
| JPG / JPEG | Yes | Yes | P0 |
| PNG | Yes | Yes | P0 |
| WebP | Yes | Yes | P0 |
| BMP | Yes | Yes | P1 |
| TIFF | Yes | Yes | P1 |
| AVIF | Yes | Yes | P1 |
| HEIC / HEIF | Yes | Conditional | P1 |

Conditional means the feature is enabled only when the required encoder or decoder is available.

### 4.2 RAW Formats

Initial RAW support:

- Sony ARW.
- Other formats supported by the installed LibRaw decoder, subject to testing.

RAW files are input-only in Version 1.0.

Supported output formats:

- JPEG
- PNG
- WebP
- TIFF

RAW decoding must be performed before standard image compression or conversion.

### 4.3 Format Validation

The application MUST:

- Detect actual file format.
- Validate whether the format can be decoded.
- Detect unsupported files.
- Display useful error messages.
- Avoid silently producing corrupted output.
- Check destination encoder availability before processing.

File extension alone must not be treated as proof of the actual file format.

## 5. Functional Requirements

Implementation progress for the requirements in this section, together with
NFRs and release acceptance criteria, is tracked in
[FR-TRACKER.md](FR-TRACKER.md).

### FR-01: Image Import

**Priority:** P0

Users must be able to import images into Konverta.

#### Requirements

- Browse files using Windows file dialog.
- Import multiple files.
- Import entire folders.
- Drag and drop files into the application.
- Support supported image extensions.
- Detect unsupported files.
- Prevent duplicate entries where practical.
- Display imported files in the processing queue.

#### Acceptance Criteria

- Users can import multiple images.
- Users can import files through drag-and-drop.
- Unsupported files are identified.
- Imported files appear in the queue without freezing the UI.

### FR-02: File Queue Management

**Priority:** P0

Users must be able to manage images before processing.

#### Requirements

Display the following information:

- File thumbnail.
- Filename.
- File format.
- File size.
- Image dimensions.
- Processing status.

Users must be able to:

- Select individual files.
- Select all files.
- Remove selected files.
- Clear the queue.
- Search filenames.
- Filter by format.

#### Acceptance Criteria

- Queue updates immediately when files are added or removed.
- Removing a queue item never deletes the original file.
- File information is displayed correctly when readable.

### FR-03: Image Compression

**Priority:** P0

Users must be able to compress supported image files.

#### Requirements

Provide the following compression presets:

- Maximum Quality
- Balanced
- Smallest Size
- Custom

Provide format-aware quality controls.

For JPEG, WebP, and AVIF:

- Quality slider: 1–100.
- Display current quality value.

For PNG:

- Provide lossless optimization.
- Provide compression effort settings where supported.
- Do not expose JPEG-style lossy quality controls unless a separate lossy PNG mode is implemented.

For TIFF:

- Provide supported compression options.

The application must display estimated output size when a preview can be generated.

#### Acceptance Criteria

- Compression produces a valid output file.
- Original files remain unchanged.
- Output file size is reported.
- Compression settings are respected.
- Failed compression is reported clearly.

### FR-04: Image Format Conversion

**Priority:** P0

Users must be able to convert supported images into other supported formats.

#### Requirements

Provide destination formats:

- JPEG
- PNG
- WebP
- AVIF
- TIFF
- BMP

HEIC / HEIF output must be conditional on encoder availability.

Provide:

- Source format detection.
- Destination format selection.
- Format-specific settings.
- Output filename generation.
- Conversion status.

#### Acceptance Criteria

- Valid source files can be converted into supported destination formats.
- Unsupported conversion combinations are disabled or clearly explained.
- Output extension matches the actual output format.
- Conversion errors are reported.

### FR-05: Image Resizing

**Priority:** P0

Users must be able to resize images during compression or conversion.

#### Requirements

Provide:

- Custom width.
- Custom height.
- Percentage scaling.
- Maintain aspect ratio toggle.
- Original dimensions display.

Users must be able to resize multiple images using the same configuration.

#### Acceptance Criteria

- Output dimensions match the requested settings.
- Aspect ratio is maintained when enabled.
- Original images are not modified.
- Invalid dimensions are rejected.

### FR-06: RAW Image Processing

**Priority:** P1

Users must be able to convert supported RAW files.

#### Requirements

- Detect RAW file format.
- Read supported RAW files using LibRaw.
- Generate a standard image representation.
- Convert RAW to JPEG, PNG, WebP, or TIFF.
- Provide basic RAW development settings:
  - White balance.
  - Exposure compensation.
  - Output color space.
  - Output bit depth.
- Display a RAW format indicator in the queue.

Advanced RAW controls may be simplified in the first release.

#### Acceptance Criteria

- Supported Sony ARW files can be decoded.
- RAW conversion produces valid output.
- Unsupported RAW files produce understandable errors.
- RAW processing does not freeze the UI.

### FR-07: GIF Handling

**Status:** Removed. Animated-image formats are outside the Version 1.0 image-compression scope.

### FR-08: Metadata Management

**Priority:** P1

Exports remove all metadata by default. User-facing metadata configuration is deferred; the engine keeps explicit policies for compatibility and tests.

#### Options

- Preserve All Metadata (deferred).
- Remove All Metadata (default).
- Preserve Selected Metadata (deferred).

Metadata categories may include:

- EXIF.
- Camera information.
- Date and time.
- GPS information.
- ICC color profile.

#### Requirements

- Preserve orientation correctly.
- Avoid unexpected image rotation.
- Remove EXIF, GPS, and ICC data on every export by default.
- Report metadata handling limitations only if user-facing controls return.

#### Acceptance Criteria

- Remove-all policy is applied to every export.
- GPS removal works by default.
- Image orientation remains correct.
- EXIF and ICC stripping are tested.

### FR-09: Batch Processing

**Priority:** P0

Users must be able to process multiple images in one operation.

#### Requirements

- Process multiple files.
- Display individual file progress.
- Display overall progress.
- Display completed count.
- Display failed count.
- Display remaining count.
- Support cancellation.
- Support retry for failed files.

Processing must run outside the main UI thread.

Concurrency must be limited to avoid excessive memory consumption.

#### Acceptance Criteria

- UI remains responsive during processing.
- Progress information updates correctly.
- Cancellation is handled safely.
- One failed file does not automatically terminate the entire queue.
- Completed outputs remain available if another file fails.

### FR-10: Output Management

**Priority:** P0

Users must be able to configure where processed files are saved.

#### Requirements

- Select output directory.
- Configure default output directory.
- Support custom filename suffix.
- Prevent accidental overwriting.
- Support automatic filename conflict handling.
- Display output location.
- Provide an action to open the output folder.

Default behavior:

- Preserve original files.
- Save processed files separately.
- Never overwrite originals automatically.

#### Acceptance Criteria

- Output is saved in the selected directory.
- Original files remain unchanged.
- Filename conflicts are handled safely.
- Users can locate completed outputs easily.

### FR-11: Image Preview

**Priority:** P1

Users must be able to preview images before processing.

#### Requirements

- Display image thumbnail.
- Display original image preview.
- Display processed preview when available.
- Show original dimensions.
- Show estimated output dimensions.
- Show original file size.
- Show estimated output size.

A before-and-after comparison interface is preferred.

Preview generation must use temporary data and must not overwrite original files.

#### Acceptance Criteria

- Supported images can be previewed.
- Preview generation does not block the main UI.
- Preview errors are handled gracefully.
- Large images are scaled appropriately for display.

### FR-12: Processing History

**Priority:** P1

Users should be able to view previous processing sessions.

#### Requirements

Display:

- Processing date.
- Number of files.
- Operation type.
- Original total size.
- Output total size.
- Total space saved.
- Processing status.

History may be stored locally.

#### Acceptance Criteria

- Previous sessions can be viewed.
- History is stored locally.
- Clearing history does not delete output files.

### FR-13: Application Settings

**Priority:** P0

Users must be able to configure application preferences.

#### Settings Categories

**General:**

- Default output directory and filename suffix, with source-folder default.
- Remember last used settings.
- Confirm before overwriting.
- Completion notifications.
- Open output folder action.

**Appearance:**

- Dark theme.
- Light theme.
- Follow system theme.
- Compact or comfortable UI density.

**Compression:**

- Default preset.
- Default quality.
- Default resize behavior.

**Processing:**

- Maximum concurrent jobs.
- Temporary file cleanup.

#### Acceptance Criteria

- Settings persist after restarting the application.
- Invalid settings are rejected.
- Default settings are available when no saved configuration exists.

### FR-14: Local Privacy

**Priority:** P0

Konverta must operate as a local-first application.

#### Requirements

- Image files must not be uploaded to remote servers.
- Image processing must happen locally.
- No account is required.
- No cloud storage is required.
- No telemetry by default.
- Temporary processing files must be managed safely.
- Application settings must be stored locally.

#### Acceptance Criteria

- Core image operations work without an internet connection.
- No network connection is required for image processing.
- Original images are not transmitted externally by Konverta.

## 6. User Interface Requirements

### 6.1 Main Navigation

The application must include:

- Dashboard
- Compress
- Convert
- Processing Center
- Processing History
- Settings
- About

### 6.2 Visual Design

- Modern professional desktop interface.
- Dark and light theme.
- Inter typography.
- Electric blue primary accent.
- Consistent spacing.
- Clear visual hierarchy.
- Compact but readable file tables.
- Consistent iconography.

The UI must follow the separate DESIGN.md document.

### 6.3 Window Requirements

- Minimum size: 1100 × 700.
- Recommended design canvas: 1440 × 900.
- Resizable window.
- Support Windows 10 and Windows 11.

### 6.4 Application States

The UI must support:

- Empty state.
- Importing state.
- Ready state.
- Processing state.
- Completed state.
- Partial failure state.
- Error state.

## 7. Non-Functional Requirements

### NFR-01: Performance

- UI must remain responsive during image processing.
- Image processing must run in background workers.
- Large images must be handled without unnecessary memory duplication.
- Batch concurrency must be configurable or safely limited.

### NFR-02: Reliability

- Original files must never be overwritten by default.
- Failed operations must not leave incomplete files presented as successful output.
- File errors must be isolated.
- Temporary files must be cleaned up safely.

### NFR-03: Usability

- Common operations should require minimal steps.
- Important settings must be understandable.
- Errors must provide actionable explanations.
- Application navigation must remain consistent.

### NFR-04: Compatibility

- Windows 10 and Windows 11.
- Support standard desktop resolutions.
- Include required native dependencies in the distributed application.

### NFR-05: Privacy

- Local processing.
- No mandatory internet connection.
- No cloud dependencies.
- No image upload functionality.

### NFR-06: Accessibility

- Keyboard navigation.
- Visible focus indicators.
- Readable contrast.
- Clear status indicators.
- Tooltips for advanced controls.

## 8. Technical Architecture

### 8.1 Technology Stack

| Component | Technology |
| --- | --- |
| Programming Language | Python 3.12+ |
| UI Framework | PySide6 |
| Styling | Qt Style Sheets |
| Main Image Engine | libvips |
| Image Fallback | Pillow |
| RAW Decoder | rawpy / LibRaw |
| HEIC / HEIF | pillow-heif |
| AVIF | pillow-avif-plugin / supported codec |
| Metadata | ExifTool |
| Background Jobs | QThreadPool / QRunnable |
| Settings | QSettings |
| Testing | pytest |
| Linting | Ruff |
| Packaging | Nuitka / pyside6-deploy |

### 8.2 Architectural Principles

- Modular architecture.
- Separate UI and processing logic.
- Format-specific adapters.
- Centralized codec capability detection.
- Reusable UI components.
- Background processing.
- Local-first infrastructure.

## 9. MVP Development Priorities

Priority definitions:

- **P0:** Required for the first usable release.
- **P1:** Important for the complete v1.0 release.
- **P2:** Optional improvements or future enhancements.

### P0 — Core MVP

- Project foundation.
- Main application shell.
- Dashboard.
- File import.
- Drag and drop.
- File queue.
- JPG compression.
- PNG optimization.
- JPG / PNG conversion.
- WebP input and output.
- Basic resizing.
- Output directory management.
- Batch processing.
- Progress indicators.
- Error handling.
- Local processing.
- Settings persistence.
- Dark and light themes.

### P1 — Complete Version 1.0

- AVIF support.
- HEIC / HEIF support.
- TIFF support.
- BMP support.
- Sony ARW / supported RAW conversion.
- Metadata management.
- Before-and-after preview.
- Processing history.
- Compression presets.
- Advanced output settings.
- Windows standalone packaging.

### P2 — Future Enhancements

- Advanced RAW development controls.
- Image watermarking.
- Watch folders.
- Custom processing profiles.
- Advanced color management.
- More RAW camera formats.
- Image comparison tools.
- Additional export options.

## 10. Development Milestones

### Milestone 1 — Foundation

Deliverables:

- Python environment.
- Project structure.
- PySide6 main window.
- Design system implementation.
- Navigation shell.

### Milestone 2 — Basic Image Processing

Deliverables:

- Image import.
- File queue.
- JPG compression.
- PNG optimization.
- Basic format conversion.

### Milestone 3 — Batch Workflow

Deliverables:

- Background processing.
- Batch queue.
- Progress indicators.
- Cancellation.
- Error handling.

### Milestone 4 — Advanced Formats

Deliverables:

- WebP.
- AVIF.
- TIFF.
- HEIC / HEIF.
- RAW / ARW.

### Milestone 5 — User Experience

Deliverables:

- Preview.
- Compression profiles.
- Metadata settings.
- Processing history.
- Theme preferences.

### Milestone 6 — Release

Deliverables:

- Integration testing.
- Performance testing.
- Windows executable.
- Native dependency packaging.
- Installation testing.
- Version 1.0 release.

## 11. Testing Requirements

The application must be tested with:

**Standard Images**

- Small JPEG files.
- Large JPEG files.
- Transparent PNG files.
- Large PNG files.
- WebP files.
- AVIF files.
- TIFF files.
- BMP files.

**Special Cases**

- Corrupted images.
- Unsupported image formats.
- Files with incorrect extensions.
- Files with unusual dimensions.
- Multi-page TIFF files.
- High-resolution RAW images.
- Files with EXIF metadata are exported without EXIF.
- Files with ICC color profiles are exported without ICC data.

**Batch Testing**

- 10 images.
- 100 images.
- 500 images.

Test cases must verify:

- UI responsiveness.
- Memory usage.
- Correct output.
- Cancellation.
- Error isolation.
- Original file preservation.

## 12. Release Acceptance Criteria

Konverta Version 1.0 is considered ready when:

- Core compression and conversion workflows function correctly.
- All declared v1.0 formats have been tested for their supported input/output capabilities.
- Batch processing works without freezing the UI.
- Original files are protected.
- Exports always remove metadata by default.
- Dark and light themes are functional.
- Settings persist between sessions.
- Core features work offline.
- Errors are handled without application crashes.
- The application runs on a Windows machine without requiring a separately installed Python environment.
- Native libraries and required codecs are packaged correctly.
- Licensing and third-party notices are included.

## 13. Product Success Metrics

Initial internal targets:

- Users can complete a basic compression workflow without instructions.
- Users can add and process multiple files in one session.
- No original image is accidentally overwritten.
- Processing errors are understandable and recoverable.
- The application remains responsive during batch processing.
- All core workflows work without internet access.

Performance targets should be measured against a documented test computer and representative image samples.

## 14. Product Development Rules

These rules apply throughout development:

- Do not implement features outside this PRD without updating the scope.
- Do not mix UI code with image processing logic.
- All heavy processing must run in background workers.
- Do not overwrite original images by default.
- Do not claim support for codecs that are not available.
- Always validate output files.
- Handle errors on a per-file basis where possible.
- Keep all image processing local.
- Follow DESIGN.md for all UI implementation.
- Every feature must have a testable acceptance criterion.

## 15. Final Product Definition

Konverta Version 1.0 is a Windows desktop application that allows users to compress, convert, resize, and batch-process supported image formats locally.

The first release prioritizes:

- Reliability.
- Ease of use.
- Format compatibility.
- Processing efficiency.
- Privacy.
- Professional desktop experience.

The primary objective is to deliver a dependable local image processing tool, not an overly complicated photo editing suite.
