#!/usr/bin/env python3
"""Generate the multicolor-bitmap background band (rows 18-24).

The band is authored at the C64 multicolor resolution of 160x56 fat pixels
(40x7 character cells of 4x8 fat pixels, 2 physical pixels per fat pixel).
Rows 18-21 hold the static Avila ridge, lab and beacon; rows 22-24 hold the
landing platform and an 8-phase swash cycle. Waves wash in onto the shore
over phases 0-3 and recede over phases 4-7, moving a lacy white foam edge up
and down over a wet shore band; shore cells swap their accent colour between
white foam and light blue per phase (palette animation).

Outputs:
  src/data/background.inc
  reference/avila_lab_band_final_preview.png  (phase 0 preview, 3x)

Multicolor bitmap attribute mapping (verified in VICE):
  bit pair 00 -> background ($D021, black)
  bit pair 01 -> screen RAM high nibble
  bit pair 10 -> screen RAM low nibble
  bit pair 11 -> color RAM low nibble

Rows 18-24 require both BMM ($D011 bit 5) and MCM ($D016 bit 4) set.
"""
from __future__ import annotations

import math
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
OUT_INC = ROOT / "src" / "data" / "background.inc"
OUT_PREVIEW = ROOT / "reference" / "avila_lab_band_final_preview.png"
OUT_UPGRADED_PREVIEW = ROOT / "reference" / "avila_lab_band_level20_prototype.png"
OUT_UPGRADED_CROP = ROOT / "reference" / "avila_lab_level20_prototype.png"

W = 160
H = 56
ROWS = 7
COLS = 40

# C64 palette RGB approximations (only used to choose colours/preview).
PAL = [
    (0, 0, 0), (255, 255, 255), (136, 57, 50), (103, 182, 189),
    (139, 63, 150), (85, 160, 73), (64, 49, 141), (191, 206, 114),
    (139, 84, 41), (87, 66, 0), (184, 111, 100), (111, 111, 111),
    (154, 154, 154), (149, 233, 128), (120, 105, 197), (149, 149, 149),
]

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

# Band cell rows correspond to screen rows 18..24.
OCEAN_Y0 = 32          # top of screen row 22 / landing line (pixel 176)
PLATFORM_X0 = 72       # platform cells: cols 18..37 => x 72..151
PLATFORM_X1 = 151
PLATFORM_COL0 = PLATFORM_X0 // 4
PLATFORM_COL1 = PLATFORM_X1 // 4

# Special animated light cells (cell index within the 7x40 band).
BEACON_CELL = (0, 37)       # band cell row 0, col 37 (x 148..151, y 0..7)
WINDOW_CELLS = [(3, 33), (3, 34)]  # x 132..139, y 24..31
UPGRADED_WINDOW_CELLS = [
    (3, 32), (3, 33), (3, 34),
]

# Static lab cell block replaced at level 20 (band rows 0-3, cols 30-38).
LAB_COL0 = 30
LAB_COL1 = 38
LAB_ROW_COUNT = 4
LAB_CHUNK_BYTES = (LAB_COL1 - LAB_COL0 + 1) * 8

OCEAN_PHASES = 8


def wave_und(x, ph):
    """Vertical undulation of the primary swell in fat pixels."""
    return (1.7 * math.sin(2.0 * math.pi * (x / 40.0 + ph / 8.0))
            + 0.7 * math.sin(2.0 * math.pi * (x / 20.0 - ph / 8.0) + 0.7))


# Swash cycle: water washes up onto the shore over phases 0-3, then
# recedes over phases 4-7 (0 = low/receded, 1 = high/wash-in).
SWASH = [0.05, 0.32, 0.72, 1.0, 0.94, 0.7, 0.4, 0.16]


def base_shore(x):
    """Static wavy coast height (fat px from top of the ocean band)."""
    return (5.4 + 1.0 * math.sin(2.0 * math.pi * x / 56.0)
            + 0.5 * math.sin(2.0 * math.pi * x / 26.0 + 1.3))


