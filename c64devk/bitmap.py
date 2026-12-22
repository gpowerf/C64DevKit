"""C64 bitmap-mode image conversion (multicolor and hires).

Converts ordinary PNG/JPG artwork into data tables for the VIC-II bitmap
modes:

- Multicolor bitmap: 160x200 fat pixels (320x200 physical), 8 KB
  cell-major bitmap, 1000-byte screen RAM table, 1000-byte colour RAM
  table.  A fixed global background colour (default 0/black) plus up to
  three additional palette colours are chosen per 8x8 cell:
  bit-pair 00 = background ($D021), 01 = screen high nibble,
  10 = screen low nibble, 11 = colour RAM low nibble.
- Hires bitmap: 320x200 physical pixels, 8 KB cell-major bitmap and
  1000-byte screen RAM table.  Two colours are chosen per 8x8 cell:
  bit 1 = screen high nibble, bit 0 = screen low nibble (colour RAM is
  not used in hires bitmap mode).

The optional ordered dither uses an 8x8 Bayer matrix within each cell's
chosen palette; a detail mask attenuates dithering around edges/text so
smooth gradients blend while sharp artwork stays crisp.
"""
from __future__ import annotations

import re
from dataclasses import dataclass
from functools import lru_cache
from itertools import combinations
from pathlib import Path
from typing import Iterable, Sequence

import numpy as np
from PIL import Image, ImageEnhance, ImageFilter

# C64 palette RGB approximations (same order as games/starsystemrescue).
C64_PALETTE: tuple[tuple[int, int, int], ...] = (
    (0, 0, 0), (255, 255, 255), (136, 57, 50), (103, 182, 189),
    (139, 63, 150), (85, 160, 73), (64, 49, 141), (191, 206, 114),
    (139, 84, 41), (87, 66, 0), (184, 111, 100), (111, 111, 111),
    (154, 154, 154), (149, 233, 128), (120, 105, 197), (149, 149, 149),
)

MULTICOLOR_SIZE = (160, 200)
HIRES_SIZE = (320, 200)
CELLS_W, CELLS_H = 40, 25
BITMAP_BYTES = 8000
SCREEN_BYTES = 1000
COLOR_BYTES = 1000

DITHER_MODES = ("ordered", "none")
IMAGE_MODES = ("multicolor", "hires")
OUTPUT_FORMATS = ("bin", "inc", "both")

BAYER8 = np.array([
    [0, 32, 8, 40, 2, 34, 10, 42],
    [48, 16, 56, 24, 50, 18, 58, 26],
    [12, 44, 4, 36, 14, 46, 6, 38],
    [60, 28, 52, 20, 62, 30, 54, 22],
    [3, 35, 11, 43, 1, 33, 9, 41],
    [51, 19, 59, 27, 49, 17, 57, 25],
    [15, 47, 7, 39, 13, 45, 5, 37],
    [63, 31, 55, 23, 61, 29, 53, 21],
], dtype=np.float32)

DEFAULT_DITHER_STRENGTH = 70.0


class BitmapError(ValueError):
    """Invalid input or conversion option for a bitmap image."""


@dataclass
class BitmapResult:
    """Converted bitmap data and a native-resolution preview."""

    mode: str
    width: int          # logical pixels (160 multicolor, 320 hires)
    height: int         # 200
    bitmap: bytes       # 8000 bytes, cell-major
    screen: bytes       # 1000 bytes, screen RAM attributes
    color: bytes | None  # 1000 bytes for multicolor, None for hires
    preview: Image.Image  # 320x200 physical RGB preview
    max_colors_per_cell: int
    full_cells: int     # cells using all available colours (4 or 2)
    colors_used: tuple[int, ...]
    background: int | None = None

    @property
    def physical_width(self) -> int:
        return 320


def _palette_array() -> np.ndarray:
    return np.array(C64_PALETTE, dtype=np.float32)


