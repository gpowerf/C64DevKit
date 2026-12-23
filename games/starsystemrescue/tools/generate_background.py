#!/usr/bin/env python3
"""Generate the multicolor-bitmap background band (rows 18-24).

The band is authored from the two dithered look mockups in reference/:

  proposed_basic_background.jpeg    standard lab
  proposed_evolved_background.jpeg  level-20 upgraded lab

Both are 320x56 physical-pixel mockups of the band (160x56 C64 fat pixels,
40x7 character cells).  They are downscaled to fat-pixel resolution and
quantised to the VIC-II multicolor bitmap constraints: black global
background plus at most three additional palette colours per 8x8 cell,
using ordered dithering to keep the blended/dithered look.

Rows 18-21 (band cell rows 0-3, 1280 bytes) are static per base variant:
the Avila ridge, lab and sky are taken from each mockup.  Rows 22-24
(band cell rows 4-6, 960 bytes) are an 8-phase animated ocean derived from
the basic mockup's ocean texture: the deep swells (rows 5-6) are displaced
by a phase-shifted travelling wave, and the shore row (row 4) combines the
static platform with a small animated swash plus the existing per-phase
shore accent palette swap (white foam during active swash, light blue in
calm/receded phases).  This preserves the ocean animation and the lab
light-cell (beacon/arch window) colour-RAM animation.

Outputs:
  src/data/background.inc
  reference/avila_lab_band_final_preview.png      (standard, phase 0, 3x)
  reference/avila_lab_band_level20_prototype.png  (upgraded, phase 0, 3x)
  reference/avila_lab_level20_prototype.png       (upgraded lab crop)

Multicolor bitmap attribute mapping (verified in VICE):
  bit pair 00 -> background ($D021, black)
  bit pair 01 -> screen RAM high nibble
  bit pair 10 -> screen RAM low nibble
  bit pair 11 -> color RAM low nibble

Rows 18-24 require both BMM ($D011 bit 5) and MCM ($D016 bit 4) set.
"""
from __future__ import annotations

import math
from itertools import combinations
from pathlib import Path

import numpy as np
from PIL import Image

ROOT = Path(__file__).resolve().parent.parent
REF_BASIC = ROOT / "reference" / "proposed_basic_background.jpeg"
REF_EVOLVED = ROOT / "reference" / "proposed_evolved_background.jpeg"
OUT_INC = ROOT / "src" / "data" / "background.inc"
OUT_PREVIEW = ROOT / "reference" / "avila_lab_band_final_preview.png"
OUT_UPGRADED_PREVIEW = ROOT / "reference" / "avila_lab_band_level20_prototype.png"
OUT_UPGRADED_CROP = ROOT / "reference" / "avila_lab_level20_prototype.png"

W = 160
H = 56
ROWS = 7
COLS = 40
STATIC_ROWS = 4
OCEAN_ROWS = 3

# C64 palette RGB approximations (only used to choose colours/preview).
PAL = np.array([
    (0, 0, 0), (255, 255, 255), (136, 57, 50), (103, 182, 189),
    (139, 63, 150), (85, 160, 73), (64, 49, 141), (191, 206, 114),
    (139, 84, 41), (87, 66, 0), (184, 111, 100), (111, 111, 111),
    (154, 154, 154), (149, 233, 128), (120, 105, 197), (149, 149, 149),
], dtype=np.float32)

BLACK = 0
WHITE = 1
RED = 2
CYAN = 3
PURPLE = 4
GREEN = 5
BLUE = 6
YELLOW = 7
ORANGE = 8
BROWN = 9
LIGHT_RED = 10
DARK_GREY = 11
MED_GREY = 12
LIGHT_GREEN = 13
LIGHT_BLUE = 14
LIGHT_GREY = 15

# 8x8 Bayer matrix for ordered dithering (same as c64devk.bitmap).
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

DITHER_STRENGTH = 55.0