def swash_local(x, ph):
    """Swash strength at x/phase; uneven across the width so surf rolls in."""
    sw = SWASH[ph]
    return sw * (0.8 + 0.2 * math.sin(2.0 * math.pi * (x / 48.0 - ph / 8.0)))


def shore_line(x, ph):
    """Animated waterline height (fat px from top of the ocean band).

    On wash-in the waterline moves up onto the land (smaller rel y); on
    recede it drops back.  Under the platform/lab it is clamped so the
    platform deck/foundation keep a clear land margin above the water.
    """
    sy = base_shore(x) - 3.6 * swash_local(x, ph)
    if x >= PLATFORM_X0:
        sy = max(sy, 5.0)
    else:
        sy = max(sy, 0.8)
    return sy


def linear_to_cellmajor(lines, rows_count):
    """Convert 8*rows_count scanline rows (40 bytes each) to C64 bitmap order.

    In C64 bitmap mode each character cell owns 8 contiguous bitmap bytes
    (one per scanline within the cell); cells themselves are row-major.
    """
    out = []
    for r in range(rows_count):
        for c in range(COLS):
            for ly in range(8):
                out.append(lines[r * 8 + ly][c])
    return out


def lab_bitmap_chunk(static_bytes):
    out = []
    for r in range(LAB_ROW_COUNT):
        for c in range(LAB_COL0, LAB_COL1 + 1):
            idx = r * COLS + c
            out.extend(static_bytes[idx * 8:idx * 8 + 8])
    return out


def lab_attr_chunk(attr_list):
    out = []
    for r in range(LAB_ROW_COUNT):
        for c in range(LAB_COL0, LAB_COL1 + 1):
            out.append(attr_list[r * COLS + c])
    return out


def emit_inc(static_lines, ocean_phases, attrs, light_cells, light_colors,
             ocean_attrs, lab_blocks=None):
    def fmt(vals, per=16):
        lines = []
        for i in range(0, len(vals), per):
            chunk = vals[i:i + per]
            lines.append("    .byte " + ", ".join(f"${v:02X}" for v in chunk))
        return "\n".join(lines)

    out = []
    out.append("; background.inc — generated by tools/generate_background.py (do not edit).")
    out.append("; Multicolor bitmap band for screen rows 18-24 (160x56 fat pixels).")
    out.append("; Pair mapping: 00=background/black, 01=screen high nibble,")
    out.append("; 10=screen low nibble, 11=colour RAM low nibble.")
    out.append("")
    out.append('.segment "BITMAP"')
    out.append("band_bitmap_initial:")
    out.append(fmt(static_lines + ocean_phases[0], 40))
    out.append("")
    out.append('.segment "BGDATA"')
    out.append("band_screen_attrs:")
    out.append(fmt(attrs["screen"], 40))
    out.append("band_color_attrs:")
    out.append(fmt(attrs["color"], 40))
    out.append("")
    for p, ph in enumerate(ocean_phases):
        out.append(f"ocean_phase_{p}:")
        out.append(fmt(ph, 40))
    out.append("")
    out.append("ocean_phase_ptrs:")
    out.append("    .word " + ", ".join(f"ocean_phase_{p}" for p in range(len(ocean_phases))))
    out.append("")
    out.append("ocean_screen_ptrs:")
    out.append("    .word " + ", ".join(f"ocean_screen_{p}" for p in range(len(ocean_phases))))
    out.append("ocean_color_ptrs:")
    out.append("    .word " + ", ".join(f"ocean_color_{p}" for p in range(len(ocean_phases))))
    for p in range(len(ocean_phases)):
        out.append(f"ocean_screen_{p}:")
        out.append(fmt(ocean_attrs["screen"][p], 40))
        out.append(f"ocean_color_{p}:")
        out.append(fmt(ocean_attrs["color"][p], 40))
    out.append("")
    out.append("light_cell_addrs:")
    out.append("    .word " + ", ".join(f"${a:04X}" for a in light_cells))
    out.append("light_colors:")
    for p in range(len(ocean_phases)):
        vals = light_colors[p]
        out.append("    .byte " + ", ".join(f"${v:02X}" for v in vals))
    out.append("")
    if lab_blocks is not None:
        out.append("std_lab_bitmap:")
        out.append(fmt(lab_blocks["std_bitmap"], 40))
        out.append("up_lab_bitmap:")
        out.append(fmt(lab_blocks["up_bitmap"], 40))
        out.append("up_lab_screen_attrs:")
        out.append(fmt(lab_blocks["up_screen"], 40))
        out.append("up_lab_color_attrs:")
        out.append(fmt(lab_blocks["up_color"], 40))
        out.append("up_light_cell_addrs:")
        out.append("    .word " + ", ".join(f"${a:04X}"
                                            for a in lab_blocks["up_light_cells"]))
        out.append("up_light_colors:")
        for p in range(len(ocean_phases)):
            vals = lab_blocks["up_light_colors"][p]
            out.append("    .byte " + ", ".join(f"${v:02X}" for v in vals))
        out.append("")
    OUT_INC.write_text("\n".join(out))