@lru_cache(maxsize=16)
def _multicolor_combos(background: int) -> np.ndarray:
    others = [i for i in range(16) if i != background]
    return np.array(
        [(background, a, b, c) for a, b, c in combinations(others, 3)],
        dtype=np.int32,
    )


@lru_cache(maxsize=1)
def _hires_combos() -> np.ndarray:
    return np.array(list(combinations(range(16), 2)), dtype=np.int32)


def _detail_mask(src: np.ndarray) -> np.ndarray:
    """Per-pixel 0..1 detail factor: 0 = smooth gradient, 1 = edge/text."""
    lum = src @ np.array([0.299, 0.587, 0.114], dtype=np.float32)
    lum_img = Image.fromarray(np.clip(lum, 0, 255).astype(np.uint8))
    blurred = np.asarray(lum_img.filter(ImageFilter.GaussianBlur(1.8)),
                         dtype=np.float32)
    detail = np.abs(lum - blurred) / 40.0
    detail_img = Image.fromarray(np.clip(detail * 255, 0, 255).astype(np.uint8))
    detail = np.asarray(detail_img.filter(ImageFilter.GaussianBlur(1.2)),
                        dtype=np.float32) / 255.0
    return np.clip(detail * 1.6, 0, 1)


def _dither_offset(src: np.ndarray, dither: str, strength: float,
                   use_detail_mask: bool) -> np.ndarray:
    """Scalar per-pixel dither perturbation (broadcast across channels)."""
    if dither == "none" or strength <= 0:
        return np.zeros(src.shape[:2], dtype=np.float32)
    h, w = src.shape[:2]
    threshold = (BAYER8[np.arange(h)[:, None] % 8,
                        np.arange(w)[None, :] % 8] / 64.0 - 0.5)
    if use_detail_mask:
        scale = 1.0 - _detail_mask(src)
    else:
        scale = np.ones((h, w), dtype=np.float32)
    return threshold * strength * scale


def validate_crop(crop: Sequence[int] | None, width: int, height: int
                  ) -> tuple[int, int, int, int] | None:
    if crop is None:
        return None
    if len(crop) != 4:
        raise BitmapError("crop must be four integers: x0,y0,x1,y1")
    x0, y0, x1, y1 = (int(v) for v in crop)
    if not (0 <= x0 < x1 <= width and 0 <= y0 < y1 <= height):
        raise BitmapError(
            f"crop ({x0},{y0},{x1},{y1}) is outside image bounds "
            f"{width}x{height} or empty")
    return x0, y0, x1, y1


def parse_crop(values: str | Iterable[str] | Iterable[int]) -> tuple[int, int, int, int]:
    """Parse a crop from 'x0,y0,x1,y1' or four tokens/ints."""
    if isinstance(values, str):
        tokens = [t for t in re.split(r"[\s,]+", values.strip()) if t]
    else:
        tokens = []
        for value in values:
            if isinstance(value, str):
                tokens.extend(t for t in re.split(r"[\s,]+", value.strip()) if t)
            else:
                tokens.append(str(value))
    if len(tokens) != 4:
        raise BitmapError("crop must be four integers: x0,y0,x1,y1")
    try:
        numbers = [int(t, 0) for t in tokens]
    except ValueError as exc:
        raise BitmapError("crop values must be integers") from exc
    return tuple(numbers)  # type: ignore[return-value]


def load_scene(source: Path | str, size: tuple[int, int],
               crop: Sequence[int] | None = None,
               saturation: float = 1.0, contrast: float = 1.0) -> Image.Image:
    """Open, optionally crop, resize, and colour-adjust an image."""
    path = Path(source)
    if not path.exists():
        raise BitmapError(f"input image not found: {path}")
    if saturation <= 0:
        raise BitmapError("saturation must be > 0")
    if contrast <= 0:
        raise BitmapError("contrast must be > 0")
    try:
        img = Image.open(path).convert("RGB")
    except OSError as exc:
        raise BitmapError(f"could not open image '{path}': {exc}") from exc
    bounds = validate_crop(crop, img.width, img.height)
    if bounds is not None:
        img = img.crop(bounds)
    img = img.resize(size, Image.Resampling.LANCZOS)
    if saturation != 1.0:
        img = ImageEnhance.Color(img).enhance(saturation)
    if contrast != 1.0:
        img = ImageEnhance.Contrast(img).enhance(contrast)
    return img


