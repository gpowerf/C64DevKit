# C64DevKit

Spec-driven development framework for the Commodore 64. Write YAML specs describing your game/program — sprites, screen layout, input, behaviors — and `c64devk` compiles them to 6502 assembly via ACME, producing a ready-to-run `.prg` file for VICE.

```
$ c64devk new mygame
$ cd mygame
$ c64devk build    # validates spec → compiles → produces .prg + .sym + .lbl
$ c64devk run      # launches in VICE
$ c64devk test     # runs static verification
$ c64devk clean    # removes output/
```

## Requirements

| Tool | Status | Install |
|------|--------|---------|
| Python 3.10+ | `python3` | Built-in on most distros |
| ACME 0.96+ | 6502 cross-assembler | `sudo apt install acme` or compile from [GitHub](https://github.com/jan0sch/acme-crossassembler) |
| VICE | C64 emulator | `sudo apt install vice` (provides `x64sc`) |
| PyYAML | YAML parser | `pip install pyyaml` (may already be installed) |
| Pillow + numpy | Image conversion (`c64devk image`, optional) | `pip install pillow numpy` |

Run `c64devk doctor` to check that all dependencies are found.

## Quick start

```bash
# 1. Verify toolchain
bin/c64devk doctor

# 2. Create a project
bin/c64devk new mygame

# 3. Edit the spec (sprites, behaviors, screen config)
# 4. Build and run
bin/c64devk run --project mygame
```

## Spec-driven workflow

The main loop: edit YAML → build → run. No assembly required.

```bash
vim spec/sprites.yaml      # add a sprite, change color or position
vim spec/behaviors.yaml    # add movement, collision, sound
c64devk build              # regenerate + compile → .prg in ~1s
c64devk run                # test in VICE
```

**Example: adding collision detection in 30 seconds**

Edit `spec/behaviors.yaml`:
```yaml
behaviors:
  - name: move_player
    type: on_frame
    actions:
      - update_sprite: player

  - name: on_hit
    type: on_collision
    sprites: [player, enemy]
    actions:
      - inc_score: 10
      - play_sound: {voice: 1, note: "C-4", waveform: triangle, duration: 10}
```

`c64devk build && c64devk run` — now colliding sprites play a sound and add score.

### Change folders

Track a feature across sessions with a lightweight change folder
(`changes/<slug>/proposal.md`, `tasks.md`, optional `delta.yaml`).
Archiving moves it to `changes/archive/<date>-<slug>/`, promotes the
delta into `spec/*.yaml`, and prepends a `CHANGELOG.md` entry.

```bash
c64devk change new add-dark-mode   # scaffold proposal, tasks, delta template
c64devk change list                # show active changes and task progress
c64devk change show add-dark-mode  # print proposal, tasks, delta
c64devk change archive add-dark-mode  # promote delta + update CHANGELOG.md
```

A `delta.yaml` describes spec changes while the feature is in flight:
`added` (full definitions), `modified` (partial field updates keyed by
name; lists/maps replace), and `removed` (names) for `sprites` and
`behaviors`. `build`, `run`, `test` and `check` overlay active deltas
in memory when loading the spec, so you can implement and verify the
feature before archiving without touching canonical `spec/*.yaml`.
`check` validates delta references and fields; `archive` refuses to run
while unchecked tasks or invalid deltas remain (`--force` overrides
tasks only). Promotion edits only the affected items, preserving
comments in the rest of `spec/*.yaml`. Other commands take `-p DIR` to
target a project.

**When you need custom logic**, write assembly in `routines/game_logic.acme`.
This file is called every frame and never overwritten by the build.
See `skills/SKILL.md` for the full spec language reference and 8 C64 code patterns.

## Project structure

```
mygame/
├── c64devk.yaml           # Project config (memory map, screen mode, output)
├── spec/                  # YAML spec files (source of truth)
│   ├── game.yaml          # Screen config: mode, colors, charset
│   ├── sprites.yaml       # Sprite definitions: position, color, data
│   └── behaviors.yaml     # Behaviors and game logic
├── routines/              # Custom 6502 assembly (never overwritten)
│   └── game_logic.acme    # Called every frame, write your code here
├── changes/               # Change folders (proposal.md + tasks.md)
│   └── archive/           # Completed changes (dated)
├── CHANGELOG.md           # History (entries prepended by change archive)
├── assets/                # Binary assets
│   ├── sprites/           # .spr files (raw 64-byte sprite data)
│   └── images/            # Source artwork for `c64devk image`
└── output/                # Generated files (safe to gitignore)
    ├── src/               # Generated .acme assembly
    └── build/             # Compiled .prg file
```

## Image conversion (`c64devk image`)

Convert PNG/JPG artwork into C64 bitmap-mode data tables with optional
ordered dithering and a detail mask (dither is strong in smooth gradients
and attenuated around edges/text):

```bash
c64devk image cover.jpg --out assets/bitmaps --name splash \
    --mode multicolor --crop 72,71,2232,1657 \
    --saturation 1.25 --contrast 1.1 --format both
```

| Option | Description |
|---|---|
| `--mode multicolor\|hires` | Multicolor: 160×200 fat pixels (320×200 physical), black/global background + ≤3 colours per 8×8 cell. Hires: 320×200, 2 colours per cell. |
| `--crop X0,Y0,X1,Y1` | Crop the source image (comma-separated or space-separated ints) before scaling. |
| `--bg N` | Global background colour 0–15 for multicolor (default 0/black). |
| `--dither ordered\|none` | 8×8 Bayer ordered dither or flat nearest-colour (default ordered). |
| `--dither-strength F` | Dither strength (default 70; `0` = no dither). |
| `--no-detail-mask` | Apply dither everywhere, including edges/text. |
| `--saturation F`, `--contrast F` | Colour pre-adjustments (default 1.0). |
| `--format bin\|inc\|both` | Binary tables and/or an ACME include (default `bin`). |
| `--preview-scale N` | Nearest-neighbour preview scale (default 3). |

Outputs use the `--name` basename (default: input filename stem):

- `<name>_bitmap.bin` — 8000 bytes, cell-major bitmap.
- `<name>_screen.bin` — 1000 bytes, screen RAM attributes.
- `<name>_color.bin` — 1000 bytes, colour RAM (multicolor only).
- `<name>.inc` — ACME include with `<name>_bitmap`, `<name>_screen` and
  (multicolor) `<name>_color` labels.
- `<name>_preview.png` — native-resolution preview (scaled).

Multicolor pair mapping: `00` = global background (`$D021`), `01` =
screen RAM high nibble, `10` = screen RAM low nibble, `11` = colour RAM
low nibble. Set both BMM (`$D011` bit 5) and MCM (`$D016` bit 4). Hires
bitmap mapping: bit `1` = screen high nibble (foreground), bit `0` =
screen low nibble (background); set BMM and clear MCM. Placing the tables
in memory and switching VIC modes still happen in routines (automatic
spec/codegen placement is a future phase).

## Spec language overview

### c64devk.yaml — project config

```yaml
project:
  name: "MyGame"
  output: "mygame.prg"

memory:
  code_start: 0x0801       # standard BASIC start
  code_end: 0xCFFF         # keep below $D000 (I/O area)
  sprite_data: 0x2000      # must be 64-byte aligned

screen:
  mode: hires              # hires | multicolor | text
  background_color: 0      # 0-15
  border_color: 0          # 0-15
  coordinate_space: screen # screen (default) | vic

basic: true                # include BASIC SYS header
```

`screen.coordinate_space` controls how sprite X/Y values in specs and test
assertions are interpreted:

- `screen` (default): 320×200 screen pixels — X 0–319, Y 0–199. Codegen
  automatically adds the VIC-II display origin (+24, +50) and maintains the
  9-bit X MSB in `$D010`.
- `vic`: raw VIC-II sprite register coordinates — X 0–511, Y 0–255, with no
  origin offset. Use this for projects whose routines read/write
  `$D000–$D00F` directly (for example, the frozen Dodge release).

### spec/sprites.yaml — sprite definitions

```yaml
sprites:
  - name: player
    index: 0               # 0-7 (VIC-II sprite number)
    x: 160                 # X position (screen space 0-319 by default)
    y: 120                 # Y position (screen space 0-199 by default)
    color: 7               # Color index (0-15)
    multicolor: false
    enabled: true
    data_file: "assets/sprites/player.spr"
```

### Coordinate spaces

The VIC-II sprite coordinate system starts in the border; the visible
320×200 character display occupies sprite coordinates **X 24–343, Y 50–249**.
C64DevKit therefore defaults specs and DSL actions to 320×200 screen pixels:

| Concept | Screen space (default) | Raw VIC space (`coordinate_space: vic`) |
|---|---|---|
| X range | 0–319 | 0–511 |
| Y range | 0–199 | 0–255 |
| Row `r`, column `c` | X = `c*8`, Y = `r*8` | X = `24 + c*8`, Y = `50 + r*8` |
| Register write | `VIC_X = X + 24`, `VIC_Y = Y + 50` | `VIC_X = X`, `VIC_Y = Y` |

The generated `init_sprites`, `set_sprite_pos`, `update_sprite`, fallback
joystick movement and live `sprite_x`/`sprite_y` assertions all use the
configured space. Custom routines can use the constants/macros in
`macros/c64devk.acme` (below).

### spec/behaviors.yaml — game behaviors

```yaml
behaviors:
  - name: move_player
    type: on_frame
    actions:
      - update_sprite: player

  - name: reset_on_hit
    type: on_collision
    sprites: [player, enemy]
    actions:
      - set_sprite_pos:
          sprite: player
          x: 160
          y: 120
      - inc_score: 10
```

**Action types**: `read_joystick`, `update_sprite`, `set_sprite_pos`, `inc_score`, `play_sound`, `check_collision`

**Behavior types**: `on_frame` (runs every frame), `on_collision` (fires when two sprites overlap)

## How it works

```
c64devk.yaml ─┬─┐
sprites.yaml ─┤ │
behaviors.yaml┘ │
                ▼
        ┌──────────────┐
        │  Spec Parser  │  Python: YAML → ProjectSpec dataclass
        └──────┬───────┘
               ▼
        ┌──────────────┐
        │   CodeGen     │  Python: ProjectSpec → ACME assembly string
        └──────┬───────┘
               │
               ▼         macros/c64devk.acme ─> macros/*.acme (copied)
        ┌──────────────┐
        │     ACME      │  6502 assembler: .acme → .prg (CBM format)
        └──────┬───────┘
               ▼
           main.prg  ─────> x64sc (VICE emulator)
```

## Macro library

The framework ships a macro library that abstracts C64 hardware registers:

| Macro | Description |
|-------|-------------|
| `+c64_wait_frame` | Wait for next raster frame IRQ |
| `+c64_set_border N` | Set border color (0-15) |
| `+c64_set_background N` | Set background color (0-15) |
| `+c64_clear_screen $0400, 32` | Clear screen RAM with a fill character |
| `+c64_wait_raster N` | Wait for raster line N |
| `+c64_sprite_enable_all` | Enable all 8 sprites |
| `+c64_sprite_disable_all` | Disable all sprites |
| `+c64_sprite_set I, X, Y` | Set sprite I position in screen pixels (adds origin +24/+50, handles MSB) |
| `+c64_sprite_set_vic I, X, Y` | Set sprite I position in raw VIC coordinates |
| `+c64_sprite_set_color I, C` | Set sprite I color to C |
| `+c64_joy_check JOY_UP, .skip` | Branch to `.skip` if UP not pressed |
| `+c64_sprite_placeholder N` | Emit 64 bytes of placeholder sprite data |

Joystick constants: `JOY_UP`, `JOY_DOWN`, `JOY_LEFT`, `JOY_RIGHT`, `JOY_FIRE`

## C64 colors

| # | Color | # | Color | # | Color | # | Color |
|---|-------|---|-------|---|-------|---|-------|
| 0 | Black | 4 | Purple | 8 | Orange | 12 | Mid Gray |
| 1 | White | 5 | Green | 9 | Brown | 13 | Light Green |
| 2 | Red | 6 | Blue | 10 | Light Red | 14 | Light Blue |
| 3 | Cyan | 7 | Yellow | 11 | Dark Gray | 15 | Light Gray |

## Custom assembly

Write 6502 code in `routines/game_logic.acme`. This is called once per frame (50/60 Hz) after joystick input is read but before sprites are updated. Additional `.acme` files in `routines/` are included at the end of the generated code.

The generated code provides these labels you can use:
- `frame_ready` — byte, set to 1 on each raster IRQ
- `joystick_state` — byte, joystick port 2 state (active high)
- `joystick_prev` — byte, previous frame's joystick state
- `SPRITE_ORIGIN_X` / `SPRITE_ORIGIN_Y` — screen-space → VIC offset constants (24 / 50)
- `SPRITE_Y_HIDDEN` — parking Y value for hidden sprites (255)

## Key constraints

- Sprite data must be at an address divisible by 64
- VIC-II sees memory in 16KB banks; ensure screen RAM and sprite data are in the same bank or adjacent banks
- Keep code below $D000 (the I/O region) unless using bank switching
- The stack is at $01FF growing downward (384 bytes available)
- Generation uses raster IRQ at line 0 for frame timing

## Testing

```bash
c64devk test           # Build + run static verification
```

`c64devk test` runs 6 static verification checks after building:

| Test | Checks |
|------|--------|
| `symbols_present` | All required labels exist in the binary |
| `prg_structure` | Correct CBM load address and file size |
| `sprite_data_at_correct_address` | Sprite data at the configured memory location |
| `sprite_init_present` | `init_sprites` routine exists |
| `behavior_handlers_present` | Collision handlers exist for each `on_collision` behavior |
| `spec_validation` | Sprite indices unique, positions in range, memory aligned |

Additional tests go in `spec/tests.yaml`. Live VICE testing is supported when a display (or xvfb) is available, falling back to static mode automatically.

### Requirements and test traceability

An optional `spec/requirements.yaml` registry documents requirements and their scenarios; tests in `spec/tests.yaml` can link to them with `requirement:`, `scenario:`, or `covers:` (single ID or list). `c64devk check` errors on unknown or orphan IDs and warns about requirements/scenarios with no linked test, and `c64devk test` shows linked IDs beside live test results.

```yaml
# spec/requirements.yaml
requirements:
  - id: R1
    text: Player moves with the joystick.
    scenarios:
      - id: S1
        text: Holding left decreases the player's X position.
```

```yaml
# spec/tests.yaml
tests:
  - name: moves_left
    requirement: R1
    scenario: S1
    steps:
      - poke: {addr: 0xDC00, value: 0xFB}
      - advance: 2
      - check: {what: sprite_x, index: 0, lt: 160}
```

### Agent verification (eyes and ears)

The framework ships two tools for agent-driven verification of running
code.  **Use a vision-capable model** so `shot` output can actually be
seen (screenshots are useless to a text-only model), and use `audio`
for anything you cannot see:

```bash
c64devk shot            # eyes: PNG of the game window (vision model required)
c64devk audio --scene still   # ears: record + fingerprint the game's audio
c64devk audio --scene moving  # compare a second scenario
```

`c64devk audio` drives a scripted scenario via the VICE monitor (a
monitor-driven kill, still vs moving), records the real PCM output
through ALSA, and prints a per-window spectrogram fingerprint
(RMS / peak / centroid / tonality) so two sound states can be compared
objectively — distinguishing, say, a rising alarm sweep from an
explosion thud.  Requires `x64sc` with a working ALSA output, `arecord`,
and (for analysis) numpy.  Without a vision model, pair with a human
or use the numeric fingerprints alone.

### Playtest & QA automation

The framework ships deterministic, isolated-VICE QA commands. They use
the existing PRG (never rebuild implicitly — safe for frozen binaries)
and inject input only into a private `Xvfb` display, so your desktop
and keyboard are untouched:

```bash
c64devk playtest -p games/mygame qa/smoke.yaml        # scripted playthrough + goldens
c64devk playtest -p games/mygame --update-golden      # refresh golden PNG/mem
c64devk profile -p games/dodge --script qa/dodge.yaml # cycles/frame + headroom
c64devk soak -p games/dodge --seconds 30 --seed 7     # random-input soak/fuzz
```

QA scripts live in `qa/*.yaml` (or `spec/playtest.yaml`) and describe
frame-stepped input (`hold`, `joystick`, `key`), memory `poke`s,
`check` assertions (same assertion fields as `spec/tests.yaml`),
deterministic `screenshot` captures with golden PNG diffing, and
`snapshot` memory dumps compared against golden `.mem` files. Session
config supplies `frame_label`, `splash_label`, `state_label`/
`play_value` and `state_max`; both ACME `.sym` and VICE `.lbl` symbol
files are supported. `--build` is opt-in, and `--prg/--symbols` let you
point at a standalone or blessed build. Golden files live under
`qa/golden/`; diffs/artifacts under `qa/artifacts/` (gitignored).

`skills/qa-playtest/SKILL.md` documents the full workflow, script
reference, profiler/soak usage, deterministic-VICE mechanics and
troubleshooting. Requires `Xvfb`, `xdotool`, `python-xlib`, Pillow and
numpy (`c64devk doctor` checks them).

### Gameplay balance review skill

`skills/game-balance/SKILL.md` packages a fairness/balance audit
workflow for agents: it builds the game model from the spec and
implementation, checks farming/cheese loopholes, impossible or unfair
levels, difficulty curves and resource/score economies, verifies
suspicions in VICE via the monitor, and reports prioritized findings
with `file:line` evidence and concrete fixes. Install it alongside the
other skills with `bin/install-skill`.

## Architecture

See `docs/ARCHITECTURE.md` for design decisions, data flow, and extension points.

## Roadmap

- [x] Project scaffold & toolchain (`doctor`, `new`, `build`, `run`, `clean`, `setup`)
- [x] VIC-II sprite setup and joystick/keyboard input
- [x] ACME macro library (VIC, CIA, SID register constants + utility macros)
- [x] VICE remote monitor bridge (`ViceMonitor` class)
- [x] Test runner — static verification + spec validation (6 checks)
- [ ] Live VICE testing — headless runtime test execution (requires xvfb)
- [x] SID sound — note-to-frequency table, ADSR envelopes, gate, volume, duration tracking
- [x] Behavior DSL compiler — 7 action types (update_sprite, set_sprite_pos, inc_score, play_sound, check_collision, display_text, read_joystick)
- [x] Collision detection (hardware sprite-sprite with cooldown + handler dispatch)
- [x] Multi-sprite support (via behavior DSL, each sprite gets individual pointer)
- [x] Character/text display — `display_text` action writes to screen RAM with color
- [x] Spec validation — memory bounds, sprite indices, position ranges, name references
- [x] VICE label file output + fixed variable addresses
- [x] OpenCode skill packaged (`bin/install-skill`), including `game-balance` and `qa-playtest` workflows
- [x] C64 code pattern recipes in SKILL.md (8 patterns)
- [x] Sprite Dodge example game (760 lines, state machine, zones, scoring)
- [ ] Image-based regression testing (VICE screenshot diffing)

### High-value next improvements

These map the biggest gaps between C64DevKit and other agent-oriented
game-dev toolkits onto the existing spec → build → VICE → balance loop:

- [x] **Playtest/QA automation skill** — scripted input playthroughs,
  golden screenshot/frame regression, save-state comparison,
  soak/fuzz runs, and cycle/frame profiling to back `shot`, `audio`
  and `test`.
- [ ] **Art & animation pipeline skill** — sprite animation frames,
  charset/tileset/UI glyph authoring, multicolor constraint planning,
  palette/dither iteration and readability previews built around
  `c64devk image`.
- [ ] **SID audio/music authoring skill** — music and SFX composition,
  envelope/instrument tables, track packing, playback timing, and
  objective regression checks via `c64devk audio`.
- [ ] **Level & encounter design skill** — tile/screen maps, encounter
  pacing, difficulty tables, content budgets and procedural layout
  generators for spec-driven projects.
- [ ] **Supporting tooling** — screenshot regression diffing, a cycle
  profiler, SID composition/packing helpers, and `.tap`/`.crt` build
  targets.
- [ ] **Secondary skills** — 6502 performance/memory optimisation,
  release/distribution packaging (`.g64`, `.tap`, `.crt`, loaders),
  GDD/spec authoring, reverse-engineering/porting, advanced C64 effects,
  and accessibility/input options.

## License

MIT
