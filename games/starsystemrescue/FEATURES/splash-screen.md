# Feature: Boot splash screen (concept)

**Status:** Implemented (2026-12-22). The boot splash is a separate
`SPLASH` PRG built from `src/splash.asm` and included as the first file
in `build/starsystemrescue.d64`, followed by the unchanged game PRG
`STARSYSTEMRESCUE`. `tools/generate_splash.py` generates
`src/data/splash.inc` from `reference/CoverArt.jpeg` via the framework
`c64devk image` converter; the splash waits 250 frames (~5 s) or
Fire/Space, KERNAL-loads the game, and returns through the `$C000`
trampoline to game entry `$080D`. See README/TESTING/spec.md for the
implemented details and verification; the design notes below remain as
the concept record.

## Goal

Show a painted splash screen when the game boots, before the existing
story intro and title screen, and distribute the game as a `.d64`
disk image containing a small splash loader PRG plus the game PRG.

The splash is a poster-style key illustration for *STAR SYSTEM RESCUE*:
the title logo, two winged armoured cyber-demons firing beams, a
saucer-like rescue ship with exhaust/laser beams, and a La Guaira-inspired
futuristic coastal city with palms, beach, and ocean surf at sunset.

## Concept mockup

Source art supplied by the user in `reference/`:

- `reference/CoverArt.jpeg` — high-resolution cover illustration
  (2304×1728, cream print border included).
- `reference/CoverArtReduced.jpeg` — pixel-styled variant (2048×1536).

Generated concept mockups:

- `reference/splash_concept_preview.png` — 3× nearest preview
  (960×600).
- `reference/splash_concept_native.png` — native 320×200 physical
  pixels.
- `tools/convert_splash_reference.py` — thin wrapper around the framework
  `c64devk.bitmap` module (`c64devk image`): crops the cream border from
  `CoverArt.jpeg` (`72,71–2232,1657`), scales to 160×200 fat pixels,
  applies a mild saturation/contrast boost, and quantises to the C64
  palette under the multicolor cell constraints below. It uses an 8×8
  ordered (Bayer) dither inside each cell's chosen four-colour palette,
  attenuated by a detail mask so smooth sky/sunset/ocean gradients blend
  while title edges and metal highlights stay crisp; `--no-dither`
  reproduces the flat nearest-colour conversion.

The mockup is **C64-legal multicolor bitmap** in the same mode as the
existing coast band:

- 160×200 fat pixels = 320×200 physical pixels (40×25 cells of 8×8
  physical pixels / 4×8 fat pixels).
- Global background colour is black (`$00`).
- Every 8×8 cell uses at most 4 colours total (black + up to 3 of the
  remaining 15 C64 palette colours). The mockup uses palette indices
  0–12, 14 and 15; 371 of the 1000 cells use the full 4-colour budget.
- This is a reference conversion to judge composition and legibility,
  not final pixel art. The automatic quantiser still trades some city
  and sky detail into coarse colour patches; final art should keep the
  composition but hand-clean the title, sky, city windows, and the
  wing/body highlights within the same constraints.

Optional C64 border treatment: set the VIC border colour (`$D020`) to
light grey (`$0F`) or yellow (`$07`) to echo the cream frame in the
reference art; no screen pixels needed.

## Composition (160×200 fat-pixel layout, matching the reference)

- **Title (top, rows 0–6):** two stacked lines, `STAR SYSTEM` over
  `RESCUE`, centred. Orange/yellow gradient letters with a blue/cyan
  outline and dark shadow, in front of the starfield and wing tips.
- **Starfield / sky (rows 0–15):** black space with blue/purple nebula
  shading, scattered stars, a bright orange star/planet upper-left, and
  a warm sunset sky gradient building toward the right-hand horizon.
- **Winged cyber-demons (rows 3–17):** two chrome-armoured, horned
  demons with bat-like wings. The smaller one hovers upper-left with a
  blue-white eye/beam; the larger one dominates the upper-right, with
  spread metallic wings, red glowing eyes, orange fire breath, and
  clawed limbs reaching down toward the coast. They echo the in-game
  demon-hybrid fighters.
- **Rescue ship (centre, rows 9–16):** silver saucer/disc-shaped
  rescue ship with a blue-lit rim and underside, firing cyan beams and
  a blue-white/orange exhaust plume downward-left. Note: this is a
  poster-style saucer rather than the small in-game fighter sprite.
- **Coastal city (lower band, rows 13–21):** palm trees at the left
  edge, futuristic domed buildings, a tall tower/observatory with a
  spire, curved-roof structures and a pier along the shore, with warm
  lit windows and a sunset horizon behind.