def _stats(out_idx: np.ndarray, cell_w: int, cell_h: int,
           full_size: int) -> tuple[int, int, tuple[int, ...]]:
    max_colors = 0
    full_cells = 0
    used: set[int] = set()
    for cr in range(CELLS_H):
        for cc in range(CELLS_W):
            cell = out_idx[cr * 8:(cr + 1) * 8, cc * cell_w:(cc + 1) * cell_w]
            uniq = np.unique(cell)
            count = int(len(uniq))
            max_colors = max(max_colors, count)
            if count == full_size:
                full_cells += 1
            used.update(int(v) for v in uniq)
    return max_colors, full_cells, tuple(sorted(used))


def convert_multicolor(image: Image.Image, background: int = 0,
                       dither: str = "ordered",
                       dither_strength: float = DEFAULT_DITHER_STRENGTH,
                       detail_mask: bool = True) -> BitmapResult:
    """Quantise a 160x200 image to C64 multicolor bitmap data."""
    if not 0 <= background <= 15:
        raise BitmapError("background colour must be 0-15")
    if dither not in DITHER_MODES:
        raise BitmapError(f"dither must be one of {', '.join(DITHER_MODES)}")
    if dither_strength < 0:
        raise BitmapError("dither strength must be >= 0")
    if image.size != MULTICOLOR_SIZE:
        image = image.resize(MULTICOLOR_SIZE, Image.Resampling.LANCZOS)

    palette = _palette_array()
    combos = _multicolor_combos(background)
    src = np.asarray(image, dtype=np.float32)
    offset = _dither_offset(src, dither, dither_strength, detail_mask)
    out_idx = np.zeros((MULTICOLOR_SIZE[1], MULTICOLOR_SIZE[0]), dtype=np.int32)
    bitmap = bytearray()
    screen = bytearray()
    color = bytearray()

    for cr in range(CELLS_H):
        for cc in range(CELLS_W):
            block = src[cr * 8:(cr + 1) * 8,
                        cc * 4:(cc + 1) * 4].reshape(-1, 3)
            dist = ((block[:, None, :] - palette[None, :, :]) ** 2).sum(axis=2)
            costs = dist[:, combos].min(axis=2).sum(axis=0)
            chosen = combos[int(np.argmin(costs))]
            pal4 = palette[chosen]
            pix = block + offset[cr * 8:(cr + 1) * 8,
                                 cc * 4:(cc + 1) * 4].reshape(-1, 1)
            picks = ((pix[:, None, :] - pal4[None, :, :]) ** 2).sum(axis=2).argmin(axis=1)
            picks2 = picks.reshape(8, 4)
            for ly in range(8):
                byte = 0
                for lx in range(4):
                    byte |= int(picks2[ly, lx]) << (6 - 2 * lx)
                bitmap.append(byte)
            screen.append((int(chosen[1]) << 4) | int(chosen[2]))
            color.append(int(chosen[3]))
            out_idx[cr * 8:(cr + 1) * 8,
                    cc * 4:(cc + 1) * 4] = chosen[picks].reshape(8, 4)

    rgb = palette[out_idx].astype(np.uint8)
    preview = Image.fromarray(np.repeat(rgb, 2, axis=1), "RGB")
    max_colors, full_cells, used = _stats(out_idx, 4, 8, full_size=4)
    return BitmapResult(
        mode="multicolor",
        width=MULTICOLOR_SIZE[0],
        height=MULTICOLOR_SIZE[1],
        bitmap=bytes(bitmap),
        screen=bytes(screen),
        color=bytes(color),
        preview=preview,
        max_colors_per_cell=max_colors,
        full_cells=full_cells,
        colors_used=used,
        background=background,
    )


