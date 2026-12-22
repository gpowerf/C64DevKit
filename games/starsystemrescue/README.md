# STAR SYSTEM RESCUE

Single-screen space rescue shooter for the
Commodore 64 (PAL, 50 Hz), written in 6502 assembly for `ca65`/`ld65`.
The rescue loop is a *Seaquest* reskin: fly up into the field, shoot
fighters, collect life pods, then return to Earth before fuel runs out.
It is a prequel to *LAST STAR SYSTEM*: rookie pilot José Gregorio
Guzmán flies an Icterus-class rescue ship from La Guaira on his first
watch.

## Build

Requirements:

- `cc65` toolchain (`ca65`, `ld65`)
- VICE `x64sc` for running
- `c1541` (VICE) for building the `.d64` image
- Python + Pillow + numpy only when regenerating `src/data/splash.inc`
  with `tools/generate_splash.py` (the generated `.inc` is checked in)

```sh
make            # builds the game PRG, splash PRG, and .d64 image
make run        # builds and launches VICE x64sc (PAL) with the game PRG
make run-splash # boots the .d64 in VICE (splash -> game; uses warp)
make dist       # builds only build/starsystemrescue.d64
make clean      # removes build/
```

If `ca65`/`ld65` are not on `PATH`, override them:

```sh
make CA65=/path/to/ca65 LD65=/path/to/ld65
```

Outputs:

- `build/starsystemrescue.prg` — standalone game PRG (BASIC stub `10 SYS 2061`).
- `build/splash.prg` — boot splash loader PRG (BASIC `SYS 2061`).
- `build/starsystemrescue.d64` — disk image with `SPLASH` first and
  `STARSYSTEMRESCUE` second.

Boot the disk with `LOAD"*",8,1` followed by `RUN` (or VICE/TheC64 disk
autostart). The splash loads the game by filename. The standalone game PRG
still boots directly to the story intro. Note that VICE's 1541 emulation is
slow for disk boot; `make run-splash` enables warp for the load (toggle warp
off in VICE for normal-speed play).

## Controls

| Input | Action |
|---|---|
| Joystick port 2 | Move in 4 directions; fire shoots forward |
| `Space` | Keyboard fallback for fire |

The ship is bounded to the playfield left and right (no wrap), like
*Seaquest*. Shots fly in the last horizontal direction moved (right by
default). Only one player shot exists at a time.

## Gameplay

- On boot from the `.d64`, a full-screen multicolor bitmap splash appears
  first for ~5 seconds (or press Fire/Space to skip), then the game loads
  and shows the story intro. The standalone game PRG starts at the intro.
  The story intro waits for fire and advances to the title screen.
- Collect up to **6 life pods** (cyan, sprites 5–6). The sixth pod plays a
  distinct high three-note cargo-full cue (instead of the normal pickup
  blip) and turns the cargo bar yellow to signal that it is time to land.
- Land on the La Guaira platform at the bottom of the playfield: all
  three landing legs (sprite columns 3–20) must be fully on the
  light-grey deck (deck pixel columns 144–247, so ship left edge
  X = 141–227); the rest of the hull may overhang slightly. Pressing down
  at the landing line anywhere else horizontally is a missed approach and
  costs a life.
- The HUD shows `LANDING 00` at the start; the display is the internal
  difficulty level minus one.
- On the platform, landing with **6 pods** completes the landing, awards
  `rescue_points × 6 + fuel_remaining × 10`, refills fuel and increases
  difficulty. The completion banner shows the landing number just completed
  (e.g. `LANDING 00`), then the HUD advances to the next landing.
- On the platform, landing with **1–5 pods** loses one pod and refills
  fuel, with no score or landing advance.
- On the platform, landing with **0 pods** costs a life.
- Fuel drains one unit every 12 frames (~24 s from 100). The 20-cell bar
  is two-toned: its leftmost 4 cells (0–20 fuel) are red and the other
  16 are green. At 0 the ship explodes; at ≤ 20 the bar flashes and the
  SID two-tone warning alarm (1200/800 Hz klaxon) every 50 frames.