def save_preview(static_bytes, ocean_phases, attrs, out_path=OUT_PREVIEW,
                 crop_cells=None, crop_path=None):
    """Render phase 0 using the quantised bitmap/attribute data."""
    try:
        from PIL import Image
    except ImportError:
        return
    data = static_bytes + ocean_phases[0]
    img = Image.new("RGB", (W, H), PAL[0])
    px = img.load()
    for cell_r in range(ROWS):
        for cell_c in range(COLS):
            idx = cell_r * COLS + cell_c
            hi = (attrs["screen"][idx] >> 4) & 0xF
            lo = attrs["screen"][idx] & 0xF
            c3 = attrs["color"][idx] & 0xF
            palette = [BLACK, hi, lo, c3]
            for ln in range(8):
                byte = data[(cell_r * COLS + cell_c) * 8 + ln]
                y = cell_r * 8 + ln
                for fx in range(4):
                    code = (byte >> (6 - 2 * fx)) & 0x03
                    col = palette[code]
                    px[cell_c * 4 + fx, y] = PAL[col]
    if crop_cells is not None and crop_path is not None:
        c0, r0, c1, r1 = crop_cells
        crop = img.crop((c0 * 4, r0 * 8, (c1 + 1) * 4, (r1 + 1) * 8))
        cw, ch = crop.size
        crop = crop.resize((cw * 2, ch), Image.Resampling.NEAREST)
        crop = crop.resize((cw * 10, ch * 5), Image.Resampling.NEAREST)
        crop.save(crop_path)
    # Stretch horizontally 2x to physical 320x56 and upscale 3x for viewing.
    img = img.resize((W * 2, H), Image.Resampling.NEAREST)
    img = img.resize((W * 6, H * 3), Image.Resampling.NEAREST)
    img.save(out_path)


# ---------------------------------------------------------------------------
# Scene authoring
# ---------------------------------------------------------------------------
def rect(scene, x0, y0, x1, y1, color):
    for yy in range(y0, y1 + 1):
        for xx in range(x0, x1 + 1):
            if 0 <= xx < W and 0 <= yy < H:
                scene[yy][xx] = color


