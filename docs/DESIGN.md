---
name: "Konverta Desktop System"
description: "A precision-engineered Windows desktop design system pairing neutral tonal surfaces, electric blue accents, and Inter typography for local-first image compression and conversion."
---

## Overview

Konverta is a local-first Windows 10/11 desktop utility for batch image compression, format conversion, resizing, and default metadata removal. Its interface embodies **precision minimalism**—combining the tactile clarity of modern Windows productivity tools with the technical rigor of professional photography workflow software.

Every surface is structured to keep file management, direct processed-image preview, and batch export controls immediately scannable without visual noise or cloud-oriented chrome.

## Colors

The palette anchors on an **Electric Blue** primary accent (`#2563EB` container / `#004AC6` high-contrast action) set against cool, neutral surfaces that support both **Light Mode** and **Dark Mode** seamlessly.

- **Primary & Primary Container:** Electric blue reserved strictly for primary actions ("Compress & Export", active format pills, progress indicators, and focus rings).
- **Neutral Surfaces:** Layered tonal steps (`surface-container-lowest` through `surface-container-highest`) separate the navigation rail, batch file queue, central image viewport, and right-hand inspector using subtle 1px `outline-variant` hairlines rather than heavy shadows.
- **Semantic Status:** `success` (completed files and size-reduction badges), `warning` (lossy quality cautions or large batch alerts), and `error` (unsupported file or write-permission errors) appear only on status indicators.

```yaml
colors:
  success: "#15803D"
  on-success: "#FFFFFF"
  warning: "#B45309"
  on-warning: "#FFFFFF"
  light:
    primary: "#004AC6"
    on-primary: "#FFFFFF"
    primary-container: "#2563EB"
    on-primary-container: "#EEEFFF"
    secondary: "#495C95"
    on-secondary: "#FFFFFF"
    secondary-container: "#ACBFFF"
    on-secondary-container: "#394C84"
    tertiary: "#943700"
    on-tertiary: "#FFFFFF"
    tertiary-container: "#BC4800"
    on-tertiary-container: "#FFEDE6"
    error: "#BA1A1A"
    on-error: "#FFFFFF"
    error-container: "#FFDAD6"
    on-error-container: "#93000A"
    background: "#FAF8FF"
    on-background: "#191B23"
    surface: "#FAF8FF"
    surface-dim: "#D9D9E5"
    surface-bright: "#FAF8FF"
    surface-container-lowest: "#FFFFFF"
    surface-container-low: "#F3F3FE"
    surface-container: "#EDEDF9"
    surface-container-high: "#E7E7F3"
    surface-container-highest: "#E1E2ED"
    on-surface: "#191B23"
    surface-variant: "#DFE1F4"
    on-surface-variant: "#434655"
    outline: "#737686"
    outline-variant: "#C3C6D7"
    inverse-surface: "#2E3039"
    inverse-on-surface: "#F0F0FB"
    inverse-primary: "#B4C5FF"
  dark:
    primary: "#B4C5FF"
    on-primary: "#002A78"
    primary-container: "#2563EB"
    on-primary-container: "#EEEFFF"
    secondary: "#B4C5FF"
    on-secondary: "#182D63"
    secondary-container: "#33467E"
    on-secondary-container: "#A4B6F5"
    tertiary: "#FFB596"
    on-tertiary: "#581E00"
    tertiary-container: "#BC4800"
    on-tertiary-container: "#FFEDE6"
    error: "#FFB4AB"
    on-error: "#690005"
    error-container: "#93000A"
    on-error-container: "#FFDAD6"
    background: "#11131B"
    on-background: "#E1E2ED"
    surface: "#11131B"
    surface-dim: "#11131B"
    surface-bright: "#373942"
    surface-container-lowest: "#0C0E16"
    surface-container-low: "#191B23"
    surface-container: "#1D1F27"
    surface-container-high: "#282A32"
    surface-container-highest: "#32343D"
    on-surface: "#E1E2ED"
    surface-variant: "#434655"
    on-surface-variant: "#C3C6D7"
    outline: "#8D90A0"
    outline-variant: "#434655"
    inverse-surface: "#E1E2ED"
    inverse-on-surface: "#2E3039"
    inverse-primary: "#0053DB"
```

## Typography

**Inter** handles all interface copy, panel headers, and compact desktop controls, paired with **JetBrains Mono** (`mono-*` tokens) for pixel dimensions, file sizes, compression ratios, and file paths. Every numeric readout uses `tabular-nums` so columns and comparison HUDs never jitter as values update.