def convert_hires(image: Image.Image, dither: str = "ordered",
                  dither_strength: float = DEFAULT_DITHER_STRENGTH,
                  detail_mask: bool = True) -> BitmapResult:
    """Quantise a 320x200 image to C64 hires bitmap data."""
    if dither not in DITHER_MODES:
        raise BitmapError(f"dither must be one of {', '.join(DITHER_MODES)}")
    if dither_strength < 0:
        raise BitmapError("dither strength must be >= 0")
    if image.size != HIRES_SIZE:
        image = image.resize(HIRES_SIZE, Image.Resampling.LANCZOS)

    palette = _palette_array()
    combos = _hires_combos()
    src = np.asarray(image, dtype=np.float32)
    offset = _dither_offset(src, dither, dither_strength, detail_mask)
    out_idx = np.zeros((HIRES_SIZE[1], HIRES_SIZE[0]), dtype=np.int32)
    bitmap = bytearray()
    screen = bytearray()

    for cr in range(CELLS_H):
        for cc in range(CELLS_W):
            block = src[cr * 8:(cr + 1) * 8,
                        cc * 8:(cc + 1) * 8].reshape(-1, 3)
            dist = ((block[:, None, :] - palette[None, :, :]) ** 2).sum(axis=2)
            costs = np.minimum(dist[:, combos[:, 0]],
                               dist[:, combos[:, 1]]).sum(axis=0)
            pair = combos[int(np.argmin(costs))]
            pal2 = palette[pair]
            pix = block + offset[cr * 8:(cr + 1) * 8,
                                 cc * 8:(cc + 1) * 8].reshape(-1, 1)
            picks = ((pix[:, None, :] - pal2[None, :, :]) ** 2).sum(axis=2).argmin(axis=1)
            picks2 = picks.reshape(8, 8)
            for ly in range(8):
                byte = 0
                for lx in range(8):
                    # pick 0 = first colour -> foreground (bit 1),
                    # pick 1 = second colour -> background (bit 0).
                    if picks2[ly, lx] == 0:
                        byte |= 1 << (7 - lx)
                bitmap.append(byte)
            screen.append((int(pair[0]) << 4) | int(pair[1]))
            out_idx[cr * 8:(cr + 1) * 8,
                    cc * 8:(cc + 1) * 8] = pair[picks].reshape(8, 8)

    rgb = palette[out_idx].astype(np.uint8)
    preview = Image.fromarray(rgb, "RGB")
    max_colors, full_cells, used = _stats(out_idx, 8, 8, full_size=2)
    return BitmapResult(
        mode="hires",
        width=HIRES_SIZE[0],
        height=HIRES_SIZE[1],
        bitmap=bytes(bitmap),
        screen=bytes(screen),
        color=None,
        preview=preview,
        max_colors_per_cell=max_colors,
        full_cells=full_cells,
        colors_used=used,
        background=None,
    )


def convert_image(source: Path | str, mode: str = "multicolor",
                  crop: Sequence[int] | None = None, background: int = 0,
                  dither: str = "ordered",
                  dither_strength: float = DEFAULT_DITHER_STRENGTH,
                  detail_mask: bool = True, saturation: float = 1.0,
                  contrast: float = 1.0) -> BitmapResult:
    """Load an image and convert it to the requested C64 bitmap mode."""
    if mode not in IMAGE_MODES:
        raise BitmapError(f"mode must be one of {', '.join(IMAGE_MODES)}")
    size = MULTICOLOR_SIZE if mode == "multicolor" else HIRES_SIZE
    scene = load_scene(source, size, crop, saturation, contrast)
    if mode == "multicolor":
        return convert_multicolor(scene, background, dither,
                                  dither_strength, detail_mask)
    return convert_hires(scene, dither, dither_strength, detail_mask)


