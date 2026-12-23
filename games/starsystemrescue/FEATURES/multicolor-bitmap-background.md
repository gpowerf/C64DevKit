# Feature: Multicolor bitmap background band (rows 18–24)

**Status:** Implemented (2026-12-20); dithered reference look implemented
(2026-12-23). Rows 18–24 render the multicolor bitmap coast band; generated
data lives in `src/data/background.inc` and the renderer/animation in
`src/background.asm`.

## 2026-12-23 update — dithered reference look

The band art is now quantised from the two dithered look mockups
`reference/proposed_basic_background.jpeg` (standard base) and
`reference/proposed_evolved_background.jpeg` (level-20 base) at C64
multicolor fat-pixel resolution (160×56) using ordered dithering, keeping the
mockups' blended shading within black background + at most three additional
palette colours per 8×8 cell. The beacon and arch-window cells force their
accent colour onto the colour-RAM channel so light animation still works by a
single nibble write per cell.

- **Static rows 18–21:** each base variant has a full 4-row static block
  (1280-byte cell-major bitmap + 160-byte screen attrs + 160-byte colour
  attrs). `draw_lab` swaps the whole block (not just a lab sub-rectangle) on
  `level >= 20`; both variants stay in BGDATA so a new game restores the
  standard scene.
- **Animated ocean rows 22–24:** the mockup ocean is quantised once into fixed
  region palettes (platform / shore / deep water), then eight phases are
  derived: deep swells (rows 5–6 of the band) are displaced by a phase-shifted
  travelling wave, the shore water columns on row 4 get a small swash
  displacement, and the existing 8-phase shore accent palette swap (white
  foam during active swash, light blue in calm/receded phases) is retained.
  Ocean screen attributes are shared across phases; only the 120-byte colour
  table changes per phase.
- **Data layout:** BITMAP (`$3680–$3F3F`) holds the standard static block
  (1280 bytes) + ocean phase 0 (960 bytes). BGDATA (`$4000–$6B5D`) holds both
  static blocks (bitmap + attrs), shared ocean screen attrs (120 bytes),
  `ocean_color_0..7` (8×120 bytes), `ocean_phase_1..7` (7×960 bytes; phase 0
  is aliased to `OCEAN_BITMAP`), and the 3-cell standard / 4-cell upgraded
  light tables.
- **Previews:** `reference/avila_lab_band_final_preview.png`,
  `reference/avila_lab_band_level20_prototype.png` and
  `reference/avila_lab_level20_prototype.png` are regenerated from the
  quantised tables.

Implementation notes / corrections discovered during VICE verification:

- **MCM bit is required too:** multicolor bitmap needs both BMM (`$D011`
  bit 5) and MCM (`$D016` bit 4); the raster split toggles both bits
  (`$1B/$C8` text ↔ `$3B/$D8` bitmap).
- **Bitmap layout is cell-major:** each 8×8 character cell owns eight
  contiguous bitmap bytes (one per scanline), cells row-major; not linear
  40 bytes per scanline. Generator and copies use this order.
- **Raster split:** direct hardware IRQ vector in RAM under KERNAL
  (`$01=$35`, I/O mapped); top compare line 194 with the mode write timed
  into blanking before row 18 (line 195), bottom restore at line 251.
- **Per-frame budget:** ocean rows are spread over three consecutive frames
  (one 320-byte character row per frame) after each 4-frame phase tick;
  measured worst PLAY phase-tick frame ~10,513 cycles (~9,143 cycles
  headroom in the 19,656-cycle PAL frame).
- **Final art:** `tools/generate_background.py` authors the 160×56 band
  programmatically (Ávila ridge/tower, lab, platform at band line 32 /
  pixel 176, 8-phase surf loop, per-phase ocean attributes, beacon/arch
  light colour-RAM tables) and writes
  `reference/avila_lab_band_final_preview.png`.