def draw_standard_lab(scene):
    # --- Modernist research lab on the right (rows 18-21) -----------------
    # Roof overhang and raised roof block.
    rect(scene, 123, 18, 153, 18, LIGHT_GREY)
    rect(scene, 122, 19, 154, 19, DARK_GREY)
    rect(scene, 127, 15, 135, 15, LIGHT_GREY)
    rect(scene, 126, 16, 136, 17, LIGHT_GREY)
    rect(scene, 129, 16, 133, 16, BLUE)

    # Main dark purple-blue wall volume.
    rect(scene, 124, 20, 150, 31, BLUE)
    # White top beam / floor band.
    rect(scene, 124, 20, 150, 20, LIGHT_GREY)
    rect(scene, 124, 23, 150, 23, LIGHT_GREY)
    # White structural pillars.
    rect(scene, 124, 20, 125, 31, LIGHT_GREY)
    rect(scene, 131, 20, 131, 31, LIGHT_GREY)
    rect(scene, 140, 20, 140, 31, LIGHT_GREY)
    rect(scene, 149, 20, 150, 31, LIGHT_GREY)
    rect(scene, 124, 31, 131, 31, LIGHT_GREY)
    rect(scene, 140, 31, 150, 31, LIGHT_GREY)

    # Left bay: cyan/blue glass panels in the dark wall.
    rect(scene, 127, 24, 129, 27, CYAN)
    rect(scene, 127, 28, 129, 30, LIGHT_BLUE)
    rect(scene, 128, 24, 128, 27, BLUE)
    rect(scene, 128, 28, 128, 30, BLUE)

    # Right bay: blue glass grid with dark mullions.
    rect(scene, 141, 21, 148, 30, LIGHT_BLUE)
    for yy in range(21, 31):
        scene[yy][144] = BLUE
    for yy in (24, 27, 30):
        for xx in range(141, 149):
            scene[yy][xx] = BLUE

    # Arch window (two cells: cols 33-34, row 3 => x 132..139, y 24..31).
    # These cells are restricted to wall blue + animated window colour.
    rect(scene, 132, 24, 139, 31, BLUE)
    arch_rows = {
        0: range(2, 6),   # y=24 top of arch
        1: range(1, 7),
        2: range(1, 7),
        3: range(1, 7),
        4: range(1, 7),
        5: range(1, 7),
        6: range(1, 7),
    }
    for ry, xs in arch_rows.items():
        for lx in xs:
            scene[24 + ry][132 + lx] = YELLOW

    # Mast and beacon (mast spans y=7..17 in cell col 37).
    rect(scene, 149, 7, 150, 17, LIGHT_GREY)
    beacon_color = RED
    rect(scene, 148, 5, 150, 6, beacon_color)
    # Small beacon top cap.
    rect(scene, 149, 4, 149, 4, LIGHT_GREY)


def draw_upgraded_lab(scene):
    """Level-20 La Guaira lab: futuristic white curved A-frame.

    Prototype inspired by the Photon Power Lab reference: a sweeping white
    concave A-frame flaring from a spire-topped apex down to a wide base,
    sleek overhanging roof cap, tall black-outlined arched portal window at
    the base with a cool blue glint, dark-framed cyan side glass, and a
    white/dark-grey mast tower with beacon beside it.
    """
    # Central needle spire with a cool blue tip.
    scene[0][143] = LIGHT_BLUE
    rect(scene, 143, 1, 143, 6, WHITE)
    rect(scene, 144, 2, 144, 6, DARK_GREY)

    # Sleek swept white roof cap with a dark underside.
    rect(scene, 140, 5, 145, 5, WHITE)
    rect(scene, 138, 6, 147, 6, WHITE)
    rect(scene, 136, 7, 149, 7, WHITE)
    rect(scene, 134, 8, 150, 8, WHITE)
    rect(scene, 136, 9, 149, 9, DARK_GREY)

    # Clear ridge flecks in the portal light cell's upper-left corner.
    rect(scene, 128, 24, 129, 26, BLACK)

    # Concave A-frame hull: slender apex flaring outward to a wide base.
    for y in range(10, 32):
        t = (y - 10) / 21.0
        left = int(round(140 - 18 * (t ** 1.5)))
        right = int(round(145 + 5 * (t ** 1.5)))
        for x in range(left, right + 1):
            scene[y][x] = WHITE
        scene[y][left] = DARK_GREY
        scene[y][right] = DARK_GREY
        if left - 1 >= 0:
            scene[y][left - 1] = BLACK
        if right + 1 < W:
            scene[y][right + 1] = BLACK
    # Dark-grey footing outside the portal light cells.
    rect(scene, 140, 31, 150, 31, DARK_GREY)

    # Arched portal window at the base (inner x 128..139, y 24..30) with a
    # black arch outline.
    outer_rows = {
        23: (132, 135),
        24: (131, 136),
        25: (129, 138),
        26: (128, 139),
    }
    for y in range(27, 31):
        outer_rows[y] = (127, 140)
    for y, (x0, x1) in outer_rows.items():
        rect(scene, x0, y, x1, y, BLACK)

    inner_rows = {
        24: (132, 135),
        25: (130, 137),
        26: (129, 138),
    }
    for y in range(27, 31):
        inner_rows[y] = (128, 139)
    for y, (x0, x1) in inner_rows.items():
        rect(scene, x0, y, x1, y, YELLOW)
    # Cool blue glint near the top-left of the arch.
    rect(scene, 132, 24, 133, 24, LIGHT_BLUE)
    rect(scene, 132, 25, 133, 25, LIGHT_BLUE)
    scene[26][132] = LIGHT_BLUE

    # Upper cyan skylight slit and dark-framed side glass on the right wing.
    rect(scene, 137, 16, 138, 20, CYAN)
    rect(scene, 141, 21, 144, 30, DARK_GREY)
    rect(scene, 142, 22, 143, 29, CYAN)

    # White/dark-grey two-tone mast tower and beacon (cell (0, 37)).
    rect(scene, 148, 5, 148, 31, WHITE)
    rect(scene, 149, 5, 149, 31, DARK_GREY)
    rect(scene, 148, 2, 150, 4, RED)
    scene[1][149] = WHITE