# Palette candidates used for adaptive cell quantisation (excludes colours
# that only appear as the forced beacon/arch accents, avoiding JPEG speckle).
ADAPTIVE_CANDIDATES = (
    WHITE, CYAN, YELLOW, ORANGE, BLUE, DARK_GREY, MED_GREY, LIGHT_BLUE,
    LIGHT_GREY,
)
# Candidate secondary colours inside a forced light cell (accent is channel 3).
LIGHT_CELL_OTHERS = (
    WHITE, CYAN, BLUE, DARK_GREY, MED_GREY, LIGHT_BLUE, LIGHT_GREY,
)

# Animated light cells (band cell row, col) and their accent colour.
BEACON_CELL = (0, 37)
WINDOW_CELLS = [(3, 33), (3, 34)]
UPGRADED_WINDOW_CELLS = [(3, 32), (3, 33), (3, 34)]

PLATFORM_COL0 = 18
PLATFORM_COL1 = 37

OCEAN_PHASES = 8
SWASH = [0.05, 0.32, 0.72, 1.0, 0.94, 0.7, 0.4, 0.16]


def swash_local(x: float, ph: int) -> float:
    """Swash strength at x/phase; uneven across the width so surf rolls in."""
    sw = SWASH[ph]
    return sw * (0.8 + 0.2 * math.sin(2.0 * math.pi * (x / 48.0 - ph / 8.0)))


def load_reference(path: Path) -> np.ndarray:
    """Load a mockup, downscale to 160x56 fat pixels, return HxWx3 float."""
    img = Image.open(path).convert("RGB").resize((W, H), Image.Resampling.LANCZOS)
    return np.asarray(img, dtype=np.float32)


def dither_offset(h: int, w: int) -> np.ndarray:
    rows = np.arange(h)[:, None] % 8
    cols = np.arange(w)[None, :] % 8
    return (BAYER8[rows, cols] / 64.0 - 0.5) * DITHER_STRENGTH


def quantize_cell(block: np.ndarray, pal: list[int]) -> np.ndarray:
    """Map an 8x4x3 cell to palette codes 0..3 with ordered dithering."""
    off = dither_offset(8, 4)
    pix = block.reshape(-1, 1, 3) + off.reshape(-1, 1, 1)
    dist = ((pix - PAL[pal][None, :, :]) ** 2).sum(axis=2)
    return dist.argmin(axis=1).reshape(8, 4).astype(np.uint8)


def _order_by_frequency(colors: list[int], counts: dict[int, int]) -> list[int]:
    return sorted(colors, key=lambda c: -counts.get(c, 0))


def choose_palette(block: np.ndarray, accent: int | None = None) -> list[int]:
    """Pick [black, c1, c2, c3]; accent forced onto c3 for light cells."""
    flat = block.reshape(-1, 3)
    d = ((flat[:, None, :] - PAL[None, :, :]) ** 2).sum(axis=2)
    counts: dict[int, int] = {}
    for ci in d.argmin(axis=1):
        counts[int(ci)] = counts.get(int(ci), 0) + 1

    if accent is not None:
        best = None
        for a, b in combinations(LIGHT_CELL_OTHERS, 2):
            if a == accent or b == accent:
                continue
            pal = [BLACK, a, b, accent]
            cost = d[:, pal].min(axis=1).sum()
            if best is None or cost < best[0]:
                best = (cost, [a, b])
        ordered = _order_by_frequency(best[1], counts)
        return [BLACK, ordered[0], ordered[1], accent]

    best = None
    for combo in combinations(ADAPTIVE_CANDIDATES, 3):
        pal = [BLACK, *combo]
        cost = d[:, pal].min(axis=1).sum()
        if best is None or cost < best[0]:
            best = (cost, list(combo))
    ordered = _order_by_frequency(best[1], counts)
    return [BLACK, *ordered]


def quantize_static(src: np.ndarray, light_cells: dict[tuple[int, int], int]):
    """Quantise band rows 0-3 (static ridge/lab) from a reference mockup."""
    idx = np.zeros((STATIC_ROWS * 8, W), dtype=np.uint8)
    screen = [0] * (STATIC_ROWS * COLS)
    color = [0] * (STATIC_ROWS * COLS)
    for r in range(STATIC_ROWS):
        for c in range(COLS):
            block = src[r * 8:(r + 1) * 8, c * 4:(c + 1) * 4]
            pal = choose_palette(block, light_cells.get((r, c)))
            idx[r * 8:(r + 1) * 8, c * 4:(c + 1) * 4] = quantize_cell(block, pal)
            screen[r * COLS + c] = ((pal[1] & 0xF) << 4) | (pal[2] & 0xF)
            color[r * COLS + c] = pal[3] & 0xF
    return idx, screen, color