- **Swash animation:** an 8-phase `SWASH` table washes the waterline up
  onto the shore over phases 0–3 and recedes over phases 4–7 (uneven across
  x so surf rolls in). The top ocean row is land/shore: blue land, a
  dark-grey wet shore band that widens as the water pulls back, a lacy
  white foam edge with holes, trailing foam flecks on the water, and white
  foam remnants left on the wet shore. Under the platform/lab the waterline
  is clamped to at least rel y 5.0 so the platform/foundation stay clear
  above the high-water line. Row-4 shore cells use palette codes
  `00`=black, `01`=blue, `10`=dark grey, `11`=accent; per-phase ocean
  attribute tables swap the accent between white during active swash
  (`swash_local > 0.25`) and light blue in calm/receded phases. Deep rows
  keep black/blue/cyan/light-blue with rolling swells and sparse horizontal
  ripple dashes. BGDATA holds the eight 960-byte phase bitmaps plus
  8×120-byte ocean screen/colour attribute tables.

## Goal

Replace the rejected character-tile background with a painted C64
**multicolor bitmap** band covering screen rows **18–24** (320×56 physical
pixels / 160×56 double-wide pixels), while rows 0–17 stay in the existing
text mode for the HUD, title/intro/game-over text, starfield, and moon.

The background must depict:

- **Mount Ávila from the ocean side:** shallow twin-peak ridge spanning
  left-to-right across the whole width; left peak carries a small
  tower/antenna; right peak rises behind the lab.
- **Modernist research lab on the right** (Mazinger/Photon Power Lab
  inspired): modernist white/light-grey structure, dark purple-blue walls,
  cyan/blue glass, glowing yellow arched window, mast/beacon, pier-less
  landing platform.
- **Landing platform:** a wide platform extending left from the lab at the
  waterline — this is where the ship visually lands. Landing line stays at
  pixel 176 (top of row 22), so the platform deck should sit at row 22 top.
- **Animated ocean:** rows 22–24, 8-phase shoreline swash cycle with waves washing in/out over a wet shore band, lacy white foam edge and remnants, and shore palette swapping; platform/lab set back from the high-water line with a land margin.
- **Animated lab lights:** blinking mast beacon + pulsing arch window
  (user explicitly wanted ocean *and* lab lights animated).
- **Sky is solid black** — no blue/purple sky gradient or dithered sky bands.
  Moon and stars stay on the black sky (text mode rows 0–17); status-quo
  starfield can stay, optionally enhance the moon later.

## Reference and mockups

- `reference/avila_lab_reference.png` — user-supplied reference image.
- `reference/avila_lab_multicolor_preview.png` — full 160×200 C64
  multicolor conversion mockup (3× nearest preview), with the sky gradient
  replaced by solid black while keeping moon/stars.
- `reference/avila_lab_multicolor_band_preview.png` — rows 18–24 band crop
  mockup (3× preview, black sky above the ridge).
- `reference/avila_lab_multicolor_native.png` — 320×200 physical-pixel
  full conversion.
- `tools/convert_reference_multicolor.py` — prototype converter used for the
  mockups (C64 palette quantisation, 4 colours per 8×8 cell, fat pixels).
  These mockups are auto-conversions to judge fidelity, not final art; the
  in-game band should be authored/tuned specifically for rows 18–24.

## Rejected approach (do not repeat)

Character-mode tiles were prototyped, screenshot-reviewed, and rejected as
unacceptable (`1 colour per 8×8 cell` produced ugly blocky mountains/lab).
Do not reintroduce a glyph-tile background. Use multicolor bitmap mode for
the rows 18–24 band.

## Screen split

- **Rows 0–17:** existing text mode (HUD rows 0–1, playfield text/stars,
  intro/title/game-over strings). No text/layout changes required.
- **Rows 18–24:** multicolor bitmap mode, 7 character rows = 56 physical
  raster lines. Mode switches via custom raster IRQ; do not rely on main-loop
  polling because screen transitions (`clear_screen` / background redraw)
  can overrun a frame and desync the split.
- Sprites continue overlaying normally in both regions (all 8 are in use).

## C64 technical design

### Multicolor bitmap constraints

