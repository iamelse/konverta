# Konverta — Folder Structure

```text
Konverta/
│
├── main.py
├── pyproject.toml
├── requirements.txt
├── README.md
├── .gitignore
│
├── app/
│   ├── __init__.py
│   │
│   ├── core/
│   │   ├── __init__.py
│   │   ├── cancellation.py
│   │   ├── config.py
│   │   ├── constants.py
│   │   ├── estimation.py
│   │   ├── privacy.py
│   │   ├── processing.py
│   │   └── transform.py
│   │
│   ├── ui/
│   │   ├── __init__.py
│   │   ├── icons.py
│   │   ├── main_window.py
│   │   ├── theme.py
│   │   │
│   │   ├── dialogs/
│   │   │   ├── __init__.py
│   │   │   └── settings_dialog.py
│   │   │
│   │   ├── pages/
│   │   │   ├── __init__.py
│   │   │   ├── compress.py
│   │   │   ├── dashboard.py
│   │   │   ├── convert.py
│   │   │   ├── processing.py
│   │   │   └── settings.py
│   │   │
│   │   ├── widgets/
│   │   │   ├── __init__.py
│   │   │   ├── controls.py
│   │   │   ├── file_table.py
│   │   │   ├── inspector_sections.py
│   │   │   ├── preview_pane.py
│   │   │   ├── sidebar.py
│   │   │   └── toggle.py
│   │   │
│   │   └── themes/
│   │       ├── dark.qss
│   │       └── light.qss
│   │
│   ├── engines/
│   │   ├── __init__.py
│   │   ├── libvips_engine.py
│   │   ├── pillow_engine.py
│   │   └── raw_engine.py
│   │
│   ├── services/
│   │   ├── __init__.py
│   │   ├── compression_service.py
│   │   ├── conversion_service.py
│   │   ├── estimation_service.py
│   │   ├── import_registry.py
│   │   ├── import_service.py
│   │   ├── preview_scheduler.py
│   │   └── preview_service.py
│   │
│   └── workers/
│       ├── __init__.py
│       ├── base.py
│       ├── cancellation.py
│       ├── import_worker.py
│       ├── preview_worker.py
│       └── processing_worker.py
│
├── assets/
│   ├── fonts/
│   │   ├── Inter-Variable.ttf
│   │   ├── JetBrainsMono-Variable.ttf
│   │   ├── MaterialSymbolsOutlined.ttf
│   │   └── material_symbols.codepoints
│   │
│   └── samples/
│       ├── alpine_lake.jpg
│       ├── headphones.png
│       ├── facade.jpg
│       ├── portrait.jpg
│       └── banner.jpg
│
├── tests/
│   ├── conftest.py
│   ├── test_cancellation.py
│   ├── test_estimation_service.py
│   ├── test_import_registry.py
│   ├── test_import_worker.py
│   ├── test_incremental_queue.py
│   ├── test_output_dimensions.py
│   ├── test_preview_pane_scaling.py
│   ├── test_preview_race.py
│   ├── test_preview_scheduling.py
│   ├── test_preview_service.py
│   ├── test_raw_dimensions.py
│   ├── test_selection_signals.py
│   └── test_worker_lifecycle.py
│
└── docs/
    ├── PRD.md
    ├── FR-TRACKER.md
    ├── DESIGN.md
    ├── ARCHITECTURE.md
    └── folder-structure.md
```

The single-window workstation UI hosts the batch queue, processed-image preview, and
inspector panes. Import/queue management uses `services/import_service.py`,
`services/import_registry.py`, and `workers/import_worker.py`. Compression, conversion,
resizing, and metadata handling use `core/processing.py`, `engines/pillow_engine.py`,
`services/compression_service.py`, and `workers/processing_worker.py`; exports write real
files atomically and report their sizes. Batch execution reports per-file and overall
progress, supports cooperative cancellation and retry-failed, and uses conflict-safe output
paths with a configurable filename suffix.
Temporary thumbnails and display-neutral processed previews are produced by
`services/preview_service.py`, `services/preview_scheduler.py`, and
`workers/preview_worker.py`. RAW decoding uses `engines/raw_engine.py` with LibRaw via
`rawpy`. Upright source dimensions, rotated output dimensions, queue estimates, inspector labels,
and preview headers share `core/transform.py` and `services/estimation_service.py`.
Preferences are edited in `ui/dialogs/settings_dialog.py`, validated by `core/config.py`,
and applied through the UI and services. `core/privacy.py` removes stale local preview
directories and records the local-only guarantee. See `docs/ARCHITECTURE.md` for layer
responsibilities, data flows, cancellation, and known limitations.
`engines/libvips_engine.py` remains unused, and the dashboard/convert/processing pages
are reserved for future multi-page navigation. Icons are rendered from SVG assets in
`assets/icons/`; the bundled font files are retained for non-icon text use only.