def encode_rows(idx: np.ndarray, row_start: int, row_count: int) -> bytes:
    """Encode fat-pixel palette codes into cell-major bitmap bytes."""
    out = bytearray()
    for r in range(row_start, row_start + row_count):
        for c in range(COLS):
            for ly in range(8):
                y = (r * 8) + ly
                byte = 0
                for fx in range(4):
                    code = int(idx[y, c * 4 + fx]) & 0x03
                    byte |= code << (6 - 2 * fx)
                out.append(byte)
    return bytes(out)


def ocean_attrs():
    """Return the shared ocean screen attrs and per-phase color attrs."""
    screen = [0] * (OCEAN_ROWS * COLS)
    colors_per_phase = []
    for p in range(OCEAN_PHASES):
        colors = [0] * (OCEAN_ROWS * COLS)
        for r in range(4, 7):
            for c in range(COLS):
                oi = (r - 4) * COLS + c
                if r == 4 and PLATFORM_COL0 <= c <= PLATFORM_COL1:
                    sa = (LIGHT_GREY << 4) | DARK_GREY
                    ca = BLUE
                elif r == 4:
                    sa = (BLUE << 4) | DARK_GREY
                    cx = c * 4 + 1.5
                    ca = WHITE if swash_local(cx, p) > 0.25 else LIGHT_BLUE
                else:
                    sa = (BLUE << 4) | CYAN
                    ca = LIGHT_BLUE
                if p == 0:
                    screen[oi] = sa
                colors[oi] = ca
        colors_per_phase.append(colors)
    return screen, colors_per_phase


def build_ocean_phases(src: np.ndarray):
    """Quantise the mockup ocean once, then derive the 8 animated phases."""
    base = np.zeros((OCEAN_ROWS * 8, W), dtype=np.uint8)
    for r in range(4, 7):
        for c in range(COLS):
            block = src[r * 8:(r + 1) * 8, c * 4:(c + 1) * 4]
            if r == 4 and PLATFORM_COL0 <= c <= PLATFORM_COL1:
                pal = [BLACK, LIGHT_GREY, DARK_GREY, BLUE]
            elif r == 4:
                pal = [BLACK, BLUE, DARK_GREY, WHITE]
            else:
                pal = [BLACK, BLUE, CYAN, LIGHT_BLUE]
            base[(r - 4) * 8:(r - 3) * 8, c * 4:(c + 1) * 4] = quantize_cell(block, pal)

    phases = []
    shore_xs = list(range(0, PLATFORM_COL0 * 4)) + \
        list(range((PLATFORM_COL1 + 1) * 4, W))
    for p in range(OCEAN_PHASES):
        grid = base.copy()
        # Deep water (local rows 8..23): phase-shifted travelling swell.
        for y in range(8, 24):
            for x in range(W):
                off = round(
                    2.2 * math.sin(2.0 * math.pi * (x / 46.0 + p / 8.0))
                    + 0.9 * math.sin(2.0 * math.pi * (x / 21.0 - p / 8.0) + 0.6)
                )
                ys = 8 + ((y - 8 + off) % 16)
                grid[y, x] = base[ys, x]
        # Shore row (local rows 5..7, water columns only): gentle swash.
        for y in range(5, 8):
            for x in shore_xs:
                off = round(
                    1.2 * math.sin(2.0 * math.pi * (x / 52.0 + p / 8.0))
                    + 0.6 * math.sin(2.0 * math.pi * (x / 23.0 - p / 8.0))
                )
                ys = 5 + ((y - 5 + off) % 3)
                grid[y, x] = base[ys, x]
        phases.append(encode_rows(grid, 0, OCEAN_ROWS))
    return phases