def build_scene(phase: int, upgraded_lab: bool = False):
    """Return 56x160 colour-index grid for the given ocean/light phase."""
    scene = [[BLACK] * W for _ in range(H)]

    # --- Mount Avila twin-peak ridge (rows 18-21) -------------------------
    ridge_pts = [
        (0, 28), (20, 23), (36, 14), (42, 10), (48, 12), (64, 20),
        (84, 27), (96, 21), (106, 10), (114, 4), (122, 6), (134, 13),
        (148, 19), (159, 22),
    ]

    def ridge_y(x):
        for (x0, y0), (x1, y1) in zip(ridge_pts, ridge_pts[1:]):
            if x0 <= x <= x1:
                t = (x - x0) / (x1 - x0)
                return y0 + (y1 - y0) * t
        return 28.0

    for x in range(W):
        top = ridge_y(x)
        topi = max(0, int(math.ceil(top - 1e-6)))
        left_cap = abs(x - 42) <= 7
        right_cap = abs(x - 114) <= 15
        for y in range(topi, 32):
            d = y - topi
            col = BLUE
            if right_cap:
                if d <= 2:
                    col = LIGHT_GREY
                elif d <= 5:
                    col = DARK_GREY
            elif left_cap:
                if d <= 1:
                    col = LIGHT_GREY
                elif d <= 3:
                    col = DARK_GREY
            else:
                if d == 0:
                    col = DARK_GREY
            scene[y][x] = col

    # Small tower/antenna on the left peak.
    for y in range(2, 10):
        scene[y][42] = LIGHT_GREY
    for x in range(40, 45):
        scene[4][x] = LIGHT_GREY
    for x in range(41, 44):
        scene[2][x] = LIGHT_GREY

    if upgraded_lab:
        draw_upgraded_lab(scene)
    else:
        draw_standard_lab(scene)

    # --- Ocean (rows 22-24) and platform --------------------------------
    def ocean_color(x, y, ph):
        rel = y - OCEAN_Y0
        sy = shore_line(x, ph)
        sw = SWASH[ph]
        is_plat = PLATFORM_X0 <= x <= PLATFORM_X1
        if rel < 8:
            # Washing shoreline: land above sy with a wet shore band that
            # grows as the water recedes.
            if rel < sy:
                wet = 1.2 + 2.2 * (1.0 - sw)
                if rel >= sy - wet:
                    if not is_plat and sw < 0.68:
                        rem = (math.sin(2.0 * math.pi * (x / 7.0 + ph / 4.0))
                               + math.sin(2.0 * math.pi * (rel / 1.9 - x / 13.0)))
                        if rem > 1.0:
                            return WHITE
                    return DARK_GREY
                return BLUE
            # Leading foam band with lacy holes.
            foam_d = 0.6 + 2.0 * sw
            if rel <= sy + foam_d:
                lace = (math.sin(2.0 * math.pi * (x / 9.0 + ph / 8.0))
                        + 0.55 * math.sin(2.0 * math.pi * (x / 4.5 - ph / 8.0) + 1.1))
                solid = rel < sy + 0.55
                if is_plat:
                    return LIGHT_GREY if (solid or lace > -0.1) else BLUE
                if solid or lace > -0.1:
                    return WHITE
                return BLUE
            if is_plat:
                return BLUE
            # Water below the foam: wave crests/troughs plus trailing flecks.
            u = (rel + ph * 0.9 + wave_und(x, ph)) % 8.0
            if u < 0.9:
                return WHITE
            if u < 1.6:
                return BLACK
            tr = (math.sin(2.0 * math.pi * (x / 11.0 - ph / 8.0) + rel * 1.1)
                  + math.sin(2.0 * math.pi * (x / 5.5 + ph / 8.0)))
            if tr > 1.72:
                return WHITE
            return BLUE
        # Deep water: rolling swells plus sparse horizontal ripple dashes.
        u = (rel + ph + wave_und(x, ph)) % 8.0
        if u < 0.9:
            return CYAN
        if u < 1.5:
            return BLACK
        if u > 7.35:
            return LIGHT_BLUE
        if rel % 4 == 1 and math.sin(2.0 * math.pi * (x / 7.0 + ph / 8.0)) > 0.82:
            return LIGHT_BLUE
        if rel % 4 == 3 and math.sin(2.0 * math.pi * (x / 9.0 - ph / 8.0) + 1.0) > 0.86:
            return CYAN
        return BLUE

    for y in range(OCEAN_Y0, H):
        for x in range(W):
            scene[y][x] = ocean_color(x, y, phase)

    # Landing platform deck (top at row 22 top / pixel 176) + lab foundation.
    for x in range(PLATFORM_X0, 124):
        scene[32][x] = LIGHT_GREY
        scene[33][x] = DARK_GREY
        scene[34][x] = BLUE
    for x in range(124, PLATFORM_X1 + 1):
        scene[32][x] = DARK_GREY
        scene[33][x] = BLUE
        scene[34][x] = BLUE

    return scene