- Fighters (16×12 demon-hybrid fighter, green on levels 1–4 and pink
  from level 5 onward; formations turn yellow from level 15 when they
  start firing, with a three-frame
  wings-up/mid/down ping-pong wing-flap animation and a 1–2 px upward
  bounce on the downstroke) and the top-of-field patrol ship (red) kill
  on contact.
  All enemies spawn just off-screen at a side edge and scroll into view
  so the player can see them coming. On even levels from
  level 2 (and every level from 21), the patrol ship appears from a side
  once cargo reaches 6 and fires downward shots when directly above the
  player.
- From level 10 through 21, 1-in-4 fighter spawns are **double-fighter
  formations**; from level 22 onward the chance rises to 1-in-2. One
  hardware sprite draws two 10×10 mini-fighters side by side, staggered
  5 px vertically (left at the bottom, right at the top) with
  opposite-phase three-frame wing flaps and the same 0/−1/−2/−1 px
  flap bounce as single fighters. Two staggered collision boxes track
  the bounced Y. Shooting either half destroys the pair for
  `2 × fighter_points`; touching either half kills the player. From
  level 15, formations also fire downward shots (90-frame cooldown after
  firing, ready from spawn) using the single shared enemy-shot slot,
  only when directly above the player.
- From level 20 onward, La Guaira's research lab upgrades into a grander
  futuristic white concave A-frame base (spire apex, swept roof cap, tall
  glowing arched portal, cyan skylight/side glass and mast tower); the
  standard lab returns on a new game.
- Three lives, hard cap 5; an extra life is awarded at every 25,000
  points (25,000, 50,000, 75,000, …). Score clamps at 999,999.
- High score persists in RAM until the C64 is reset.

## Boot Splash and Disk Image

The boot splash is a separate PRG (`src/splash.asm`) loaded first from the
`.d64`:

- Shows `reference/CoverArt.jpeg` converted to a full-screen VIC-II
  **multicolor bitmap** (160×200 fat / 320×200 physical pixels, ≤4 colours
  per 8×8 cell) by `tools/generate_splash.py` using the framework
  `c64devk image` converter. The generated tables live in
  `src/data/splash.inc`: 8000-byte cell-major bitmap at `$2000–$3F3F`,
  1000-byte screen attributes at `$3F40–$4327`, and 1000-byte colour
  attributes at `$4328–$470F`.
- Copies screen/colour tables to `$0400`/`$D800`, sets BMM+MCM
  (`$D011=$3B`, `$D016=$D8`) with `$D018=$18`, border/background black and
  sprites off.
- Waits 250 PAL frames (~5 s) or a Fire (joystick port 2) / Space rising
  edge.
- Blanks the display before loading (`$D011=$0B`, `$D016=$C8`), since the
  game load overwrites the splash bitmap and PRG at `$0801–$6FFF`.
- Calls KERNAL `SETNAM`/`SETLFS`/`LOAD` for `STARSYSTEMRESCUE` (device 8,
  secondary address 1) and returns through a trampoline at `$C000`
  (pushed as `$BFFF` because `RTS` increments) to the game entry `$080D`.
  The game load overwrites the splash PRG at `$0801–$6FFF`; `$C000–$CFFF`
  survives. A failed load shows a red border and waits for Fire to retry.
- The splash is static (no animation/music); the game initialises normally
  and enters the story intro.

`make` writes `build/splash.prg` and builds `build/starsystemrescue.d64`
with `c1541`, using lowercase destination names so c1541 stores standard
CBM uppercase filenames: `SPLASH` (first, 64 blocks) and
`STARSYSTEMRESCUE` (105 blocks). `LOAD"*",8,1` picks the splash. The game
PRG is unchanged and remains usable standalone.

## Multicolor Bitmap Coast Backdrop

