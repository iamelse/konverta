# Konverta

![Platform](https://img.shields.io/badge/platform-Windows-0078D6?logo=windows&logoColor=white)
![Python](https://img.shields.io/badge/python-3.12-3776AB?logo=python&logoColor=white)
![PySide6](https://img.shields.io/badge/PySide6-Qt-41CD52?logo=qt&logoColor=white)

A local-first Windows desktop application for compressing, converting, resizing, and batch-processing images.

![Konverta screenshot](screenshots/konverta.jpg)

## Features

- Import, queue, and batch-process images in a single window
- Compress, convert, and resize with live output estimates
- Supports JPEG, PNG, WebP, AVIF, HEIC, TIFF, and RAW via LibRaw
- Orientation-safe previews with background processing
- Metadata policies, conflict-safe filenames, and output-folder actions
- Batch progress, cancellation, retry, and a local-first settings dialog
- Local processing history with a one-click clear action
- Keyboard shortcuts and visible focus states for common actions
- Fully offline — no uploads, no telemetry

## Status

The single-window PySide6 interface is implemented. Real file import, queue
management, compression, conversion, resizing, metadata handling, output
writing, batch progress, cancellation, retry, conflict-safe filenames,
output-folder actions, orientation-safe previews, background processed
previews, RAW development through LibRaw, a local-first settings dialog, and a
local processing-history dialog are wired through workers.

Known gaps: queue cards do not show image dimensions, the PNG lossless toggle is
inert, RAW 16-bit output and ICC tagging are not honored, and the completion
notice is a tooltip rather than an OS notification.

## Deferred / Roadmap

The following features are intentionally held for a later release:

- Metadata configuration UI (exports currently strip all metadata)
- Before/after image comparison (the preview is After only)
- Preview zoom controls (the preview currently always fits)

## Documentation

- [Product Requirements Document](docs/PRD.md)
- [Functional Requirements Tracker](docs/FR-TRACKER.md)
- [Architecture](docs/ARCHITECTURE.md)
- [Design System](docs/DESIGN.md)
- [Folder Structure](docs/folder-structure.md)

## Requirements

See [requirements.txt](requirements.txt).

## Development

```bash
python -m venv .venv
.venv\Scripts\activate
pip install -r requirements.txt
python main.py
```

`main.py` automatically uses `.venv` when PySide6 is only available there.

## Build (Windows)

The build produces a onedir application at `dist/Konverta/Konverta.exe` that runs
without Python, plugins, or additional dependencies. `requirements.txt` is left
unchanged; PyInstaller is installed only during the build.

```powershell
powershell -ExecutionPolicy Bypass -File scripts\build.ps1
```

The build script also runs `dist/KonvertaSmokeTest/KonvertaSmokeTest.exe` to verify
that resources, codecs (JPEG/PNG/WebP/AVIF/HEIC), and the native RAW decoder are
bundled correctly. If Inno Setup is installed, the script also produces a
single-file installer.

Install [Inno Setup](https://jrsoftware.org/isinfo.php) if it is not available yet:

```powershell
winget install --id JRSoftware.InnoSetup -e
```

The installer uses a standard wizard, installs the application for all users in
Program Files, and creates Start Menu and desktop shortcuts. The application
launches automatically after installation. To build the application without the
installer, add `-SkipInstaller`.

Final outputs:

- `dist\Konverta\Konverta.exe`
- `dist\Konverta-Setup-1.0.0.exe`

## License

Konverta is released under the [MIT License](LICENSE). See
[THIRD_PARTY_NOTICES.md](THIRD_PARTY_NOTICES.md) for bundled third-party
components, fonts, and icons.