# ---------------------------------------------------------------------------
# Quantisation to 4 colours per cell (black background + 3 channel colours)
# ---------------------------------------------------------------------------
def dist(c1, c2):
    a, b = PAL[c1], PAL[c2]
    return sum((x - y) ** 2 for x, y in zip(a, b))


def choose_cell_attrs(scene, cell_r, cell_c, light_color=None):
    """Return (screen_attr, color_attr, pixel code map) for one cell."""
    counts = {}
    pixels = []
    for ly in range(8):
        for lx in range(4):
            col = scene[cell_r * 8 + ly][cell_c * 4 + lx]
            pixels.append(col)
            if col != BLACK:
                counts[col] = counts.get(col, 0) + 1

    if light_color is not None:
        others = [c for c in counts if c != light_color]
        others.sort(key=lambda c: -counts[c])
        if len(others) > 2:
            print(f"WARN light cell ({cell_r},{cell_c}) has extra colours {others}")
            others = others[:2]
        while len(others) < 2:
            others.append(0)
        c1, c2, c3 = others[0], others[1], light_color
        # Map any missing/approximate colours to nearest chosen channel.
        def code_of(col):
            if col == BLACK:
                return 0
            if col == light_color:
                return 3
            if col == c1:
                return 1
            if col == c2:
                return 2
            cand = [x for x in (c1, c2) if x]
            if not cand:
                return 0
            return 1 if c1 and (not c2 or dist(col, c1) <= dist(col, c2)) else 2
    else:
        present = sorted(counts.keys(), key=lambda c: -counts[c])
        if len(present) <= 3:
            chosen = list(present)
        else:
            print(f"WARN cell ({cell_r},{cell_c}) has >3 colours: {present}; approximating")
            import itertools
            best = None
            best_cost = 1 << 60
            for combo in itertools.combinations(present, 3):
                cost = 0
                for col in pixels:
                    if col == BLACK:
                        continue
                    if col in combo:
                        continue
                    cost += min(dist(col, c) for c in combo)
                if cost < best_cost:
                    best_cost = cost
                    best = combo
            chosen = sorted(best, key=lambda c: -counts.get(c, 0))
        # Assign by descending frequency to channel 1,2,3.
        chosen.sort(key=lambda c: -counts.get(c, 0))
        while len(chosen) < 3:
            chosen.append(0)
        c1, c2, c3 = chosen[0], chosen[1], chosen[2]

        def code_of(col):
            if col == BLACK:
                return 0
            if col == c1:
                return 1
            if col == c2:
                return 2
            if col == c3:
                return 3
            cand = [c for c in (c1, c2, c3) if c]
            if not cand:
                return 0
            bestc = min(cand, key=lambda c: dist(col, c))
            return (1, 2, 3)[(c1, c2, c3).index(bestc)]

    screen_attr = ((c1 & 0xF) << 4) | (c2 & 0xF)
    color_attr = c3 & 0xF
    return screen_attr, color_attr, code_of