Rows 18–24 are a VIC-II **multicolor bitmap** band (160×56 fat pixels, 4
colours per 8×8 cell) showing La Guaira from the sea: Mount Ávila’s shallow
twin peaks (left peak with a small tower/antenna), a modernist research lab
with white/light-grey structure, dark purple-blue walls, cyan/blue glass, a
glowing yellow arched window and a mast with blinking beacon, and a
pier-less landing platform whose deck top is pixel row 176 (top of row 22).
The ocean (rows 22–24) runs an 8-phase shoreline swash cycle along a wavy
coastline: waves wash in onto the land over phases 0–3 and recede over phases
4–7, moving a lacy white foam edge up and down with a dark-grey wet shore band
that grows as the water pulls back, leaving foam remnants on the wet shore.
The platform/lab foundation sit clear above the high-water line with a land
margin, and the ocean top edge is wavy (never a straight horizontal cut).
Shore cells swap an accent colour per cell/phase between white foam during
active swash and light blue in calm/receded phases (palette animation); deep
water stays black/blue/cyan/light-blue with rolling swells and sparse
horizontal ripple dashes. The lab lights pulse on the same 4-frame phase
tick; the beacon blinks on/off and the arch window cycles
yellow/white/yellow/orange. Rows 0–17 stay in standard text mode for the HUD,
intro/title/game-over text, stars and sprites.

A custom raster IRQ split enables both BMM (`$D011` bit 5) and MCM (`$D016`
bit 4) for lines 195–250 and restores standard text mode on line 251, so long
screen redraws cannot desync the split. Ocean row copies are spread across
three consecutive frames (one 320-byte character row per frame) to keep the
per-frame cost well inside the PAL 50 Hz budget. From level 20 the lab cell
block is swapped for the upgraded futuristic white concave A-frame variant
(standard and upgraded lab bitmap/attribute blocks are copied once per
background setup; the upgraded lab uses four animated light cells instead of
three). The band is generated by `tools/generate_background.py`; the full
background feature description lives in
`FEATURES/multicolor-bitmap-background.md` and mockups in `reference/`.

## Design Notes

### Source layout

| File | Role |
|---|---|
| `src/main.asm` | Entry point, hardware init, raster-synced main loop, input, state dispatch, story intro/title/game-over, screen and text helpers |
| `src/splash.asm` | Boot splash loader PRG: multicolor splash display, fire/space skip, timeout, KERNAL load, `$C000` trampoline |
| `src/data/splash.inc` | Generated multicolor splash bitmap, screen attributes, colour attributes |
| `splash.cfg` | `ld65` memory layout for the splash PRG (`MAIN` code, `SPLASH` data at `$2000`) |
| `tools/generate_splash.py` | Generates `src/data/splash.inc` and the final splash previews from `reference/CoverArt.jpeg` |
| `src/player.asm` | Player movement/shooting, shot update, collision boxes, death/respawn |
| `src/enemies.asm` | Fighters, patrol ship, enemy shot |
| `src/rescue.asm` | RNG, pods, fuel, landing, level-complete sequence |
| `src/hud.asm` | HUD rendering, BCD score arithmetic, extra lives, difficulty scaling |
| `src/sound.asm` | Table-driven non-blocking SID effects for voices 1 and 2 |
| `src/background.asm` | Raster split IRQ, multicolor bitmap band setup, ocean/light animation |
| `src/data/sprites.inc` | Eight hires 24×21 slot sprite blocks plus three double-fighter formation animation frames and the fighter wing-down frame (`.byte`) |
| `src/data/charset.inc` | Custom glyph patch table (ship, fuel, pod, star) |
| `src/data/screens.inc` | Story intro, title, and game text strings plus starfield table (rows 2–17) |
| `src/data/background.inc` | Generated multicolor bitmap band, screen/colour attributes, eight ocean phases with per-phase ocean attrs, light tables, standard/upgraded lab blocks and upgraded light tables |
| `src/zeropage.inc` | Hardware constants, game constants, zero-page variables |
| `starsystemrescue.cfg` | `ld65` memory layout (MAIN through `$3FFF`, BGDATA at `$4000–$6FFF`) |
| `tools/generate_background.py` | Generates `src/data/background.inc` and the final band preview |

### Runtime memory map

