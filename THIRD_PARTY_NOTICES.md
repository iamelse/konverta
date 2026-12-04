# Third-Party Notices

Konverta is built with open-source software. This file lists the runtime
components bundled in the Windows distribution and the license families that
apply to them. Copyright and full license texts remain with the upstream
projects; the links below point to their official sources.

## Runtime components

| Component | License | Project |
| --- | --- | --- |
| Qt / PySide6 | LGPL-3.0-only (GPL-2.0/3.0 alternatives) | https://www.qt.io/qt-licensing |
| Pillow | MIT-CMU (HPND) | https://python-pillow.org |
| rawpy | MIT | https://github.com/letmaik/rawpy |
| LibRaw | LGPL-2.1-only or CDDL-1.0 | https://www.libraw.org |
| pillow-heif | BSD-3-Clause | https://github.com/bigcat88/pillow_heif |
| libheif | LGPL-3.0 | https://github.com/strukturag/libheif |
| libde265 | LGPL-3.0 | https://github.com/strukturag/libde265 |
| x265 | GPL-2.0 or commercial license | https://www.x265.org |
| pillow-avif-plugin | MIT | https://github.com/fdintino/pillow-avif-plugin |
| libavif | BSD-2-Clause | https://github.com/AOMediaCodec/libavif |
| libaom | BSD-2-Clause | https://aomedia.googlesource.com/aom |
| dav1d | BSD-2-Clause | https://code.videolan.org/videolan/dav1d |
| PyInstaller bootloader | GPL-2.0-or-later with bootloader exception | https://pyinstaller.org |

The bundled Qt libraries are used under the LGPL. Konverta does not modify Qt
and links to it dynamically so the libraries can be replaced.

## Fonts and icons

| Asset | License | Project |
| --- | --- | --- |
| Inter | SIL Open Font License 1.1 | https://rsms.me/inter |
| JetBrains Mono | SIL Open Font License 1.1 | https://www.jetbrains.com/lp/mono |
| Material Symbols | Apache-2.0 | https://fonts.google.com/icons |
| SVG icon set derived from Material Symbols | Apache-2.0 | https://fonts.google.com/icons |

## Development-only tools

These tools are used to test or package the application and are not part of the
runtime image: pytest (MIT), ruff (MIT), PyInstaller (GPL-2.0-or-later with the
bootloader exception), pyvips (MIT, optional and not bundled), and PyExifTool
(GPL-3.0-or-later / BSD dual-licensed, optional and not bundled).

## Application license

Konverta is released under the MIT License. See the `LICENSE` file for the
full text. Bundled sample images are kept in the repository for testing only
and are excluded from the distribution.