def build_bitmap_data(upgraded_lab=False, window_cells=None):
    if window_cells is None:
        window_cells = WINDOW_CELLS
    # Identify animated light cells.
    light_meta = {}
    light_meta[BEACON_CELL] = RED
    for cell in window_cells:
        light_meta[cell] = YELLOW

    # Static cells rows 0..3.
    scene0 = build_scene(0, upgraded_lab)
    screen_attrs = [0] * (ROWS * COLS)
    color_attrs = [0] * (ROWS * COLS)
    code_maps = {}

    for r in range(4):
        for c in range(COLS):
            idx = r * COLS + c
            lc = light_meta.get((r, c))
            sa, ca, cmap = choose_cell_attrs(scene0, r, c, lc)
            screen_attrs[idx] = sa
            color_attrs[idx] = ca
            code_maps[(r, c)] = cmap

    # Ocean/platform cells rows 4..6.
    # Platform cell: 00=black, 01=light grey, 10=dark grey, 11=blue (water)
    # Shore/coast cell (row 4): 00=black, 01=blue (land/water base),
    # 10=dark grey (rocky shore edge), 11=accent (white foam or light blue,
    # swapped per phase by the colour-RAM table).
    # Deep cell (rows 5-6): 00=black, 01=blue, 10=cyan, 11=light blue.
    platform_map = {BLACK: 0, LIGHT_GREY: 1, DARK_GREY: 2, BLUE: 3}
    shore_map = {BLACK: 0, BLUE: 1, DARK_GREY: 2, WHITE: 3}
    deep_map = {BLACK: 0, BLUE: 1, CYAN: 2, LIGHT_BLUE: 3}
    ocean_screen_attrs = []
    ocean_color_attrs = []
    for p in range(OCEAN_PHASES):
        sa_phase = []
        ca_phase = []
        for r in range(4, ROWS):
            for c in range(COLS):
                is_platform = (r == 4 and PLATFORM_COL0 <= c <= PLATFORM_COL1)
                if is_platform:
                    sa_phase.append((LIGHT_GREY << 4) | DARK_GREY)
                    ca_phase.append(BLUE)
                    code_maps[(r, c)] = platform_map
                elif r == 4:
                    sa_phase.append((BLUE << 4) | DARK_GREY)
                    cx = c * 4 + 1.5
                    ca_phase.append(WHITE if swash_local(cx, p) > 0.25 else LIGHT_BLUE)
                    code_maps[(r, c)] = shore_map
                else:
                    sa_phase.append((BLUE << 4) | CYAN)
                    ca_phase.append(LIGHT_BLUE)
                    code_maps[(r, c)] = deep_map
        ocean_screen_attrs.append(sa_phase)
        ocean_color_attrs.append(ca_phase)
    for r in range(4, ROWS):
        for c in range(COLS):
            idx = r * COLS + c
            oidx = (r - 4) * COLS + c
            screen_attrs[idx] = ocean_screen_attrs[0][oidx]
            color_attrs[idx] = ocean_color_attrs[0][oidx]

    def encode_scene(scene, cell_rows, rows_offset, cell_cols, col_offset):
        """Encode selected cells of scene into 8*rows lines of bitmap bytes."""
        out = []
        for r in range(rows_offset, rows_offset + cell_rows):
            for ly in range(8):
                y = r * 8 + ly
                line = [0] * COLS
                for c in range(COLS):
                    if c < col_offset or c >= col_offset + cell_cols:
                        continue
                    cmap = code_maps[(r, c)]
                    byte = 0
                    for fx in range(4):
                        col = scene[y][c * 4 + fx]
                        if callable(cmap):
                            code = cmap(col)
                        elif col in cmap:
                            code = cmap[col]
                        else:
                            # clamp to nearest palette entry in map
                            cand = [k for k in cmap if k != BLACK]
                            bestc = min(cand, key=lambda k: dist(col, k))
                            code = cmap[bestc]
                        byte |= (code & 3) << (6 - 2 * fx)
                    line[c] = byte
                out.append(line)
        return out

    # Static rows 18-21 (4 character rows = 32 bitmap lines).
    static_lines = encode_scene(scene0, 4, 0, COLS, 0)

    # Ocean phases rows 22-24 (3 character rows = 24 bitmap lines).
    ocean_phases = []
    for p in range(OCEAN_PHASES):
        sc = build_scene(p, upgraded_lab)
        ocean_phases.append(encode_scene(sc, 3, 4, COLS, 0))

    static_bytes = linear_to_cellmajor(static_lines, 4)
    phase_bytes = [linear_to_cellmajor(ph, 3) for ph in ocean_phases]
    return (static_bytes, phase_bytes,
            {"screen": screen_attrs, "color": color_attrs},
            {"screen": ocean_screen_attrs, "color": ocean_color_attrs})