| Region | Use |
|---|---|
| `$0002–$0088` | Zero-page variables (reserved window `$02–$8F`; `$90–$FF` untouched) |
| `$0400–$07E7` | Screen RAM (rows 18–24 hold bitmap attribute bytes) |
| `$07F8–$07FF` | Sprite pointers `$80–$87` (fighter slots also use `$88–$8A` for formations and `$8B` for single-fighter wing-flap frame 3) |
| `$0801–$080C` | BASIC `SYS 2061` stub |
| `$080D–$1E3D` | Code (extends into the previously free `$1000–$1FFF` region) |
| `$2000–$21FF` | Eight 64-byte slot sprite blocks |
| `$2200–$22BF` | Three 64-byte double-fighter formation animation blocks (pointers `$88–$8A`) |
| `$22C0–$22FF` | Demon-hybrid fighter wing-down frame sprite block (pointer `$8B`) |
| `$2300–$255D` | Read-only data tables (strings, starfield, glyph patch, sound sequences) |
| `$2800–$2FFF` | 2 KB custom charset copied from the character ROM at init |
| `$3680–$3F3F` | Multicolor bitmap band for rows 18–24 (2240 bytes, cell-major) |
| `$4000–$6AAD` | Background source tables (8 ocean phases, per-phase ocean attrs, band attrs, light tables, standard/upgraded lab bitmap blocks, upgraded lab attrs/light tables; BGDATA window `$4000–$6FFF`) |
| `$D800–$DBE7` | Color RAM (rows 18–24 hold bitmap colour attributes; full hardware range) |

**Splash PRG (`build/splash.prg`):** `$0801–$0978` code/data, `$2000–$3F3F`
8000-byte multicolor bitmap (`splash_bitmap`), `$3F40–$4327` screen
attributes (`splash_screen`), `$4328–$470F` colour attributes
(`splash_color`); `$0002–$0008` zero-page scratch. It is loaded before the
game and overwritten by the game load; only the `$C000` trampoline
survives into the jump.

### Technical highlights

- **Frame loop:** raster-polled on line 250 (`$D012`); exactly one game
  tick per PAL frame. No KERNAL I/O in the loop.
- **Sprites:** all eight VIC-II slots are used, hires mode, each colour
  set via `$D027–$D02E`; inactive sprites are parked at `Y = 255`.
  Nine-bit X uses `$D010` for every object. Fighter slots switch their
  64-byte pointer to the formation animation blocks `$88–$8A` at
  `$2200–$22BF` for double-fighters; no sprite multiplexing is used. The
  formation art holds two staggered 10×10 mini-fighters (left/bottom at
  Y offset 8, right/top at Y offset 3) flapping in opposite phase across
  three combined frames (`$88` left up/right down, `$89` both mid, `$8A`
  left down/right up, ping-ponged through `$89`). Single fighters and
  formations both add a flap-phase bounce offset (`fx_bounce`, 0/1/2/1 px
  for wings up/mid/down/mid) so the downstroke pushes the body upward,
  and their collision boxes track the bounced Y.
  Game logic and collisions use 320×200 screen-pixel coordinates; every
  VIC-II sprite write adds the hardware origin offset `(+24, +50)`
  (`SPRITE_X_OFFSET` / `SPRITE_Y_OFFSET`), so the ship lands on the
  Earth line at pixel 176 and the playfield top sits just below the HUD.
- **Collision:** manual AABB tests with the per-object boxes from §5 of
  the spec; no reliance on `$D01E`. Double-fighter formations are tested
  against two staggered 10×10 boxes, one per mini-fighter at X offsets 0
  and 14 and Y offsets 8 (left/bottom) and 3 (right/top), with both boxes
  following the formation's flap bounce (`check_fighter_hit`), for both
  player and shot collisions. Every collision-box X coordinate is shifted
  by `COLLISION_X_OFFSET` (`+24`, the VIC-II sprite origin) so enemies
  entering from the left edge (`x = -24..-1`) use non-negative 16-bit
  box coordinates and collide over their visible pixels too.