def _safe_label(name: str) -> str:
    label = re.sub(r"[^0-9A-Za-z_]", "_", name)
    if not label or label[0].isdigit():
        label = "_" + label
    return label


def _byte_lines(data: bytes, per_line: int = 16) -> list[str]:
    lines = []
    for i in range(0, len(data), per_line):
        chunk = data[i:i + per_line]
        values = ", ".join(f"${b:02X}" for b in chunk)
        lines.append(f"    !byte {values}")
    return lines


def _acme_include(result: BitmapResult, name: str) -> str:
    label = _safe_label(name)
    phys_w = result.physical_width
    lines = [
        f"; Generated by c64devk image ({result.mode}, "
        f"{result.width}x{result.height} logical / {phys_w}x{result.height} physical)",
        f"; bitmap: {len(result.bitmap)} bytes, screen: {len(result.screen)} bytes"
        + (f", color: {len(result.color)} bytes" if result.color is not None else ""),
    ]
    if result.mode == "multicolor":
        lines.append(
            "; Multicolor bitmap: set BMM ($D011 bit 5) and MCM ($D016 bit 4); "
            f"background $D021 = {result.background}")
        lines.append(
            "; Pair mapping: 00=background ($D021), 01=screen high nibble, "
            "10=screen low nibble, 11=colour RAM low nibble")
    else:
        lines.append(
            "; Hires bitmap: set BMM ($D011 bit 5), clear MCM ($D016 bit 4)")
        lines.append(
            "; Pixel mapping: 1=screen high nibble (foreground), "
            "0=screen low nibble (background)")
    lines += ["", f"{label}_bitmap:"]
    lines += _byte_lines(result.bitmap)
    lines += ["", f"{label}_screen:"]
    lines += _byte_lines(result.screen)
    if result.color is not None:
        lines += ["", f"{label}_color:"]
        lines += _byte_lines(result.color)
    lines.append("")
    return "\n".join(lines)


def save_outputs(result: BitmapResult, out_dir: Path | str, name: str,
                 formats: str | Iterable[str] = "bin",
                 preview_scale: int = 3) -> dict[str, Path]:
    """Write bitmap/screen/colour data, optional ACME include, and preview."""
    if preview_scale < 1:
        raise BitmapError("preview scale must be >= 1")
    if isinstance(formats, str):
        format_set = {"bin", "inc"} if formats == "both" else {formats}
    else:
        format_set = set(formats)
        if "both" in format_set:
            format_set.discard("both")
            format_set.update({"bin", "inc"})
    unknown = format_set - {"bin", "inc"}
    if unknown:
        raise BitmapError(
            f"format must be one of {', '.join(OUTPUT_FORMATS)}")

    out = Path(out_dir)
    out.mkdir(parents=True, exist_ok=True)
    written: dict[str, Path] = {}

    if "bin" in format_set:
        bitmap_path = out / f"{name}_bitmap.bin"
        screen_path = out / f"{name}_screen.bin"
        bitmap_path.write_bytes(result.bitmap)
        screen_path.write_bytes(result.screen)
        written["bitmap"] = bitmap_path
        written["screen"] = screen_path
        if result.color is not None:
            color_path = out / f"{name}_color.bin"
            color_path.write_bytes(result.color)
            written["color"] = color_path

    if "inc" in format_set:
        inc_path = out / f"{name}.inc"
        inc_path.write_text(_acme_include(result, name))
        written["inc"] = inc_path

    preview_path = out / f"{name}_preview.png"
    preview = result.preview.resize(
        (result.preview.width * preview_scale,
         result.preview.height * preview_scale),
        Image.Resampling.NEAREST,
    )
    preview.save(preview_path)
    written["preview"] = preview_path
    return written