def fmt(vals, per: int = 40) -> str:
    lines = []
    for i in range(0, len(vals), per):
        chunk = vals[i:i + per]
        lines.append("    .byte " + ", ".join(f"${v:02X}" for v in chunk))
    return "\n".join(lines)


def emit_inc(std, up, ocean_phases, ocean_screen, ocean_colors,
             light_cells, light_colors, up_light_cells, up_light_colors):
    out = []
    out.append("; background.inc — generated by tools/generate_background.py (do not edit).")
    out.append("; Multicolor bitmap band for screen rows 18-24 (160x56 fat pixels).")
    out.append("; Pair mapping: 00=background/black, 01=screen high nibble,")
    out.append("; 10=screen low nibble, 11=colour RAM low nibble.")
    out.append("; Built from the dithered reference mockups: static rows 18-21 and")
    out.append("; an 8-phase animated ocean in rows 22-24.")
    out.append("")
    out.append('.segment "BITMAP"')
    out.append("band_bitmap_initial:")
    out.append(fmt(list(std["bitmap"]) + list(ocean_phases[0]), 40))
    out.append("")
    out.append('.segment "BGDATA"')
    out.append("std_static_bitmap:")
    out.append(fmt(std["bitmap"], 40))
    out.append("std_static_screen_attrs:")
    out.append(fmt(std["screen"], 40))
    out.append("std_static_color_attrs:")
    out.append(fmt(std["color"], 40))
    out.append("up_static_bitmap:")
    out.append(fmt(up["bitmap"], 40))
    out.append("up_static_screen_attrs:")
    out.append(fmt(up["screen"], 40))
    out.append("up_static_color_attrs:")
    out.append(fmt(up["color"], 40))
    out.append("")
    out.append("ocean_screen_attrs:")
    out.append(fmt(ocean_screen, 40))
    for p in range(OCEAN_PHASES):
        out.append(f"ocean_color_{p}:")
        out.append(fmt(ocean_colors[p], 40))
    for p in range(1, OCEAN_PHASES):
        out.append(f"ocean_phase_{p}:")
        out.append(fmt(ocean_phases[p], 40))
    out.append("")
    out.append("ocean_phase_ptrs:")
    ptrs = ["OCEAN_BITMAP"] + [f"ocean_phase_{p}" for p in range(1, OCEAN_PHASES)]
    out.append("    .word " + ", ".join(ptrs))
    out.append("ocean_color_ptrs:")
    out.append("    .word " + ", ".join(f"ocean_color_{p}" for p in range(OCEAN_PHASES)))
    out.append("")
    out.append("light_cell_addrs:")
    out.append("    .word " + ", ".join(f"${a:04X}" for a in light_cells))
    out.append("light_colors:")
    for p in range(OCEAN_PHASES):
        vals = light_colors[p]
        out.append("    .byte " + ", ".join(f"${v:02X}" for v in vals))
    out.append("")
    out.append("up_light_cell_addrs:")
    out.append("    .word " + ", ".join(f"${a:04X}" for a in up_light_cells))
    out.append("up_light_colors:")
    for p in range(OCEAN_PHASES):
        vals = up_light_colors[p]
        out.append("    .byte " + ", ".join(f"${v:02X}" for v in vals))
    out.append("")
    OUT_INC.write_text("\n".join(out))


def save_previews(std, up, ocean_phases, ocean_screen, ocean_colors):
    std_phase = ocean_phases[0]
    up_phase = ocean_phases[0]
    std_img = _render_band(std["bitmap"], std["screen"], std["color"],
                           std_phase, ocean_screen, ocean_colors[0])
    up_img = _render_band(up["bitmap"], up["screen"], up["color"],
                          up_phase, ocean_screen, ocean_colors[0])

    def upscale(img):
        return img.resize((W * 2, H), Image.Resampling.NEAREST).resize(
            (W * 6, H * 3), Image.Resampling.NEAREST)

    upscale(std_img).save(OUT_PREVIEW)
    upscale(up_img).save(OUT_UPGRADED_PREVIEW)

    c0, r0, c1, r1 = 28, 0, 39, 4
    crop = up_img.crop((c0 * 4, r0 * 8, (c1 + 1) * 4, (r1 + 1) * 8))
    cw, ch = crop.size
    crop = crop.resize((cw * 2, ch), Image.Resampling.NEAREST)
    crop = crop.resize((cw * 10, ch * 5), Image.Resampling.NEAREST)
    crop.save(OUT_UPGRADED_CROP)


