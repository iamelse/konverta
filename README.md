# Konverta

A local-first Windows desktop application for compressing, converting, resizing, and batch-processing images.

## Status

The single-window PySide6 interface is implemented. Real file import, queue
management, compression, conversion, resizing, metadata handling, output
writing, batch progress, cancellation, retry, conflict-safe filenames, output-folder
actions, metadata policies, orientation-safe previews, background processed
previews, RAW development through LibRaw, and a local-first settings dialog are
wired through workers. Processing history is still
planned.

## Documentation

- [Product Requirements Document](docs/PRD.md)
- [Functional Requirements Tracker](docs/FR-TRACKER.md)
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

`main.py` otomatis memakai `.venv` saat PySide6 hanya tersedia di sana.

## Build (Windows)

Build ini menghasilkan aplikasi onedir di `dist/Konverta/Konverta.exe` yang bisa dipakai tanpa Python,
plugin, atau dependency tambahan. `requirements.txt` tidak diubah; PyInstaller hanya dipasang saat build.

```powershell
powershell -ExecutionPolicy Bypass -File scripts\build.ps1
```

Skrip build juga menjalankan `dist/KonvertaSmokeTest/KonvertaSmokeTest.exe` untuk memastikan resource,
codec (JPEG/PNG/WebP/AVIF/HEIC), dan decoder RAW native ikut ter-bundel. Jika Inno Setup terpasang,
skrip langsung membuat installer satu file.

Pasang [Inno Setup](https://jrsoftware.org/isinfo.php) bila belum ada:

```powershell
winget install --id JRSoftware.InnoSetup -e
```

Installer memakai wizard standar, memasang aplikasi untuk semua user di Program Files, serta membuat
shortcut Start Menu dan desktop. Aplikasi langsung dibuka setelah instalasi selesai. Untuk build
aplikasi saja tanpa installer, tambahkan `-SkipInstaller`.

Hasil akhir:

- `dist\Konverta\Konverta.exe`
- `dist\Konverta-Setup-1.0.0.exe`