```yaml
typography:
  headline-lg:
    fontFamily: "Inter"
    fontSize: 22px
    fontWeight: 600
    lineHeight: 28px
    letterSpacing: -0.3px
  headline-md:
    fontFamily: "Inter"
    fontSize: 16px
    fontWeight: 600
    lineHeight: 22px
    letterSpacing: -0.15px
  title-sm:
    fontFamily: "Inter"
    fontSize: 14px
    fontWeight: 600
    lineHeight: 20px
    letterSpacing: -0.1px
  body-md:
    fontFamily: "Inter"
    fontSize: 13px
    fontWeight: 400
    lineHeight: 18px
    letterSpacing: 0px
  body-sm:
    fontFamily: "Inter"
    fontSize: 12px
    fontWeight: 400
    lineHeight: 16px
    letterSpacing: 0px
  label-lg:
    fontFamily: "Inter"
    fontSize: 13px
    fontWeight: 500
    lineHeight: 18px
    letterSpacing: 0px
  label-md:
    fontFamily: "Inter"
    fontSize: 12px
    fontWeight: 500
    lineHeight: 16px
    letterSpacing: 0.1px
  label-sm:
    fontFamily: "Inter"
    fontSize: 11px
    fontWeight: 500
    lineHeight: 14px
    letterSpacing: 0.2px
  mono-sm:
    fontFamily: "JetBrains Mono"
    fontSize: 11px
    fontWeight: 500
    lineHeight: 15px
    letterSpacing: 0px
```

## Layout & Spacing

Konverta uses a **multi-pane desktop workstation grid** optimized for 1366×768, 1440×900, and 1920×1080 viewports:
- **Top Window Chrome & Toolbar:** Compact 40px title bar with native Windows caption controls (`Minimize`, `Maximize`, `Close`), followed by a 48px primary action bar (`Import` menu with Files/Folder modes, `Clear Completed`, theme toggle, and `Local Processing Only` status indicator).
- **Left Batch Queue (`300px`):** Scrollable file list with thumbnails, format badges, original → estimated output sizes, and per-item status.
- **Center Preview Stage (`1fr`):** Direct After-only image preview with zoom presets (`Fit`, `10%`–`400%`) and scrollbars for magnified images, plus per-file rotation buttons.
- **Right Compression Inspector (`320px`):** Compact grouped controls for Target Format, Quality Preset & Slider, Resize (Dimensions / Percentage), and RAW settings, anchored by the primary `Compress` action at the bottom. Output folder and export feedback live in the export dialog; filename suffix stays in Settings.

A 4px base grid governs all spacing so compact controls align cleanly.

```yaml
spacing:
  gutter-xs: 4px
  gutter-sm: 8px
  gutter-md: 12px
  gutter-lg: 16px
  gutter-xl: 24px
  panel-pad: 16px
  control-gap: 8px
```

## Elevation & Depth

Konverta follows a **Low-Contrast Outlines & Tonal Layers** strategy suited to Windows 11 desktop software. Panels are separated by 1px `outline-variant` borders and subtle tonal shifts (`surface-container-low` for sidebars, `surface-container-lowest` for the active preview stage and input fields). Drop shadows are omitted on docked panes and reserved solely for floating popovers, tooltips, or comparison split-handle grips.

## Shapes

Consistent, restrained corner radii keep controls crisp and technical without feeling overly soft or pill-heavy.

```yaml
rounded:
  sm: 4px
  DEFAULT: 6px
  md: 8px
  lg: 12px
  full: 9999px
```

## Motion & Micro-interaction

Interactions are immediate and mechanical. Hover, focus, and toggle transitions settle in `100ms` so batch selection and slider scrubbing feel responsive. Comparison splitters and progress bars update smoothly without decorative looping animations, and all motion honors `prefers-reduced-motion`.

```yaml
motion:
  state-change:
    duration: 100ms
    delay: 0ms
    timingFunction: ease-out
  panel-toggle:
    duration: 150ms
    delay: 0ms
    timingFunction: cubic-bezier(0.2, 0, 0, 1)
```

## Voice & Content Strategy

- **Tone:** Direct, technical, and reassuring. Never use marketing fluff or cloud-upload language. Use phrases like `"Processed locally on this PC"` and `"No files leave your device"`.
- **Capitalization:** Sentence case for all labels, toggles, and tooltips (`Filename suffix`, `Same folder as source`). Title case only for format acronyms (`JPEG`, `PNG`, `WebP`, `AVIF`, `TIFF`, `HEIC`, `ARW`).
- **Action Labels:** Explicit verb-object labels (`Import Files`, `Import Folder`, `Compress`, `Choose Output Folder`).
- **Numbers & Units:** Always use `tabular-nums` with consistent units (`2.48 MB → 412 KB`, `-83.4%`, `3840 × 2560 px`).

## Components

Component implementations live as individual HTML sticker sheet files in
`components/`. Each file contains the canonical, styled HTML components with
`<!-- COMPONENT: name -->` comment markers. Read each file before use.

- **Button** → `@components/button.html` — `button-primary`, `button-icon`, `button-with-icon`
- **Input Field** → `@components/input-field.html` — `input-field-text`, `input-field-icon`
- **Slider** → `@components/slider.html` — `slider-continuous`, `slider-discrete`, `slider-range`
- **Toggle** → `@components/toggle.html` — `toggle-standard`, `toggle-label`, `toggle-description`
- **Typography** → `@components/typography.html` — `typography-display`, `typography-body`, `typography-label`