- **Scoring:** score and high score are stored as three packed-BCD bytes,
  making 6-digit display and the 25,000-point extra-life thresholds cheap
  and exact. `add_score_16` converts a 16-bit binary award to BCD and adds
  it in decimal mode.
- **RNG:** 8-bit LFSR (x⁸+x⁴+x³+x²+1, mask `$1D`), seeded from the frame
  counter whenever `TITLE` is entered.
- **Sound:** two small voice sequencers consume 6-byte note entries
  (`duration, freq_lo, freq_hi, ctrl, AD, SR`) from tables, triggered by
  events and advanced from the frame loop; all eight effects are
  non-blocking and silence the voice when their sequence ends. The
  cargo-full cue (`sfx_cargofull_tbl`, C6–E6–G6 pulse) replaces the
  pickup blip on the sixth pod.
- **Coast backdrop / raster split:** rows 0–17 use standard text mode;
  a direct hardware raster IRQ (vector in RAM under KERNAL with `$01=$35`,
  I/O still mapped) fires at line 194 to enable BMM+MCM just before row 18
  and at line 251 to restore text mode below row 24. Both BMM (`$D011`
  bit 5) **and** MCM (`$D016` bit 4) are required for multicolor bitmap
  mode. The 2240-byte band is stored cell-major at `$3680–$3F3F` with
  `$D018=$1A` (bitmap base `$2000`, charset base `$2800`); pair mapping is
  `00`=black, `01`=screen-RAM high nibble, `10`=screen-RAM low nibble,
  `11`=colour-RAM low nibble. Eight 960-byte ocean phases plus per-phase
  120-byte ocean screen/colour attribute tables live in `$4000–$67FD`; the
  level-20 lab blocks, upgraded attributes and four-cell light tables extend
  BGDATA to `$6AAD` (`draw_background` selects the standard or upgraded lab
  block from `level >= 20`, copying 4×72-byte bitmap rows and, when upgraded,
  4×9-byte attribute rows; both variants are kept so a new game restores the
  standard lab). `update_background` advances the 8-phase loop every 4 frames
  and copies one 320-byte character row per frame over three frames (~10.5k
  cycles worst phase-tick frame, leaving ~9.1k cycles of the 19,656-cycle PAL
  frame). On the phase tick it copies the ocean screen/colour attributes for
  rows 22–24 (row-4 coast/shore cells use blue land, a dark-grey wet shore
  band and an accent colour swapped between white foam during active swash
  and light blue in calm/receded phases) and rewrites the lab light colour
  RAM nibbles from the 8-phase table (three cells standard, four upgraded).
- **Custom glyphs:** screen codes 0, 27–29 are patched after copying the
  ROM charset: ship/life icon, fuel block, pod icon, star. Standard
  letters/digits remain intact for HUD text.
- **Boot splash / disk:** `SPLASH` (first directory entry) displays the
  full-screen multicolor bitmap splash, waits 250 frames or Fire/Space,
  then KERNAL-loads `STARSYSTEMRESCUE` and jumps to `$080D` through a
  `$C000` trampoline (`RTS` return address pushed as `$BFFF`). The game
  init clears the screen/colour RAM and sets its own VIC mode, IRQs and
  copy of the charset, so no splash state leaks into play. `c1541` is
  invoked with lowercase names to produce standard uppercase CBM entry
  names.
- **Field reset:** every new level and new game clears all object arrays,
  hides their sprites, redraws the playfield, respawns the player at
  screen centre, and restores spawn timers.

## Chosen Values for Spec Ambiguities

- **Respawn position:** §6 says “X=160, Y=200 (screen centre)”. The
  playable vertical range is Y 18–155 with the Earth line at 176, so
  Y=200 would be off-screen. The implementation uses **X=160, Y=100**
  (screen centre), matching the `X=160` half of the spec and the
  visible 320×200 screen.
- **Pod spawn X range:** §7 gives `$018–$130` (24–304). Because the pod
  is 24 px wide, spawning at 304 would clip it off the right edge; the
  implementation spawns within **24–296** and bounces between 0 and 296.