- 160×200 double-wide pixels; each 8×8 physical cell = 4×8 fat pixels.
- 40×25 attribute cells; in bitmap mode screen RAM + colour RAM supply
  colour attributes for the cell:
  - bit pair `00` = global background `$D021` (use black `0`)
  - bit pair `01` = screen RAM **high nibble** (verified in VICE)
  - bit pair `10` = screen RAM **low nibble** (verified in VICE)
  - bit pair `11` = colour RAM low nibble
- Multicolor bitmap requires **both** BMM (`$D011` bit 5) and MCM
  (`$D016` bit 4); bitmap bytes are stored cell-major (8 contiguous bytes
  per 8×8 cell, one per scanline).
- Bitmap base `$2000`; `$D018 = $1A` selects screen `$0400`, charset
  `$2800`, bitmap `$2000`.
- Only bitmap bytes for displayed bitmap rows are fetched: rows 18–24 map to
  `$2000 + 144*40 = $3680` through `$3680 + 2240 - 1 = $3F3F`
  (`$3F40–$3FFF` unused). Rows 0–17 never fetch bitmap data because they are
  displayed in char mode.

### Memory map changes

Current baseline (after left-edge collision fix):
- ZEROPAGE `$0002–$0083` (reserved `$02–$8F`; free `$84–$8F`)
- CODE `$0801–$1C20`
- SPRITES `$2000–$223F`
- DATA `$2240–$24B9`
- Charset currently copied to `$3000–$37FF`
- Screen RAM `$0400–$07E7`, sprite pointers `$07F8–$07FF`

Required changes:
1. Relocate charset from `$3000` to **`$2800–$2FFF`** (safe: DATA ends
   `$24B9`, free `$2500–$27FF`). Update `CHARSET` constant, charset copy
   destination, and `VIC_MEMPTR` (`$D018 = $1A`).
2. Put the row 18–24 bitmap bytes at **`$3680–$3F3F`**.
3. Extend `starsystemrescue.cfg`/PRG image so bitmap band (and any source
   tables if loaded) is present at runtime. Simplest: extend MAIN to
   `$3FFF` with fill and add a `BITMAP` segment at offset for `$3680`
   (PRG grows to ~14 KB); if extra source data is needed, place it at
   `$4000+` in a new memory area/segment (C64 RAM is free there for this
   game; BASIC is not used after SYS).
4. Screen RAM rows 18–24 store multicolour attribute nibbles, not character
   codes; ensure `clear_screen`/text routines never leave char codes there
   while bitmap mode is active (renderer writes attributes for the band).

Implemented layout (2026-12-23): CODE `$0801–$1F4C`; SPRITES `$2000–$22FF`;
DATA `$2300–$258B`; charset `$2800–$2FFF`; BITMAP `$3680–$3F3F` (2240 bytes:
standard static block + ocean phase 0); BGDATA `$4000–$6B5D` (standard and
upgraded full 4-row static blocks with attrs, shared ocean screen attrs, 8
ocean colour tables, 7 further ocean phase bitmaps, light tables; BGDATA
window `$4000–$6FFF`); ZEROPAGE `$0002–$0089`.

**Level-20 lab upgrade:** from level 20 onward the static rows 18–21 block is
swapped for the upgraded dithered scene from
`proposed_evolved_background.jpeg` (futuristic white concave A-frame base with
spire-topped apex, swept roof cap, tall black-outlined arched portal window
with a light-blue glint, cyan skylight and side glass, white/dark-grey mast
tower with beacon). `draw_lab` copies the chosen full 4-row static bitmap
block (1280 bytes) and its screen/colour attribute blocks (160 bytes each),
then `apply_light_colors` animates three window cells plus the beacon (four
light cells) instead of two plus beacon. Both standard and upgraded static
blocks are retained so a new game restores the standard scene.

### Raster split / IRQ