def main():
    static_lines, ocean_phases, attrs, ocean_attrs = build_bitmap_data()

    # Light cell addresses: color RAM base for screen row 18 + cell index.
    color_base = 0xD800 + 18 * 40
    light_cells = []
    light_cells.append(color_base + BEACON_CELL[0] * 40 + BEACON_CELL[1])
    for r, c in WINDOW_CELLS:
        light_cells.append(color_base + r * 40 + c)

    # Animated colours per phase: [beacon, window, window].  The two 4-step
    # patterns repeat across the 8 ocean phases to keep their old timing.
    beacon_seq = [RED, RED, BLACK, BLACK] * 2
    window_seq = [YELLOW, WHITE, YELLOW, ORANGE] * 2
    light_colors = [[beacon_seq[p], window_seq[p], window_seq[p]]
                    for p in range(OCEAN_PHASES)]

    # Level-20 upgraded lab data (bitmap/attr block + light tables).
    up_static, up_ocean, up_attrs, _ = build_bitmap_data(
        upgraded_lab=True, window_cells=UPGRADED_WINDOW_CELLS)
    up_light_cells = [color_base + BEACON_CELL[0] * 40 + BEACON_CELL[1]]
    for r, c in UPGRADED_WINDOW_CELLS:
        up_light_cells.append(color_base + r * 40 + c)
    up_light_colors = [
        [beacon_seq[p]] + [window_seq[p]] * len(UPGRADED_WINDOW_CELLS)
        for p in range(OCEAN_PHASES)
    ]
    lab_blocks = {
        "std_bitmap": lab_bitmap_chunk(static_lines),
        "up_bitmap": lab_bitmap_chunk(up_static),
        "up_screen": lab_attr_chunk(up_attrs["screen"]),
        "up_color": lab_attr_chunk(up_attrs["color"]),
        "up_light_cells": up_light_cells,
        "up_light_colors": up_light_colors,
    }
    emit_inc(static_lines, ocean_phases, attrs, light_cells, light_colors,
             ocean_attrs, lab_blocks=lab_blocks)
    save_preview(static_lines, ocean_phases, attrs)
    print("wrote", OUT_INC, "and", OUT_PREVIEW)
    print("light cells:", [hex(a) for a in light_cells])
    print("upgraded light cells:", [hex(a) for a in up_light_cells])

    save_preview(up_static, up_ocean, up_attrs,
                 out_path=OUT_UPGRADED_PREVIEW,
                 crop_cells=(29, 0, 39, 4),
                 crop_path=OUT_UPGRADED_CROP)
    print("wrote", OUT_UPGRADED_PREVIEW, "and", OUT_UPGRADED_CROP)


if __name__ == "__main__":
    main()