- **Color RAM range:** the spec lists `$D800–$D8E7`; hardware color RAM
  for a 40×25 screen is **$D800–$DBE7** and the code uses that full range.
- **Fighter speed table vs formula:** §9’s formula
  `min($00C0 + $0020×(level−1), $0300)` matches the table at levels
  1, 2, 3, 4, 5, 15, 19, 20 and 21 and all cap thresholds. Two table
  rows conflict with it: level 8 says 1.750 px/frame (formula: 1.625)
  and level 10 says 2.250 (formula: 1.875). The implementation follows
  the **formula** (the table cannot be reconciled into a monotonic
  progression with the other rows).
- **Enemy aiming:** the patrol ship and level-15+ formations fire only
  when directly above the player: enemy Y strictly above player Y and
  `|enemy shot X − player X| ≤ 10 px` (`ENEMY_AIM_TOL`, the tolerance
  over which the enemy shot box overlaps the player box). A zero
  cooldown is held until alignment, so they fire as soon as they cross
  directly above the player; while not aligned above the player or while
  the enemy-shot slot is occupied, the cooldown stays 0 and retries each
  frame.
- **Fighter art:** the fighter sprite is horizontally symmetric so the
  same 64-byte pattern reads correctly in either travel direction; the
  two fighter slots share the same art. The level-10+ formation uses
  three combined animation blocks (`$88–$8A`) with two staggered 10×10
  mini-fighters at X offsets 0 and 14, Y offsets 8 (left/bottom) and 3
  (right/top), flapping in opposite phase with the same 0/−1/−2/−1 px
  bounce as single fighters; its two 10×10 collision boxes use those same
  offsets and follow the bounced Y. At
  level 15+ formations start ready to fire, fire from their X using the
  existing enemy-shot slot when directly above the player, and reset a
  90-frame cooldown after firing (so a formation crossing the player
  does not miss its only pass to a spawn-time delay). Formation spawn
  chance is 1-in-4 at levels 10–21 and 1-in-2 from level 22 onward.
- **Landing display / internal level cap:** the player-facing `LANDING`
  counter starts at 00 and displays `level − 1`, capped at 99; internal
  level counter is 8-bit and saturates at 255 (patrol rule remains
  enabled for all levels ≥ 21; formation chance stays 1-in-2 from
  level 22 onward). The completion banner shows the landing number just
  completed, using the pre-increment level.
- **Sprite register coordinates:** the spec gives sprite clamps in
  screen pixels (`Y 18–155`, landing line 176). The VIC-II sprite Y/X
  registers have their origin in the border (the visible 320×200 display
  starts at sprite coordinates 24,50), so the code adds `+24` to X and
  `+50` to Y only at the VIC write; all physics, spawns, landing tests
  and collision boxes stay in screen-pixel space.
- **Multicolor bitmap split:** multicolor bitmap mode requires both BMM
  (`$D011` bit 5) and MCM (`$D016` bit 4); the top split is scheduled from
  a raster IRQ at line 194 and timed to land in the horizontal blanking
  before row 18 (line 195), while line 251 restores text mode in the
  bottom border. Bitmap bytes are stored cell-major (each 8×8 cell owns
  eight contiguous bytes), matching VIC-II fetch order.
- **Coast backdrop art:** the band is authored at 160×56 fat pixels from a
  clean palette (Ávila blue/grey, lab blue/cyan/white/yellow, ocean
  blue/cyan/light-blue/white) and quantised to at most three non-black
  colours per cell; the beacon, arch-window and ocean shore cells force
  their accent colour onto the colour-RAM channel so animation is a single
  nibble write per cell. The 8-phase swash cycle moves the waterline and
  lacy foam up/down the coastline (wet shore band grows on recede, foam
  remnants stay on wet land); per-phase ocean screen/colour attribute tables
  swap the shore accent between white foam and light blue. The land margin
  keeps the platform/lab clear of the high-water line.
  The platform deck sits at band line 32 (pixel row 176) and spans the
  right-of-centre cells so the ship's bottom edge rests on it at Y=155.