- **Beach and ocean (rows 19–25):** sandy beach with rocks and palm
  shadows on the left/centre; blue water with cyan/white waves and
  foam sweeping into the beach on the right; orange sunset reflections
  near the distant shore.

## Motion / timing concept

The base splash can be a single static frame. Optional cheap animation
using the same 8 KB bitmap and palette-cycling/attribute animation:

- Twinkling stars (cycle a few screen/colour-RAM cells).
- Flickering explosion/fire cells around the laser impact and claws.
- Throbbing laser/ship exhaust cells.
- Occasional ocean glint/swell colour cycling.
- Optional short title jingle on SID voice 1 (the spec already allows a
  title jingle; gameplay sound remains unchanged).

Interaction:

- Show for a short timeout (suggest ~4–6 seconds / 200–300 PAL frames),
  then advance automatically to the existing story intro.
- Fire (joystick port 2) or Space skips immediately.
- No busy-wait: use a simple frame-counter loop (wait raster line 250
  like the main loop) so timing stays 50 Hz PAL.
- Optional small `PRESS FIRE` prompt near the bottom once a short
  minimum display time has elapsed.

## Disk / boot design (proposed)

Distribute a single `.d64` built with `c1541` (already available):

- **File 1 (first directory entry):** `SPLASH` — standalone PRG loaded
  at `$0801` by the user's `LOAD"*",8,1` (or VICE autostart).
- **File 2:** the existing game PRG (`starsystemrescue.prg`,
  unchanged).

Boot flow:

1. `SPLASH` starts, sets up multicolor bitmap mode, loads its 8 KB
   bitmap at `$2000–$3FFF`, screen attributes at `$0400–$07E7`, and
   colour RAM at `$D800–$DBE7`; border/background set as chosen.
2. Display splash until timeout or fire/Space.
3. Call KERNAL `SETNAM` (`$FFBD`) / `SETLFS` (`$FFBA`) / `LOAD`
   (`$FFD5`) for the game file with secondary address 1 (load to its
   header address `$0801`). Keep `$01 = $37` and KERNAL intact during
   the load.
4. Jump to `$0801` through a tiny trampoline copied into safe RAM at
   `$C000–$CFFF` (`JMP $0801`), because the game load overwrites the
   splash PRG at `$0801–$6FFF` — including the return address if the
   load call returned normally.
5. Game init clears zero page, sets its own VIC mode/screen/IRQs, and
   enters the existing story intro. Verify the splash's bitmap mode and
   colour RAM do not leak into the game screen.

Disk space is ample: the game is ~105 blocks of 664; the splash PRG
plus bitmap art fits comfortably alongside it. On stock 1541 hardware
the second load adds a wait after the splash (art stays on screen);
VICE and TheC64 load it quickly. A custom fastloader is out of scope
for the first pass.

The game PRG itself stays untouched (no memory-map changes to the game
needed for this approach). The splash uses its own `$0801` code layout
and bitmap buffer; `make dist` would build both PRGs and assemble the
`.d64`.

## Open questions for review

1. Is the quantised CoverArt direction right to use as the splash?
   The concept conversion still needs hand cleanup (title colour
   bands, black sky dither, city windows, highlight cleanup); how far
   should that cleanup go?
2. Keep the saucer-style rescue ship from the poster art, or redraw
   the ship area to match the in-game fighter sprite?
3. Static poster or light palette-cell animation (stars/fire/laser)? If
   animated, is a SID title jingle wanted?
4. Timeout duration and skip behaviour (`press fire` prompt or silent
   timeout)?
5. Border treatment: full-bleed dark border, or light-grey border to
   echo the cream frame?
6. Disk file names: `SPLASH` + `STARSYSTEMRESCUE` (15 characters, legal
   but long) or shorter names such as `SPLASH` + `SSR GAME`?
7. Should the title logo stay in multicolor bitmap, or would a sharper
   hi-res sprite/overlay be preferred for legibility?

## Acceptance criteria (once implemented)

1. `make dist` produces `build/starsystemrescue.d64` containing the
   splash PRG as the first directory entry and the game PRG second;
   `c1541 -list` confirms names and order.
2. In VICE PAL, `LOAD"*",8,1` + `RUN` (and VICE autostart) shows the
   splash, which matches the approved concept within multicolor
   constraints.
3. Fire or Space skips to the story intro; unattended boot advances
   after the timeout.
4. The game initialises cleanly from the splash load path (no residual
   bitmap mode, garbage on screen, stale sprites, colour-RAM bleed, or
   IRQ/vector issues) and plays identically to the direct PRG boot.
5. The game PRG is unchanged and still boots standalone if loaded
   directly.
6. Capture VICE screenshots of the splash and the following intro for
   verification, and update `spec.md`, `README.md`, `TESTING.md`,
   `CHANGELOG.md` when the concept is implemented.