- Replace interrupt-disabled setup with custom VIC raster IRQ:
  - Set `$0314/$0315` to handler; enable `$D01A` bit 0; set `$D012`
    compare line; `cli` after init.
  - Handler acknowledges `$D019`, toggles BMM (`$D011` bit 5) **and MCM**
    (`$D016` bit 4) together (`$1B/$C8` ↔ `$3B/$D8`) at the two split
    lines, and updates `$D012` for the next boundary. Keep `$D018 = $1A`.
    Implemented with a direct IRQ vector in RAM under KERNAL (`$01=$35`)
    at compare lines 194 (write timed into blanking before line 195) and
    251.
  - Expected PAL boundaries: row 18 starts near raster line 195; restore
    text mode at/after line 250 (row 24 bottom) — **verify exact lines in
    VICE and adjust for no glitch on first/last band line**. Preserve
    existing `wait_raster` line 250 sync and 50 Hz gameplay.
  - Handler can clobber A/X/Y and exit via KERNAL `$EA31`/verify `$EA81`
    restore path; ensure long screen redraws cannot desync the split.

### Background renderer / animation

- Replace `draw_earth` with multicolor background draw:
  - Draw text-mode sky/stars/moon in rows 0–17 (keep current `draw_stars`;
    optional moon/dither glyphs in char mode).
  - Write bitmap band bytes `$3680–$3F3F`, screen RAM attribute bytes for
    rows 18–24 (`SCREEN + 18*40`), and colour RAM bytes rows 18–24.
  - Call on screen setup (`enter_intro`, `enter_title`, `enter_gameover`,
    `setup_play_screen`) after `clear_screen`.
- `update_background` called from `main_loop` on phase ticks
  (`frame_ctr & 3 == 0`, phase `(frame_ctr >> 2) & 7`) applies the per-phase
  ocean screen/colour attributes for rows 22–24, updates lab light colour
  nibbles, and starts the three-frame ocean row copy. Shore cells swap
  their accent colour (white foam during active swash / light blue in
  calm/receded phases) from the per-phase tables.
- **Ocean animation performance:** the 960-byte ocean bitmap is staged one
  320-byte character row per frame over three frames; the phase-tick frame
  also copies 120 screen + 120 colour attribute bytes. Measured worst
  phase-tick frame ~10,513 cycles, comfortably inside the 19,656-cycle PAL
  frame.
- Lab lights: beacon colour and glowing arch window cells pulse on the same
  phase tick using the 8-phase table (the 4-step blink/pulse pattern
  repeats twice, preserving the original timing).
- Landing line remains pixel 176 (top of row 22). Keep landing trigger,
  collision boxes (including `COLLISION_X_OFFSET` fix), scoring, and all
  gameplay logic unchanged.

## Implementation checklist (fresh session)

1. Read this doc + `reference/avila_lab_reference.png` and the three
   `reference/avila_lab_multicolor_*` previews; review spec/README current state.
2. Update `starsystemrescue.cfg` for `$3680` bitmap data (and extend if
   needed); relocate charset to `$2800`, update `$D018`/copy code.
3. Add raster IRQ split (enable IRQ safely; verify lines in VICE).
4. Author/import final 160×56 multicolor band art:
   - static bitmap + screen/colour attributes for rows 18–21
     (Ávila twin peaks + lab + tower)
   - platform at row 22 right/over water (ship landing visual)
   - ocean rows 22–24 phase frames (8-phase surf loop) + per-phase ocean
     attributes + animated lab light attrs
   - reference mockups/quantiser available as starting point; art must read
     clearly at 160×56 with 4 colours per 8×8 cell.
5. Implement `draw_background` / `update_background`; wire into screen
   setup and main loop; remove old flat Earth draw.
6. Verify: `make clean && make` clean/map headroom; VICE screenshots for
   intro/title/play/gameover and ocean phases; PAL 50 Hz stability; HUD/text
   unchanged; landing line/platform alignment; collision regressions
   (left-edge fix included); lab beacon/arch pulsing.
7. Update `spec.md` §4 (La Guaira coast backdrop), `README.md`,
   `TESTING.md`, `CHANGELOG.md` once implemented.

## Known risks / cautions

- Raster split line/timing calibration and `$D011` bit handling; avoid
  one-line mode glitches during transitions.
- Bitmap mode attribute byte layout mapping (01/10 nibble order) must be
  confirmed against VICE.
- Ocean animation frame budget on 6502; stage updates.
- PRG load size/layout changes; verify both VICE autostart and `LOAD",8,1`
  paths.
- Do not regress the left-edge collision offset fix or existing tests.
