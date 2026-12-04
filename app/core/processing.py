"""Settings models and validation for the image processing pipeline."""

from __future__ import annotations

from dataclasses import dataclass, field
from pathlib import Path

DESTINATION_FORMATS: dict[str, str] = {
    "JPEG": ".jpg",
    "PNG": ".png",
    "WebP": ".webp",
    "AVIF": ".avif",
    "TIFF": ".tiff",
    "BMP": ".bmp",
    "HEIC": ".heic",
}

LOSSY_FORMATS = frozenset({"JPEG", "WebP", "AVIF", "HEIC"})
LOSSLESS_FORMATS = frozenset({"PNG", "TIFF", "BMP"})
TIFF_COMPRESSION = ("none", "deflate", "lzw", "packbits")
PRESET_QUALITIES = {"Smallest": 65, "Balanced": 82, "Maximum": 92}
ROTATIONS = (0, 90, 180, 270)


def rotated_size(width: int, height: int, rotation: int) -> tuple[int, int]:
    """Return image dimensions after an upright rotation is applied."""
    if rotation not in ROTATIONS:
        raise ValueError(f"Unsupported rotation: {rotation!r}")
    if rotation in (90, 270):
        return height, width
    return width, height


@dataclass(slots=True)
class ResizeOptions:
    """Resize configuration shared by every file in a batch."""

    mode: str = "dimensions"
    width: int = 3840
    height: int = 2560
    percent: int = 100
    lock_aspect: bool = True

    def validate(self) -> None:
        """Reject invalid dimensions or scale values."""
        if self.mode not in {"dimensions", "percent"}:
            raise ValueError(f"Unsupported resize mode: {self.mode!r}")
        if self.mode == "dimensions" and (self.width < 1 or self.height < 1):
            raise ValueError("Width and height must be positive")
        if not 10 <= self.percent <= 100:
            raise ValueError("Scale must be between 10% and 100%")

    def target_size(self, width: int, height: int) -> tuple[int, int]:
        """Return the requested output size, never larger than the source."""
        if width < 1 or height < 1:
            raise ValueError("Source dimensions must be positive")
        if self.mode == "percent":
            requested = (
                max(1, round(width * self.percent / 100)),
                max(1, round(height * self.percent / 100)),
            )
        elif self.lock_aspect:
            requested = (self.width, max(1, round(self.width * height / width)))
        else:
            return min(width, self.width), min(height, self.height)
        scale = min(1.0, width / requested[0], height / requested[1])
        return (
            min(width, max(1, round(requested[0] * scale))),
            min(height, max(1, round(requested[1] * scale))),
        )


RAW_WHITE_BALANCE = ("camera", "auto", "none")
RAW_COLOR_SPACES = ("sRGB", "AdobeRGB")
RAW_BIT_DEPTHS = (8, 16)


@dataclass(slots=True)
class RawOptions:
    """Simplified RAW development settings."""

    white_balance: str = "camera"
    exposure: float = 0.0
    color_space: str = "sRGB"
    bit_depth: int = 8

    def validate(self) -> None:
        """Reject unsupported RAW development values."""
        if self.white_balance not in RAW_WHITE_BALANCE:
            raise ValueError(f"Unsupported white balance: {self.white_balance!r}")
        if not -2.0 <= self.exposure <= 2.0:
            raise ValueError("Exposure must be between -2 and 2 EV")
        if self.color_space not in RAW_COLOR_SPACES:
            raise ValueError(f"Unsupported color space: {self.color_space!r}")
        if self.bit_depth not in RAW_BIT_DEPTHS:
            raise ValueError(f"Unsupported bit depth: {self.bit_depth!r}")


METADATA_POLICIES = ("all", "none", "selected")


@dataclass(slots=True)
class MetadataOptions:
    """Metadata handling shared by every file in a batch."""

    policy: str = "none"
    camera: bool = False
    date_time: bool = False
    gps: bool = False
    icc: bool = False

    def validate(self) -> None:
        """Reject an unknown metadata policy."""
        if self.policy not in METADATA_POLICIES:
            raise ValueError(f"Unsupported metadata policy: {self.policy!r}")

    def include(self, category: str) -> bool:
        """Return whether ``category`` should be preserved."""
        self.validate()
        if self.policy == "none":
            return False
        if self.policy == "all":
            return True
        if category not in {"camera", "date_time", "gps", "icc"}:
            raise ValueError(f"Unsupported metadata category: {category!r}")
        return bool(getattr(self, category))

    @property
    def preserve_exif(self) -> bool:
        """Return whether any EXIF block should be written."""
        return self.policy != "none"

    @property
    def strip_gps(self) -> bool:
        """Return whether GPS data is excluded."""
        return not self.include("gps")

    @property
    def preserve_icc(self) -> bool:
        """Return whether an ICC profile should be written."""
        return self.include("icc")


@dataclass(slots=True)
class ProcessingOptions:
    """Complete export configuration."""

    fmt: str = "WebP"
    quality: int = 82
    preset: str = "Balanced"
    png_effort: int = 6
    tiff_compression: str = "deflate"
    resize: ResizeOptions = field(default_factory=ResizeOptions)
    metadata: MetadataOptions = field(default_factory=MetadataOptions)
    raw: RawOptions = field(default_factory=RawOptions)
    rotation: int = 0

    output_dir: str = ""
    filename_suffix: str = ""
    overwrite: bool = False

    def validate(self) -> None:
        """Validate every user-editable setting before processing starts."""
        if self.fmt not in DESTINATION_FORMATS:
            raise ValueError(f"Unsupported destination format: {self.fmt!r}")
        if not 1 <= self.quality <= 100:
            raise ValueError("Quality must be between 1 and 100")
        if self.preset not in {*PRESET_QUALITIES, "Custom"}:
            raise ValueError(f"Unsupported preset: {self.preset!r}")
        if not 1 <= self.png_effort <= 9:
            raise ValueError("PNG effort must be between 1 and 9")
        if self.tiff_compression not in TIFF_COMPRESSION:
            raise ValueError(f"Unsupported TIFF compression: {self.tiff_compression!r}")
        if self.rotation not in ROTATIONS:
            raise ValueError(f"Unsupported rotation: {self.rotation!r}")
        if any(char in self.filename_suffix for char in '\\/:*?"<>|'):
            raise ValueError("Filename suffix contains invalid characters")
        self.resize.validate()
        self.metadata.validate()
        self.raw.validate()

    @property
    def extension(self) -> str:
        """Return the output extension matching :attr:`fmt`."""
        return DESTINATION_FORMATS[self.fmt]

    def output_path(self, source: Path, output_dir: str | None = None) -> Path:
        """Build a safe output path that never overwrites the source file."""
        raw_directory = output_dir if output_dir is not None else self.output_dir
        directory = Path(raw_directory).expanduser() if raw_directory else source.parent
        directory.mkdir(parents=True, exist_ok=True)
        stem = f"{source.stem}{self.filename_suffix}"
        candidate = directory / f"{stem}{self.extension}"
        if candidate.resolve() == source.resolve():
            stem += "_konverta"
            candidate = directory / f"{stem}{self.extension}"

        if self.overwrite:
            return candidate

        counter = 1
        while candidate.exists():
            candidate = directory / f"{stem}_{counter}{self.extension}"
            counter += 1
        return candidate