def _render_band(static_bitmap, static_screen, static_color, ocean_phase,
                 ocean_screen, ocean_color):
    """Render a 160x56 fat-pixel preview from generated band tables."""
    img = Image.new("RGB", (W, H), (0, 0, 0))
    px = img.load()
    for cell_r in range(ROWS):
        for cell_c in range(COLS):
            if cell_r < 4:
                idx = cell_r * COLS + cell_c
                sa = static_screen[idx]
                ca = static_color[idx]
                byte_base = idx * 8
                src = static_bitmap
            else:
                oi = (cell_r - 4) * COLS + cell_c
                sa = ocean_screen[oi]
                ca = ocean_color[oi]
                byte_base = oi * 8
                src = ocean_phase
            palette = [BLACK, (sa >> 4) & 0xF, sa & 0xF, ca & 0xF]
            for ln in range(8):
                byte = src[byte_base + ln]
                y = cell_r * 8 + ln
                for fx in range(4):
                    code = (byte >> (6 - 2 * fx)) & 0x03
                    px[cell_c * 4 + fx, y] = tuple(int(v) for v in PAL[palette[code]])
    return img


def main():
    basic_src = load_reference(REF_BASIC)
    evolved_src = load_reference(REF_EVOLVED)

    std_light_meta = {BEACON_CELL: RED}
    for cell in WINDOW_CELLS:
        std_light_meta[cell] = YELLOW
    up_light_meta = {BEACON_CELL: RED}
    for cell in UPGRADED_WINDOW_CELLS:
        up_light_meta[cell] = YELLOW

    std_idx, std_screen, std_color = quantize_static(basic_src, std_light_meta)
    up_idx, up_screen, up_color = quantize_static(evolved_src, up_light_meta)

    std = {
        "bitmap": encode_rows(std_idx, 0, STATIC_ROWS),
        "screen": std_screen,
        "color": std_color,
    }
    up = {
        "bitmap": encode_rows(up_idx, 0, STATIC_ROWS),
        "screen": up_screen,
        "color": up_color,
    }

    ocean_phases = build_ocean_phases(basic_src)
    ocean_screen, ocean_colors = ocean_attrs()

    color_base = 0xD800 + 18 * 40
    light_cells = [color_base + BEACON_CELL[0] * 40 + BEACON_CELL[1]]
    for r, c in WINDOW_CELLS:
        light_cells.append(color_base + r * 40 + c)
    up_light_cells = [color_base + BEACON_CELL[0] * 40 + BEACON_CELL[1]]
    for r, c in UPGRADED_WINDOW_CELLS:
        up_light_cells.append(color_base + r * 40 + c)

    beacon_seq = [RED, RED, BLACK, BLACK] * 2
    window_seq = [YELLOW, WHITE, YELLOW, ORANGE] * 2
    light_colors = [[beacon_seq[p], window_seq[p], window_seq[p]]
                    for p in range(OCEAN_PHASES)]
    up_light_colors = [
        [beacon_seq[p]] + [window_seq[p]] * len(UPGRADED_WINDOW_CELLS)
        for p in range(OCEAN_PHASES)
    ]

    emit_inc(std, up, ocean_phases, ocean_screen, ocean_colors,
             light_cells, light_colors, up_light_cells, up_light_colors)
    save_previews(std, up, ocean_phases, ocean_screen, ocean_colors)
    print("wrote", OUT_INC)
    print("wrote", OUT_PREVIEW, OUT_UPGRADED_PREVIEW, OUT_UPGRADED_CROP)
    print("light cells:", [hex(a) for a in light_cells])
    print("upgraded light cells:", [hex(a) for a in up_light_cells])


if __name__ == "__main__":
    main()
