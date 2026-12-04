# Konverta — Architecture

## Scope

Konverta is a single-window PySide6 workstation for local image import, preview, compression,
conversion, and resizing. The UI, product name, and module names remain unchanged. All processing
is local; no source image is uploaded.

## Layers

### `app/core`
Pure configuration, validation, and shared value types:

- `config.py`: `AppSettings` backed by `QSettings`.
- `processing.py`: `ProcessingOptions`, `ResizeOptions`, `RawOptions`, `MetadataOptions`, and
  path/rotation helpers.
- `cancellation.py`: `CancelToken` and `CancelledError`, shared by services and workers.
- `transform.py`: `output_size()` plus rotation and fit-to-bounds math shared by preview,
  inspector, estimation, and export-facing displays.
- `estimation.py`: compatibility helpers delegating to `EstimationService`.
- `privacy.py`: stale temporary-directory cleanup and the local-only guarantee.
- `constants.py`: application text, icon paths, and dialog filters.

### `app/engines`
Format-specific implementation details:

- `pillow_engine.py`: decode, resize, atomic encode, and format support. Export writes to a
  temporary file in the destination directory and calls `os.replace()` only after a successful
  encode, so cancelled or failed exports do not leave partial output.
- `raw_engine.py`: full RAW decode, reduced preview decode, embedded RAW thumbnail extraction,
  and upright RAW dimension probing with `rawpy`; sensor dimensions are never reported as source
  dimensions.
- `libvips_engine.py`: retained but unused.

### `app/services`
Use cases and coordination that do not own widgets:

- `import_service.py`: path expansion and file probing.
- `import_registry.py`: normalized path keys and reservation/commit/release for duplicate-safe
  imports.
- `preview_service.py`: lightweight processed previews, deterministic cache keys, and cache
  reuse.
- `preview_scheduler.py`: priority queue and concurrency limit for preview requests.
- `compression_service.py`: per-file export orchestration and cancellation propagation.
- `estimation_service.py`: single source of truth for estimated output size.

### `app/workers`
`QRunnable` adapters around services:

- `base.py`: `WorkerSignals`, `WorkerOutcome`, `WorkerError`, and shared result dataclasses.
- `cancellation.py`: compatibility re-export of the core cancellation primitives.
- `import_worker.py`: reservation, cooperative cancellation, and lifecycle signals.
- `preview_worker.py`: token/identity request metadata and cooperative cancellation.
- `processing_worker.py`: sequential batch export with per-file progress and cancellation.

Every worker emits at most one `finished(WorkerOutcome)`, including on cancellation and failure,
so `MainWindow` has a single cleanup path.

### `app/ui`
Presentation and orchestration:

- `main_window.py`: owns the three panes, active worker references, import registry, preview
  token/identity, estimator, preview scheduler, and signal routing.
- `widgets/`: queue cards, preview pane, and reusable controls. `sidebar.py` updates existing
  cards incrementally and routes every selection change through one helper so card states and
  `selected_changed` stay consistent. `preview_pane.py` fits without enlarging small images.
- `pages/`, `dialogs/`, `icons.py`, `theme.py`, and `themes/`: inspector sections, settings,
  SVG icon rendering, and theme application.

## Main flows

### Import

`MainWindow._import_paths()` starts `ImportWorker`, which expands paths, reserves normalized keys
in `ImportRegistry`, probes each file into a `QueueFile`, commits successful keys, and releases
reserved keys on skip, error, cancellation, or shutdown. `BatchQueuePanel.add_files()` appends
only new cards; existing card widgets are preserved.

### Preview

Selection or option changes invalidate the preview token and stop the debounce timer. A new
`PreviewWorker` is submitted to `PreviewScheduler`, which prioritizes current requests and caps
concurrent previews. The dedicated preview pool runs the worker, and `PreviewService` produces a
display-neutral PNG preview from a cached lightweight source (thumbnail/raster source, draft
decode, EXIF transpose, shared rotation/resize). `MainWindow` applies a preview only when its
token and identity still match the current selection.

Processed previews are intentionally display-neutral: they show the final geometry and upright
rotation but do not reproduce target-format artifacts, encoder-specific compression, or exact
export file size. RAW previews prefer embedded thumbnails or half-size decoding for default
options.

### Export

`ProcessingWorker` calls `CompressionService.process()` for each file in the chosen export scope
(all ready files or selected files), passing the worker's cancellation checkpoint into the engine. `PillowEngine.process()` decodes, resizes, and
writes atomically through `encode_atomic()`. Per-file results update only the affected queue card;
a final `WorkerOutcome` drives progress, status, retry-failed state, and worker cleanup.

### Estimation

`EstimationService` is the only estimator used by queue cards and the toolbar summary. It honors
actual `output_bytes` when present and otherwise combines source-format, target-format, quality,
compression, rotation, and resize ratios. Compatibility helpers in `app/core/estimation.py`
delegate to the same service.

### Dimensions

Source dimensions are upright decoded dimensions: raster EXIF orientation is corrected during
probe/decode, and RAW dimensions come from oriented `rawpy` metadata without a full development
pass. Output dimensions apply the selected user rotation and resize settings through the shared
`output_size()` helper. The queue, inspector, preview header, and export result use the same
definitions.

## Cancellation and shutdown

Cancellation is cooperative: checkpoints run between files and between decode/resize/encode
stages. It never hard-kills a thread, and the current stage is allowed to finish safely. Import
cancellation is exposed through the worker/registry API only; no cancel button was added to the
import UI.

`MainWindow.closeEvent()` stops timers, clears queued previews, requests cancellation on active
workers, disconnects worker signals from the window, clears pools, and accepts the close event
without calling `waitForDone()`.

## Testing

Tests live in `tests/` and use an offscreen `QApplication` fixture. Current coverage includes:

- preview token/identity races and worker lifecycle outcomes;
- import registry reservations, concurrency, normalization, and cancellation;
- lightweight preview behavior, cache reuse, RAW reduced decode, and shared transforms;
- atomic export safety and cancellation checkpoints;
- incremental queue card reuse and shared estimation;
- preview priority/concurrency scheduling and non-blocking close;
- RAW orientation-aware dimensions and shared output-size geometry;
- deterministic selection state, signal emission, and preview fit/zoom scaling.

Run from the project root:

```powershell
.venv\Scripts\ruff.exe check app tests
.venv\Scripts\python.exe -m pytest -q tests
```

## Known limitations

- Preview images are display-neutral PNGs; they are not byte-accurate exports.
- The size estimate is a heuristic, not a dry run of the final encoder.
- Import cancellation has no visible UI control.
- Preview concurrency is fixed at two workers.
- Bitmap RAW thumbnails have no EXIF orientation tag; the reduced-decode fallback corrects aspect
  mismatches for previews.
- `libvips_engine.py` and the dashboard/convert/processing pages remain reserved for future work.
