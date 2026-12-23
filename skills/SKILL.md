---
name: c64devk
description: Spec-driven Commodore 64 development framework. Use when the user asks to create a C64 game, C64 program, C64 demo, or any Commodore 64 software. Also use for C64 debugging, 6502 assembly, VIC-II sprites, SID sound, or any task involving the c64devk command (new, build, run, test, clean, doctor). Projects are defined in YAML specs and compiled to 6502 assembly.
---

# C64DevKit Skill

C64DevKit is a spec-driven development framework for the Commodore 64. Users define their program in YAML specs. The framework generates 6502 assembly via ACME and produces a runnable `.prg` file for VICE.

For preparing programs for THEC64/THEVIC20 hardware (filename flags, CJM files, REU, joystick remapping), see the separate **thec64** skill (`skills/thec64/SKILL.md`) and the tools `c64devk flags` / `c64devk cjm`.

For auditing gameplay fairness and balance — farming/point-farming loopholes, impossible or unfair levels, difficulty curves, scoring/lives/fuel economies, softlocks and spec-vs-implementation mismatches — see the separate **game-balance** skill (`skills/game-balance/SKILL.md`).

For automated playtesting and QA — scripted input playthroughs, golden screenshot/frame regression, memory snapshots, soak/fuzz runs and cycle/frame profiling with `c64devk playtest` / `profile` / `soak` — see the separate **qa-playtest** skill (`skills/qa-playtest/SKILL.md`).

## Installation

```bash
# Required tools
sudo apt install vice          # C64 emulator (x64sc)
sudo apt install acme          # 6502 cross-assembler (or compile from source)

# Framework
git clone <repo> C64DevKit
cd C64DevKit
bin/c64devk doctor              # verify toolchain
```

If `acme` is not available via apt, compile from source:
```bash
git clone --depth 1 --branch 0.96.5 https://github.com/jan0sch/acme-crossassembler.git
cd acme-crossassembler/src && make -j$(nproc)
cp acme ~/.local/bin/
```

## Commands

```
c64devk doctor                Check all tool dependencies and report versions
c64devk new <name> [-d DIR]   Scaffold a new project
c64devk build [-p DIR]        Parse specs, generate .asm, assemble, produce .prg
c64devk run [-p DIR] [--headless]  Build then launch in VICE
c64devk test [-p DIR]         Run test assertions (under development)
c64devk image <input> --out DIR --name NAME [--mode multicolor|hires]
                              Convert PNG/JPG artwork to C64 bitmap, screen,
                              and colour tables (+ preview and ACME include)
c64devk change new <slug> [-p DIR]      Scaffold changes/<slug>/ proposal + tasks + delta
c64devk change list [-p DIR]            List active changes and task progress
c64devk change show <slug> [-p DIR]     Print a change's proposal and tasks
c64devk change archive <slug> [-p DIR] [--force]
                              Promote delta.yaml into spec/*.yaml, archive to
                              changes/archive/<date>-<slug>/, and prepend a
                              CHANGELOG.md entry (--force ignores incomplete
                              tasks)
c64devk --version             Print version
```

## Project Structure

```
mygame/
├── c64devk.yaml              Project-level configuration
├── spec/                     YAML spec files (the source of truth)
│   ├── game.yaml             Screen mode, colors, charset
│   ├── sprites.yaml          Sprite definitions (position, color, data)
│   └── behaviors.yaml        High-level behavior definitions
├── routines/                 Custom 6502 assembly (NEVER overwritten by build)
│   └── game_logic.acme       Called once per frame, write game logic here
├── assets/                   Binary assets
│   └── sprites/              .spr files (raw 64-byte sprite data)
├── changes/                  Active change folders (proposal.md + tasks.md)
│   └── archive/              Archived changes (YYYY-MM-DD-<slug>/)
├── CHANGELOG.md              Change history (prepended by change archive)
└── output/                   Generated files (safe to gitignore)
    ├── src/                  Generated .acme assembly files
    │   ├── main.acme         Main generated assembly
    │   ├── macros/           Copied macro library
    │   └── routines/         Copied user routines
    └── build/                Compiled output
        └── <name>.prg        Ready-to-run C64 program
```

---

## Complete Spec Language Reference

### `c64devk.yaml` — Project Configuration

```yaml
project:
  name: "MyGame"             # Required: project identifier
  output: "mygame.prg"       # Output .prg filename

memory:
  code_start: 0x0801         # Where machine code starts ($0801 = BASIC area)
  code_end: 0xCFFF           # End of code area (must be < $D000 for I/O to work)
  sprite_data: 0x2000        # Sprite data address (MUST be 64-byte aligned)
  charset: 0x3800            # Character set data address
  screen_ram: 0x0400         # Screen RAM address

screen:
  mode: hires                # "hires" (320x200) | "multicolor" (160x200) | "text" (40x25)
  charset: 0x3800            # Charset data address (defaults to memory.charset)
  screen_ram: 0x0400         # Screen RAM address (defaults to memory.screen_ram)
  background_color: 0        # Background color index (0-15)
  border_color: 0            # Border color index (0-15)
  coordinate_space: screen   # "screen" (320x200 px, default) | "vic" (raw VIC registers)

basic: true                  # Include BASIC SYS header (set false for cartridge targets)

# Optional: declare named routines for inclusion
routines:
  - enemies
  - collision
```

**Value formats**: All numeric values accept decimal (10), hex (0x10, $10), or binary (%00010000).

**Coordinate space**: `screen.coordinate_space` defaults to `screen`: sprite
`x`/`y` are 320×200 screen pixels (`x` 0–319, `y` 0–199). Codegen converts to
VIC-II registers by adding `+24` to X and `+50` to Y and maintains the 9-bit
X MSB in `$D010`. Set `coordinate_space: vic` to use raw VIC-II sprite
coordinates (`x` 0–511, `y` 0–255) with no offset — required when routines
access `$D000–$D00F` directly.

**Memory alignment rules**:
- `sprite_data` MUST be divisible by 64 (e.g., $2000, $2040, $2080, ...)
- `charset` must be on a 2KB boundary within its VIC bank ($0000, $0800, $1000, $1800, $2000, $2800, $3000, $3800)
- `screen_ram` must be on a 1KB boundary within its VIC bank ($0000, $0400, $0800, $0C00, $1000, ...)

**VIC bank restrictions**: The VIC-II chip sees memory in 16KB banks. Screen RAM and charset must be in the same VIC bank. If using sprites, the sprite pointers are in the last 8 bytes of screen RAM ($03F8-$03FF relative to the VIC bank start). The sprite data itself is pointed to by a byte value (sprite_data_address / 64).

### `spec/game.yaml` — Screen Configuration

```yaml
mode: hires                     # REQUIRED: "hires", "multicolor", or "text"
charset: 0x3800                 # Character set location in memory
screen_ram: 0x0400              # Screen RAM location
background_color: 0             # 0-15 (black to light gray)
border_color: 0                 # 0-15
# coordinate_space is configured in c64devk.yaml under screen:
# screen (default, 320x200 px) | vic (raw VIC-II registers)
```

All values in `game.yaml` are overridden by `c64devk.yaml` if present.

### `spec/sprites.yaml` — Sprite Definitions

```yaml
sprites:
  - name: player                # Human-readable identifier
    index: 0                    # VIC-II sprite number (0-7)
    x: 160                      # Initial X position (screen space 0-319 by default)
    y: 120                      # Initial Y position (screen space 0-199 by default)
    color: 7                    # Sprite color (0-15)
    multicolor: false           # Enable multicolor sprite mode
    multicolor_1: 0             # Shared multicolor 1 (if multicolor: true)
    multicolor_2: 0             # Shared multicolor 2 (if multicolor: true)
    enabled: true               # Sprite visibility (controls $D015 bit)
    priority: false             # Foreground (false) or background (true) priority
    expand_x: false             # Double sprite width
    expand_y: false             # Double sprite height
    data_file: "assets/sprites/player.spr"  # Path to 64-byte sprite data
```

**Sprite data format**: 64 bytes per sprite (63 bytes of pixel data + 1 padding byte). Each bit corresponds to a pixel: 1 = sprite color, 0 = transparent. Bytes are stored top-to-bottom, left-to-right within each byte (MSB = leftmost pixel).

For multicolor sprites, each pixel is 2 bits (pairs of bits), giving effectively 12x21 resolution. Pixel values: 00 = transparent, 01 = multicolor 1, 10 = sprite color, 11 = multicolor 2.

**Coordinate spaces**: In the default `screen` space the visible 320×200
display starts at VIC-II sprite coordinate `(24, 50)` (the hardware origin
is in the border), so X in `0–319` is written as `X+24` and Y in `0–199` as
`Y+50`; the 9-bit X MSB goes to `$D010`. Text row `r`, column `c` starts at
screen pixel `(c*8, r*8)`. In `vic` space values go straight to the VIC-II
registers (`X 0–511`, `Y 0–255`). Live `sprite_x`/`sprite_y` test assertions
report values in the same space as the spec.

### `c64devk image` — Image to Bitmap Conversion

Converts PNG/JPG artwork into VIC-II bitmap-mode data tables. Requires
Pillow and numpy (`pip install pillow numpy`; `c64devk doctor` reports them
as optional dependencies).

```bash
c64devk image cover.jpg --out assets/bitmaps --name splash \
    --mode multicolor --crop 72,71,2232,1657 \
    --saturation 1.25 --contrast 1.1 --format both
```

- `--mode multicolor` (default): 160×200 fat pixels / 320×200 physical,
  fixed global background (`--bg`, default 0) + up to 3 colours per 8×8
  cell. Emits 8000-byte cell-major bitmap, 1000-byte screen RAM, 1000-byte
  colour RAM.
- `--mode hires`: 320×200, 2 colours per 8×8 cell. Emits 8000-byte bitmap
  and 1000-byte screen RAM (no colour RAM table).
- `--crop X0,Y0,X1,Y1` crops the source before scaling; `--saturation` and
  `--contrast` adjust colours first.
- `--dither ordered|none` (default ordered) uses an 8×8 Bayer matrix within
  each cell's chosen palette; `--dither-strength` (default 70) scales it
  and `--no-detail-mask` disables the edge/text attenuation mask.
- `--format bin|inc|both` writes `<name>_bitmap.bin`,
  `<name>_screen.bin`, `<name>_color.bin` (multicolor), and/or
  `<name>.inc` with ACME labels `<name>_bitmap`, `<name>_screen`,
  `<name>_color`. A `<name>_preview.png` is always written
  (`--preview-scale`, default 3).

Multicolor pair mapping: `00` = global background (`$D021`), `01` = screen
high nibble, `10` = screen low nibble, `11` = colour RAM low nibble (set
BMM `$D011` bit 5 and MCM `$D016` bit 4). Hires: bit `1` = screen high
nibble, bit `0` = screen low nibble (set BMM, clear MCM). The tables are
emitted as data only; routines still place them in memory and set the VIC
mode.

### `spec/behaviors.yaml` — Behavior Definitions

Behaviors are compiled directly to 6502 assembly. Define what happens each frame and how to respond to collisions.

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
      - set_sprite_pos: {sprite: player, x: 160, y: 120}
      - inc_score: 10
```

**Behavior types:**
| Type | Trigger | Purpose |
|------|---------|---------|
| `on_frame` | Every frame (50/60Hz) | Movement, input reading, continuous logic |
| `on_collision` | Hardware sprite-sprite collision | Score, lives, reset position, effects |
| `on_timer` | Every N frames (`every: N`) | Periodic actions — spawning, auto-fire, countdowns |
| `on_input` | Joystick/keyboard event | (planned) Menu navigation, discrete actions |

When multiple `on_collision` behaviors reference the same sprite pair, all their actions run together on collision. Collision bits are auto-cleared each frame.

`on_collision` supports `cooldown: <frames>` to suppress re-triggering. After the handler fires, collision is ignored for that many frames.
`on_timer` requires `every: <frames>` — the handler fires every N frames.

#### Supported actions

All actions are compiled to optimized 6502 assembly:

**`read_joystick`** — read joystick state
```yaml
- read_joystick: port2     # "port1" or "port2"
```
Sets `joystick_state` byte. Done automatically before behaviors_update if any behavior needs it.

**`update_sprite`** — map joystick to sprite movement
```yaml
- update_sprite: player    # sprite name (references sprites.yaml)
```
Generates UP/DOWN/LEFT/RIGHT checks, clamps to the configured bounds
(0–319 × 0–199 in screen space), and updates the 9-bit X MSB in `$D010` when
crossing 255/256. Movement operates on the VIC-II position registers using
the configured coordinate space.

**`set_sprite_pos`** — absolute sprite positioning
```yaml
# Literal positions (handles MSB automatically):
- set_sprite_pos:
    sprite: player
    x: 160
    y: 120

# Variable positions (reads from labels — no MSB handling):
- set_sprite_pos:
    sprite: radar
    x: ast_warn_x
    y: ast_warn_y
```
Sets the sprite to an absolute position in the configured coordinate space.
Numeric `x`/`y` are converted at build time (screen offset +24/+50, with
automatic 9-bit MSB handling in `$D010`). Variable references (labels
starting with a letter) are read as 8-bit positions at runtime; in screen
space their values are offset with carry into `$D010` (so X 0–255 works,
but values needing a separate high byte must be handled in routines). In
`vic` space variable references are written raw without MSB handling.

**`inc_score`** — modify 16-bit score
```yaml
- inc_score: 10            # positive or negative
```
Adds to the 16-bit `score` variable (allocated automatically). Negative values subtract. Wraps on overflow.

**`play_sound`** — trigger a SID note
```yaml
- play_sound:
    voice: 1               # 1-3
    frequency: 1000        # SID frequency value (16-bit)
    waveform: triangle     # triangle | saw | pulse | noise
```
Sets frequency, waveform, and gate on the specified SID voice. Volume is set to maximum ($0F). No duration tracking yet — the note stays on until overwritten.

**`check_collision`** — inline collision check
```yaml
- check_collision:
    sprites: [player, enemy]
    handler: player_enemy_hit   # label for handler subroutine
```
Checks for collision between two sprites. If detected, acknowledges the collision and branches to the named handler. (For simple inline dispatch; prefer on_collision behavior type.)

**`display_text`** — write text to screen RAM
```yaml
- display_text:
    text: "score: 0"         # use lowercase — ACME !scr maps a-z to PETSCII
    row: 0                 # 0-24
    col: 0                 # 0-39
    color: 7               # optional, 0-15
```
Writes PETSCII text to the screen at the specified row/column. The ROM charset is automatically copied to RAM during init ($3800). **Use lowercase letters** — ACME's `!scr` directive converts lowercase ASCII to PETSCII screen codes (a→$01, b→$02, ..., z→$1A). Uppercase letters are passed through as-is and display as graphics characters. If `color` is specified, also sets the color RAM at the same position.

**`enable_sprite`** — enable a sprite in $D015
```yaml
- enable_sprite: radar     # sprite name (references sprites.yaml)
```

**`disable_sprite`** — disable a sprite in $D015
```yaml
- disable_sprite: radar
```
Useful for showing/hiding indicators or deactivating sprites when they exit the screen.

**`NEXT_FREE_SPRITE` constant** — available in routines as an ACME constant. The framework computes the first unused sprite index after all DSL-defined sprites. Use it to claim sprite slots from assembly:
```asm
    lda NEXT_FREE_SPRITE  ; 2 if sprites 0,1 are in sprites.yaml
```

### Color Reference

```
0:  COLOR_BLACK      (black)
1:  COLOR_WHITE      (white)
2:  COLOR_RED        (red)
3:  COLOR_CYAN       (cyan)
4:  COLOR_PURPLE     (purple)
5:  COLOR_GREEN      (green)
6:  COLOR_BLUE       (blue)
7:  COLOR_YELLOW     (yellow)
8:  COLOR_ORANGE     (orange)
9:  COLOR_BROWN      (brown)
10: COLOR_LIGHT_RED   (light red)
11: COLOR_DARK_GRAY   (dark gray)
12: COLOR_MID_GRAY    (mid gray)
13: COLOR_LIGHT_GREEN (light green)
14: COLOR_LIGHT_BLUE  (light blue)
15: COLOR_LIGHT_GRAY  (light gray)
```

---

## Macro Library Reference (ACME)

All macros are available when `!source "macros/c64devk.acme"` is included in the generated assembly.

### Frame Synchronization

```
+c64_wait_frame
```
Waits for a raster IRQ. Blocks until `frame_ready` is set to 1, then clears it. Must be called from `main_loop` (the generated code does this automatically).

### Screen

```
+c64_clear_screen $0400, 32
```
Fills 1000 bytes starting at given address with the given value. For use:
- `+c64_clear_screen $0400, 32` — fill screen with space character
- `+c64_clear_screen $d800, 0` — clear color RAM to black

```
+c64_set_border 0
+c64_set_background 0
```
Sets border/background color. Accepts values 0-15.

```
+c64_set_multicolor 1, 2
```
Sets multicolor background colors 1 and 2 (registers $D022, $D023). Only effective when multicolor mode is active.

```
+c64_wait_raster 120
```
Busy-waits until the raster reaches the specified line. Used for raster effects or to avoid tearing.

### Sprites

```
+c64_sprite_enable_all
+c64_sprite_disable_all
```
Enable/disable all 8 sprites by writing to $D015.

```
+c64_sprite_set 0, 160, 120
```
Set sprite position in **screen pixels** (default 320×200 space). Parameters:
sprite index (0–7), X (0–319), Y (0–199). The macro adds the VIC-II display
origin (+24, +50) and updates the X MSB bit in `$D010`. Arguments must be
compile-time constants/expressions.

```
+c64_sprite_set_vic 0, 160, 120
```
Raw VIC-II register variant: no origin offset or MSB handling.

Hardware constants available after including `macros/c64devk.acme`:
```
SPRITE_ORIGIN_X = 24
SPRITE_ORIGIN_Y = 50
SPRITE_Y_HIDDEN = 255
```

```
+c64_sprite_set_color 0, 7
```
Set sprite color. Parameters: sprite index, color (0-15).

```
+c64_sprite_set_pointer 0, $2000
```
Set sprite data pointer in screen RAM. Parameters: sprite index, absolute memory address of sprite data (must be 64-byte aligned). Computes `addr / 64` and stores it at `screen_start + $03F8 + index`.

```
+c64_sprite_placeholder 0
```
Emits 64 bytes of placeholder sprite data: 63 bytes of $FF (filled) + 1 byte of $00 (padding). Creates a solid 24x21 rectangle. Use when no .spr file is provided.

### Joystick (CIA)

Joystick direction constants (available after including c64devk.acme):
```
JOY_UP    = %00000001
JOY_DOWN  = %00000010
JOY_LEFT  = %00000100
JOY_RIGHT = %00001000
JOY_FIRE  = %00010000
```

```
+c64_joy_check JOY_UP, .skip_up
```
Checks if the specified joystick direction is active. If NOT active, branches to the given label. Requires `joystick_state` to be loaded with the current joystick value (active high). Usage pattern:

```asm
    lda $dc00          ; read joystick port 2
    eor #$ff           ; invert (active high)
    sta joystick_state

    +c64_joy_check JOY_FIRE, .no_fire
    ; fire button pressed
    inc score
.no_fire:
```

The generated code provides this pattern in `read_joystick:` and stores the state in `joystick_state`.

### SID (Sound) — Register Constants Only

SID register addresses are defined as constants:
```
SID_BASE = $d400

SID_FREQ_LO_1  = $d400    Voice 1 frequency low byte
SID_FREQ_HI_1  = $d401    Voice 1 frequency high byte
SID_PW_LO_1    = $d402    Voice 1 pulse width low
SID_PW_HI_1    = $d403    Voice 1 pulse width high
SID_CTRL_1     = $d404    Voice 1 control (waveform + gate)
SID_ATK_DEC_1  = $d405    Voice 1 attack/decay
SID_SUST_REL_1 = $d406    Voice 1 sustain/release

SID_FREQ_LO_2  = $d407    Voice 2 (same structure as voice 1)
SID_FREQ_HI_2  = $d408
SID_PW_LO_2    = $d409
SID_PW_HI_2    = $d40a
SID_CTRL_2     = $d40b
SID_ATK_DEC_2  = $d40c
SID_SUST_REL_2 = $d40d

SID_FREQ_LO_3  = $d40e    Voice 3 (same structure)
SID_FREQ_HI_3  = $d40f
SID_PW_LO_3    = $d410
SID_PW_HI_3    = $d411
SID_CTRL_3     = $d412
SID_ATK_DEC_3  = $d413
SID_SUST_REL_3 = $d414

SID_CUTOFF_LO  = $d415    Filter cutoff low byte
SID_CUTOFF_HI  = $d416    Filter cutoff high byte
SID_RES_FILT   = $d417    Resonance and filter control
SID_VOL_MODE   = $d418    Volume and filter mode
```

SID waveform constants:
```
SID_WAVE_TRIANGLE = %00010000
SID_WAVE_SAW      = %00100000
SID_WAVE_PULSE    = %01000000
SID_WAVE_NOISE    = %10000000
SID_GATE_ON       = %00000001
```

### Sound Presets (`macros/sound_presets.acme`)

Ready-to-use sound effect subroutines.  Included automatically in every project.  Requires four variables (auto-generated by `c64devk build`):

```
sfx_dur:   !byte 0    ; frame countdown → gate-off when zero
sfx_step:  !byte 0    ; step counter for multi-frame sounds
sfx_tmp:   !byte 0    ; scratch / sub-timer
sfx_kind:  !byte 0    ; 0=none, 1=coin, 2=alarm, 3=laser, 4=powerup
```

**Single-shot presets** — call JSR, sound plays, gate_off cleans up:

| Subroutine | Voice | Waveform | Duration | Description |
|-----------|-------|----------|----------|-------------|
| `sfx_beep` | 1 | triangle | 6 frames | High-pitched blip (~962 Hz) |
| `sfx_boop` | 1 | triangle | 10 frames | Low-pitched blip (~241 Hz) |
| `sfx_hit` | 3 | noise | 4 frames | Short noise impact |
| `sfx_explosion` | 3 | noise | 25 frames | Noise rumble |

**Multi-frame presets** — JSR to start, then `sfx_tick_all` each frame dispatches to the active one:

| Subroutine | Voice | Waveform | Behaviour |
|-----------|-------|----------|-----------|
| `sfx_coin` | 1 | triangle | Two-note ding: E5 → A5, 6 frames each |
| `sfx_alarm` | 2 | triangle | Alternating hi/lo every 15 frames |
| `sfx_laser` | 2 | saw | Descending frequency sweep, ~30 frames |
| `sfx_powerup` | 1 | triangle | Ascending 4-note arpeggio (~241→1926 Hz) |

**Housekeeping subroutines** — call each frame:

| Subroutine | Purpose |
|-----------|---------|
| `sfx_gate_off` | Decrements `sfx_dur`, gates off voice 1+3 when zero |
| `sfx_tick_all` | Dispatches to active multi-frame tick via `sfx_kind` |
| `sfx_silence` | Gates off all 3 voices immediately |

**Usage pattern in `game_logic.acme`:**
```asm
    ;; Single-shot:
    jsr sfx_beep

    ;; Multi-frame (in your game loop):
    lda frame_ready     ; (or equivalent frame-tick)
    beq .skip
    jsr sfx_gate_off
    jsr sfx_tick_all
```

For raw SID register access, use the `SID_*` constants directly.  For note-name-to-frequency
conversion, use the framework's `play_sound` behavior action.

### Memory (Bank Switching)

```
+c64_bank_rom_enable
```
Enable KERNAL and BASIC ROM, I/O visible. Standard configuration. Writes $37 to $01.

```
+c64_bank_all_ram
```
Disable all ROM, all RAM visible. Writes $35 to $01. Used when you need the memory under BASIC/KERNAL ROM.

```
+c64_bank_io_ram
```
Disable ROM but keep I/O visible, RAM at $A000-$BFFF and $E000-$FFFF. Writes $34 to $01.

Memory constants:
```
C64_RAM         = $0000
C64_ROM_BASIC   = $a000
C64_ROM_KERNAL  = $e000
C64_IO          = $d000
C64_CHARSET_ROM = $d000
```

### VIC-II Register Constants

Available after `!source "macros/vic.acme"`:
```
VIC_BASE = $d000

SPRITE_X_LO       = $d000   (base of sprite X low bytes)
SPRITE_Y          = $d001   (base of sprite Y)
SPRITE_X_HI       = $d010   (MSB of sprite X)
SCREEN_CTRL1      = $d011   (screen control 1: VScroll, 25/24 rows, screen on/off)
RASTER_LINE       = $d012   (current raster line)
LIGHTPEN_X        = $d013   (light pen X)
LIGHTPEN_Y        = $d014   (light pen Y)
SPRITE_ENABLE     = $d015   (sprite enable bits)
SCREEN_CTRL2      = $d016   (screen control 2: HScroll, 40/38 cols, multicolor)
SPRITE_EXPAND_Y   = $d017   (sprite double-height)
MEMORY_PTRS       = $d018   (screen/charset memory pointers within VIC bank)
IRQ_STATUS        = $d019   (interrupt status/acknowledge)
IRQ_ENABLE        = $d01a   (interrupt enable)
SPRITE_PRIORITY   = $d01b   (sprite-to-background priority)
SPRITE_MULTICOLOR = $d01c   (sprite multicolor enable)
SPRITE_EXPAND_X   = $d01d   (sprite double-width)
SPRITE_SPRITE_COLL= $d01e   (sprite-sprite collision)
SPRITE_DATA_COLL  = $d01f   (sprite-data collision)
BORDER_COLOR      = $d020   (border color)
BACKGROUND_COLOR  = $d021   (background color 0)
BACKGROUND_COLOR1 = $d022   (extra background color 1)
BACKGROUND_COLOR2 = $d023   (extra background color 2)
BACKGROUND_COLOR3 = $d024   (extra background color 3)
SPRITE_MULTICOLOR0= $d025   (sprite multicolor 0)
SPRITE_MULTICOLOR1= $d026   (sprite multicolor 1)
SPRITE_COLOR0     = $d027   (sprite 0 color)
...
SPRITE_COLOR7     = $d02e   (sprite 7 color)
```

### CIA Register Constants

```
CIA1_BASE = $dc00

CIA1_PRA     = $dc00   ; Data port A (joystick port 2, Paddle)
CIA1_PRB     = $dc01   ; Data port B (keyboard row, joystick port 1)
CIA1_DDRA    = $dc02   ; Data direction A
CIA1_DDRB    = $dc03   ; Data direction B
CIA1_TIMER_A_LO = $dc04
CIA1_TIMER_A_HI = $dc05
CIA1_TIMER_B_LO = $dc06
CIA1_TIMER_B_HI = $dc07
CIA1_ICR     = $dc0d   ; Interrupt control register
CIA1_CRA     = $dc0e   ; Control register A
CIA1_CRB     = $dc0f   ; Control register B

CIA2_BASE = $dd00

CIA2_PRA     = $dd00   ; Data port A (VIC bank select, RS-232)
CIA2_PRB     = $dd01   ; Data port B (user port)
CIA2_DDRA    = $dd02
CIA2_DDRB    = $dd03
```

---

## Code Generation Details

`c64devk build` runs three phases:

### Phase 1: Spec Loading
1. Reads `c64devk.yaml` → extracts project name, memory layout, screen config
2. Reads `spec/sprites.yaml` → creates `SpriteDef` list
3. Reads `spec/behaviors.yaml` → creates `BehaviorDef` list with typed `Action` objects
4. All parsed into a `ProjectSpec` dataclass

### Phase 2: Assembly Generation

**When behaviors exist** (behavior DSL path — the `behaviors.yaml` `actions` list is non-empty):
| Emitter | Output |
|---------|--------|
| `_emit_header` | ASCII header comment, `!source` macro include |
| `_emit_basic_header` | C64 BASIC `SYS` line at `code_start` |
| `_emit_init` | `sei`, screen/IRQ/sprite setup, `jsr init_sprites` |
| `_emit_irq_handler` | Raster IRQ: ack + inc `frame_ready` + KERNAL jump |
| `_emit_behavior_variables` | `frame_ready`, `joystick_state`, `joystick_prev`, `score` (16-bit if needed) |
| `_emit_behavior_main_loop` | Joystick read + `jsr behaviors_update` + `jsr game_logic` |
| `_emit_sprite_init_behavior` | VIC-II sprite register init for all sprites |
| `_emit_behavior_frame` | `behaviors_update:` (on_frame actions + collision checks) |
| `_emit_behavior_update_sprites` | `update_sprites:` stub — behavior handles movement |
| `_emit_collision_handlers` | Per-collision subroutines (set_sprite_pos, inc_score, play_sound) |

**When no behaviors exist** (hardcoded fallback):
| Emitter | Output |
|---------|--------|
| `_emit_variables` | `frame_ready`, `joystick_state`, `joystick_prev` |
| `_emit_main_loop` | Frame sync + `jsr read_joystick` + `jsr game_logic` + `jsr update_sprites` |
| `_emit_sprite_init` | VIC-II sprite register setup |
| `_emit_joystick_read` | CIA1 $DC00 read subroutine |
| `_emit_sprite_update` | Joystick → position for sprite 0 only |

### Phase 3: Assembly
1. Copie `routines/` to `output/src/routines/`
2. Copies `macros/` to `output/src/macros/`
3. Runs: `acme -f cbm -o output/build/<name>.prg output/src/main.acme`

### Generated Memory Layout
```
$0801         BASIC SYS header (12-13 bytes)
$080D         jmp init
$0810         init: (screen config, IRQ setup, VIC bank, sprite pointers)
              irq: (raster IRQ handler)
              Variables ($0C00, 4+ bytes: frame_ready, joystick_state, joystick_prev, random)
              main_loop: (frame sync, input, logic, sprite update)
              init_sprites: (sprite position/color/enable)
              read_joystick: (read $DC00)
              update_sprites: (joystick → position)
              game_logic: (user code from routines/)
...
$2000         Sprite data (64 bytes/sprite, filled or from .spr files)
```

### Zero-page usage

The framework and generated code use these ZP bytes. All others ($02-$8F on a BASIC-free C64) are safe for routines.

| ZP byte | Used by | Purpose |
|---------|---------|---------|
| `$57/$58` | `d_mul40`, `dmz_do`, generated display code | 16-bit work pointer (row×40, screen address math) |
| `$59/$5A` | `radar_do` (user code pattern) | Color RAM pointer indirection |
| `$FB-$FE` | KERNAL | Reserved — do not touch |

The macro library and codegen do not use $02-$56 or $5B-$8F. Use those freely in `routines/`.

### Runtime variables
- `frame_ready` — byte, set to 1 each raster frame by IRQ handler
- `joystick_state` — byte, joystick port 2 state (active high)
- `joystick_prev` — byte, previous frame's joystick state
- `random` — byte, advanced every frame by a Galois LFSR (polynomial $B8). Use `lda random` for a fresh random value each frame. Independent of user code — safe to use from routines without affecting DMZ or other systems.
- `sfx_dur` — byte, frame countdown for single-shot sound presets
- `sfx_step` — byte, step counter for multi-frame sound presets
- `sfx_tmp` — byte, scratch timer for multi-frame sound presets
- `sfx_kind` — byte, active multi-frame preset ID (0=none, 1=coin, 2=alarm, 3=laser, 4=powerup)

These are at labels in the fixed variable block at `$0C00`. Accessible by name in ACME.

---

## C64 Hardware Reference

### Memory Map
```
$0000-$00FF   Zero page (fast addressing, pointer storage)
$0100-$01FF   Stack (grows down from $01FF)
$0200-$03FF   Operating system variables
$0400-$07FF   Screen RAM (default, configurable)
$0800-$9FFF   BASIC RAM (program area, ~38KB available)
$A000-$BFFF   BASIC ROM (or RAM if banked out)
$C000-$CFFF   Upper RAM (free for code/data)
$D000-$DFFF   I/O area (VIC-II, SID, CIA, color RAM)
$E000-$FFFF   KERNAL ROM (or RAM if banked out)
```

### I/O Region ($D000-$DFFF)
```
$D000-$D02E   VIC-II (video controller)
$D400-$D41C   SID (sound chip)
$D800-$DBFF   Color RAM (1K nybbles, only low 4 bits used)
$DC00-$DC0F   CIA #1 (keyboard, joystick)
$DD00-$DD0F   CIA #2 (serial bus, user port, VIC bank)
```

### VIC-II Bank Configuration
The VIC-II sees memory in 16KB banks. The bank is selected by CIA2 bits 0-1 ($DD00):
```
$DD00 bits 0-1: 00 = bank 3 ($C000-$FFFF)
                01 = bank 2 ($8000-$BFFF)
                10 = bank 1 ($4000-$7FFF)
                11 = bank 0 ($0000-$3FFF)

Note: inverted! Writing %11 to bits 0-1 selects bank 0.
```

Within each VIC bank, $D018 selects screen RAM (upper 4 bits) and charset (lower 4 bits):
```
$D018 = (screen_offset << 4) | charset_offset
Where offsets are relative to VIC bank start:
  screen_offset = (screen_addr % 16384) / 1024   (1KB granularity)
  charset_offset = (charset_addr % 16384) / 1024 (2KB granularity for charsets, but some use 1KB)
```

### Sprite Pointers
Sprite data pointers live in the last 8 bytes of screen RAM (relative to VIC bank):
```
Pointer location = screen_start + $03F8 + sprite_index
Pointer value = sprite_data_addr / 64
```

### Joystick Reading
```
Joystick Port 1: CIA1 $DC01 (keyboard matrix column read)
Joystick Port 2: CIA1 $DC00 (data port A)

Reading port 2 (active low):
  bit 0: UP
  bit 1: DOWN
  bit 2: LEFT
  bit 3: RIGHT
  bit 4: FIRE
  
To convert to active high: EOR #$FF
```

### Color RAM
$D800-$DBE8 (1000 bytes at 25 rows x 40 cols). Each byte is a nybble (low 4 bits = color 0-15, high 4 bits are unused/undefined).

---

## 6502 Assembly Quick Reference

### Registers
```
A   Accumulator (8-bit) — primary arithmetic
X   Index register (8-bit) — counting, indexing
Y   Index register (8-bit) — indexing, secondary
PC  Program counter (16-bit)
SP  Stack pointer (8-bit, $01xx)
SR  Status register: NV_BDIZC
    N=Negative, V=oVerflow, _=unused, B=Break, D=Decimal, I=Interrupt, Z=Zero, C=Carry
```

### Essential Instructions

**Load/Store:**
```
LDA #$42      ; Load A immediate
LDA $0400     ; Load A absolute
LDA $0400,X   ; Load A absolute,X
LDA $04,X     ; Load A zero-page,X
LDA ($04),Y   ; Load A indirect,Y
LDX / LDY     ; Same patterns
STA / STX / STY  ; Store
```

**Arithmetic:**
```
ADC #$10      ; Add with carry (A = A + value + C)
SBC #$10      ; Subtract with carry (A = A - value - (1-C))
INC $0400     ; Increment memory
DEC $0400     ; Decrement memory
INX / DEX     ; Increment/decrement X
INY / DEY     ; Increment/decrement Y
```

**Branching (signed 8-bit offset, -128 to +127):**
```
BEQ label     ; Branch if equal (Z=1)
BNE label     ; Branch if not equal (Z=0)
BCS label     ; Branch if carry set (C=1)
BCC label     ; Branch if carry clear (C=0)
BMI label     ; Branch if minus (N=1)
BPL label     ; Branch if plus (N=0)
BVS / BVC     ; Branch if overflow set/clear
```

**Comparison:**
```
CMP #$10      ; Compare A with value (sets N,Z,C)
CPX / CPY     ; Compare X/Y with value
BIT $0400     ; Bit test (sets N=$D7, V=$D6, Z=A&mem)
```

**Jumps:**
```
JMP $1000     ; Absolute jump
JSR $1000     ; Jump to subroutine (pushes return address -1)
RTS           ; Return from subroutine
RTI           ; Return from interrupt
```

**Stack:**
```
PHA / PLA     ; Push/pull A
PHP / PLP     ; Push/pull flags
TXA / TAX     ; Transfer X ↔ A
TYA / TAY     ; Transfer Y ↔ A
```

**Bitwise:**
```
AND #$0F      ; Logical AND
ORA #$F0      ; Logical OR
EOR #$FF      ; Exclusive OR (toggle bits)
ASL           ; Arithmetic shift left (A or memory, C ← bit7, 0 → bit0)
LSR           ; Logical shift right (A or memory, bit0 → C, 0 → bit7)
ROL / ROR     ; Rotate left/right through carry
```

**Flags:**
```
CLC / SEC     ; Clear/set carry
CLI / SEI     ; Clear/set interrupt disable
CLD / SED     ; Clear/set decimal mode
CLV           ; Clear overflow
```

### ACME-Specific Directives
```
!source "file.acme"           ; Include another file
!byte $01, $02, $03           ; Emit bytes
!word $1234                   ; Emit 16-bit word (little-endian)
!fill 100, $00                ; Fill 100 bytes with $00
!bin "data.bin"               ; Include binary file
!macro name .param1, .param2 { ... }  ; Define macro
+name arg1, arg2              ; Call macro
* = $1000                     ; Set origin address
!if / !else / !endif          ; Conditional assembly
.                             ; Current program counter
```

### Common Patterns

**16-bit operations:**
```asm
; 16-bit addition: result += value
    clc
    lda result_lo
    adc value_lo
    sta result_lo
    lda result_hi
    adc value_hi
    sta result_hi
```

**Delay loop:**
```asm
    ldx #$ff
.delay:
    ldy #$ff
.inner:
    dey
    bne .inner
    dex
    bne .delay
```

**Copy memory block:**
```asm
    ldx #0
.copy:
    lda source,x
    sta dest,x
    lda source+$100,x
    sta dest+$100,x
    inx
    bne .copy
```

**Indexed addressing with 16-bit pointer:**
```asm
    ; ptr = $02 (zp)
    lda #<array
    sta $02
    lda #>array
    sta $03
    ldy #0
    lda ($02),y    ; Load byte from array[y]
```

---

## Custom Assembly Patterns

### Writing game_logic.acme

The `game_logic:` subroutine is called every frame, after joystick is read but before sprites are updated. It is a standard 6502 subroutine — use `JSR` to call subroutines, end with `RTS`.

**Accessing joystick:**
```asm
    lda joystick_state
    and #JOY_FIRE
    beq .no_fire
    ; fire button pressed this frame
    ; check joystick_prev for edge detection
.no_fire:
    rts
```

**Edge detection (button just pressed vs held):**
```asm
    lda joystick_prev    ; previous frame state
    and #JOY_FIRE
    bne .was_held        ; already held last frame

    lda joystick_state   ; current frame
    and #JOY_FIRE
    beq .not_pressed     ; not pressed now either

    ; FIRE just pressed (not held last frame, pressed now)
    jsr do_fire_action
    rts

.was_held:
    rts
.not_pressed:
    rts
```

**Adding new sprite variables:**
```asm
    ; Declare new variables after the generated ones
my_counter:  !byte 0
my_score:    !byte 0
```

**Moving a sprite manually (not via joystick):**
```asm
    ; Move sprite 1 (Y at $D003) downward
    inc $d003

    ; Move sprite 1 (X at $D002) right
    inc $d002

    ; X position with MSB handling:
    inc $d002           ; increment low byte
    bne .no_overflow
    lda $d010
    ora #%00000010      ; set bit for sprite 1
    sta $d010
.no_overflow:
```

---

## VICE Remote Monitor (for testing)

VICE supports a TCP remote monitor on port 6510. Launch with `-remotemonitor`:

```bash
x64sc -remotemonitor mygame.prg
```

The `c64devk/vice_bridge.py` module provides a Python client:

```python
from c64devk.vice_bridge import ViceMonitor

mon = ViceMonitor()
mon.connect()
mon.set_breakpoint(0x0810)
screen = mon.read_memory(0x0400, 1000)  # read screen RAM
mon.write_memory(0xd020, 0x01)          # set border to white
mon.continue_execution()
mon.disconnect()
```

Monitor commands (text over TCP):
```
m $0400           ; memory dump at $0400
> $d020 $01       ; write $01 to $d020
r                 ; read CPU registers
break $0810       ; set breakpoint
c                 ; continue
step              ; single step
```

---

## Architecture

### Component Graph
```
User Spec Files (YAML)
    │
    ▼
spec_parser.py  ──→ ProjectSpec dataclass
    │                  (MemoryLayout, ScreenConfig, SpriteDef[], BehaviorDef[])
    ▼
codegen.py  ──→ generate_assembly()  ──→  main.acme string
    │                  writes to output/src/main.acme
    │                  copies macros/ and routines/ to output/src/
    ▼
acme -f cbm  ──→ output/build/<name>.prg
    │                  (2-byte CBM load address header + binary)
    ▼
x64sc -autostart <name>.prg

Testing path:
x64sc -remotemonitor <name>.prg
    │                  (headless, TCP :6510)
    ▼
vice_bridge.ViceMonitor
    │                  (connect, read_memory, write_memory, breakpoints)
    ▼
test_runner.py (planned)
    │                  (assertion engine, frame counting, screen diffing)
    ▼
test report
```

### Extension Points

**Adding a new emitter to codegen:**
1. Write `_emit_foo(spec, lines)` in `codegen.py`
2. Call it from `generate_assembly()`
3. If it needs new spec data, add a `_load_foo()` method to `ProjectSpec` in `spec_parser.py`

**Adding a new macro:**
1. Add `!macro c64_foo .p1, .p2 { ... }` to the appropriate `macros/*.acme` file
2. Document in this skill file and `README.md`

**Adding a new command:**
1. Add subparser in `cli.py main()`
2. Add handler `cmd_foo()` in `cli.py`
3. Add match arm in `main()` dispatch

---

## Current Limitations

1. **No multi-sprite joystick control in fallback path**: When behaviors DON'T exist, the hardcoded `update_sprites:` only handles `spec.sprites[0]`. Use the behavior DSL (`update_sprite:` action per sprite) for multi-sprite joystick control.

2. **No SID macros**: The SID macro file provides register constants only. The `play_sound` action sets frequency and gate but has no duration tracking, ADSR envelopes, or note-name-to-frequency conversion.

3. **No keyboard input**: Only joystick port 2 is read. Keyboard scanning must be implemented manually in routines.

4. **No multicolor bitmap mode in codegen**: Only hires character mode is generated by codegen (multicolor character mode is partially supported via `screen.mode`/`screen.multicolor`). `c64devk image` converts artwork into multicolor/hires bitmap, screen and colour tables (binary or ACME include), but placing them in memory, VIC mode switching, and raster splits must still be wired via routines.

5. **No disk I/O or multi-load**: Single `.prg` output only. No support for loading additional data from disk.

6. **No raster splits**: The IRQ handler fires at raster line 0 only. Custom raster interrupts must be implemented manually.

7. **Variable placement is fixed**: `frame_ready`, `joystick_state`, `joystick_prev`, and `random` are placed at $0C00 via `* = $0C00`. Additional code in `init:` does not affect their addresses.

8. **Variable `set_sprite_pos` is 8-bit**: Numeric positions handle full screen X (0–319) and MSB correctly, but a variable reference in `set_sprite_pos` reads a single byte; screen X values above 255 need routine-side 16-bit handling. `update_sprite` does handle the full 9-bit X range.

---

## Spec Writing Tutorial

### Quick start: your first spec-driven program

```bash
c64devk new hello
cd hello
c64devk build      # builds with defaults — one yellow sprite at center
c64devk run        # launches in VICE (WASD to move)
```

This produces a working C64 program using the default specs.
Now let's change what it does.

---

### Changing sprites

Edit `spec/sprites.yaml`. Add a second sprite:

```yaml
sprites:
  - name: hero
    index: 0
    x: 100
    y: 100
    color: 7               # yellow

  - name: monster
    index: 1
    x: 200
    y: 150
    color: 2               # red
```

Run `c64devk build && c64devk run`. Now there are two sprites on screen.

**What the framework generates from this:**
```
init_sprites:
    ; Sprite 0: hero (screen 100,100 -> VIC 124,150)
    lda #<124
    sta $D000               ; sprite 0 X low
    lda #<150
    sta $D001               ; sprite 0 Y
    lda #$07
    sta $D027               ; sprite 0 color = yellow
    lda $d010
    and #$FE                ; sprite 0 X MSB clear

    ; Sprite 1: monster (screen 200,150 -> VIC 224,200)
    lda #<224
    sta $D002               ; sprite 1 X low
    lda #<200
    sta $D003               ; sprite 1 Y
    lda #$02
    sta $D028               ; sprite 1 color = red
    lda $d010
    and #$FD                ; sprite 1 X MSB clear

    +c64_sprite_enable_all
    rts
```

You can change any value and rebuild — positions update immediately.

---

### Adding behavior: move a sprite with keyboard

Edit `spec/behaviors.yaml`:

```yaml
behaviors:
  - name: move_hero
    type: on_frame
    actions:
      - update_sprite: hero
```

Rebuild. The hero sprite now responds to WASD (the framework reads the keyboard,
sets `joystick_state`, and the `update_sprite` action maps joystick directions
to VIC-II sprite position changes).

**What the framework generates:**
```
behaviors_update:
    ; Behavior: move_hero (screen-space clamped, MSB-aware)
    +c64_joy_check JOY_UP, .b_s0u_1
    lda $D001
    cmp #$32                ; screen Y = 0 (VIC Y = 50)
    bcc .b_s0u_1
    beq .b_s0u_1
    dec $D001               ; move hero up
.b_s0u_1:
    +c64_joy_check JOY_DOWN, .b_s0d_2
    lda $D001
    cmp #$F9                ; screen Y = 199 (VIC Y = 249)
    bcs .b_s0d_2
    inc $D001               ; move hero down
.b_s0d_2:
    ...
```

---

### Adding collision

```yaml
behaviors:
  - name: move_hero
    type: on_frame
    actions:
      - update_sprite: hero

  - name: hero_hit
    type: on_collision
    sprites: [hero, monster]
    actions:
      - set_sprite_pos:
          sprite: hero
          x: 100
          y: 100            # reset to start
      - inc_score: 10       # +10 points
      - play_sound:
          voice: 1
          note: "C-4"
          waveform: triangle
          duration: 10
          adsr: pluck
          volume: 12
```

When hero and monster VIC-II sprites overlap, the hardware collision register
($D01E) triggers. The framework generates:
```
    ; Collision check: hero (0) vs monster (1)
    lda $d01e
    and #$03               ; bits 0+1
    beq .skip
    jsr beh_handler_hero_hit
.skip:

beh_handler_hero_hit:
    ; set_sprite_pos: hero -> screen (100, 100) = VIC (124, 150)
    lda #<124
    sta $D000
    lda $d010
    and #$FE
    sta $d010
    lda #<150
    sta $D001
    ...

    ; inc_score: +10
    clc
    lda score
    adc #<10
    sta score
    ...

    ; play_sound: C-4 triangle, pluck, 10 frames
    lda #<4455
    sta $D400
    ...

    rts
```

---

### The spec-to-code flow

When you run `c64devk build`, here's exactly what happens:

```
c64devk.yaml      ─┐
sprites.yaml      ─┤   spec_parser.py reads all YAML files
behaviors.yaml    ─┤        │
                        ▼
                 ProjectSpec dataclass
                 (MemoryLayout, ScreenConfig,
                  SpriteDef[], BehaviorDef[])
                        │
                        ▼  codegen.py
                 generate_assembly()
                        │
                  emits each section:
                   _emit_basic_header()
                   _emit_init()
                   _emit_irq_handler()
                   _emit_behavior_main_loop()
                   _emit_behavior_frame()
                   _emit_sprite_init_behavior()
                   _emit_behavior_update_sprites()
                   _emit_collision_checks()
                   _emit_collision_handlers()
                   _emit_sprite_data()
                        │
                        ▼
                 output/src/main.acme
                        │  macros/, routines/, assets/ copied
                        ▼
                 acme -f cbm → output/build/<name>.prg
```

Every YAML key you change maps to a specific line in the generated assembly.
You can read `output/src/main.acme` to see exactly what got generated.

---

### When to use behaviors vs routines

| Use `spec/behaviors.yaml` for... | Use `routines/game_logic.acme` for... |
|----------------------------------|---------------------------------------|
| Sprite movement from joystick | Custom AI (chase, patrol, flee) |
| Collision response (reset, score, sound) | Keyboard input (if WASD not joystick) |
| Simple sprite position changes | Screen text display |
| Sound triggers on events | State machines (menus, game over) |
| Up to ~50 lines of YAML | Anything over 50 lines |
| Behaviors you want to tweak rapidly | Logic the DSL can't express yet |

**You can mix both.** The framework calls `behaviors_update` then `game_logic`
each frame. Behaviors handle the standard stuff; your custom assembly handles
the unique stuff. Both get called every frame in that order.

---

### Iterating: change a spec, see the result

The typical workflow:

```bash
vim spec/sprites.yaml      # change color, position, add a sprite
c64devk build              # regenerates assembly + compiles
c64devk run                # launches in VICE to test
```

Total cycle: ~2 seconds. No assembly knowledge needed for spec-only changes.

When you need custom logic, add it to `routines/game_logic.acme`:

```asm
    ;; Called every frame AFTER behaviors_update
    ;; Access joystick_state to see what WASD keys are pressed
    ;; Use +c64_sprite_set for screen-pixel positions, or remember that
    ;; raw VIC-II registers are offset: VIC_X = screen_x + SPRITE_ORIGIN_X,
    ;; VIC_Y = screen_y + SPRITE_ORIGIN_Y (24 / 50)
    ;; Read $d01e for collision status
    rts
```

The framework preserves this file across builds — it's `!source`d into the
generated code but never overwritten.

---

### Spec validation

The framework catches errors before ACME ever sees them:

```
Error: sprites.yaml: 'hero': index 8 must be 0-7
Error: behaviors.yaml: 'move' references sprite 'ghost' which doesn't exist
Error: c64devk.yaml: memory.sprite_data ($2008) must be 64-byte aligned
```

Fix the YAML and rebuild. No cryptic assembler errors.

---

## Tips for OpenCode

### When a user asks to create a C64 game/program

1. First run `c64devk new <name>` to scaffold the project
2. Edit `c64devk.yaml` to set the project name, output filename, and memory layout
3. Define sprites in `spec/sprites.yaml` (name, position, color, data file)
4. Define behaviors in `spec/behaviors.yaml` (on_frame actions for input/movement, on_collision for score/reset)
5. For custom logic beyond what the behavior DSL covers, write code in `routines/game_logic.acme`
6. Run `c64devk build` and fix any errors
7. Run `c64devk run` to launch in VICE
8. Iterate: modify spec or routines, rebuild, rerun

### Verifying a running game (eyes and ears)

An agent cannot see or hear the emulator by default — the framework
provides both senses, and **a vision-capable model is required** for
the visual one:

- `c64devk shot` — saves the game's X11 window as a PNG.  Use it with
  a vision-capable model so the image can actually be read; text-only
  models gain nothing from it.
- `c64devk audio --scene still|moving --out x.wav` — records the real
  PCM output while a monitor-driven scenario plays, then prints a
  spectrogram fingerprint (RMS / peak / centroid / tonality per
  window).  Capturing an audio difference (a siren vs an explosion, a
  note that should not be there) is exactly what "I hear something
  different" means in a headless environment.  Requires ALSA, `arecord`
  and numpy for the analysis step.

Pair both when debugging behaviour: `shot` for the visual side,
`audio` for the audible side.

### When the generated code doesn't do what's needed

The `routines/` directory is the escape hatch. Write any 6502 assembly there. Files in `routines/` are copied but never overwritten by the build process. `game_logic.acme` is special — it's called every frame from the main loop.

### When the spec language is too limited

Modify the framework itself:
- `spec_parser.py`: Add new fields to existing dataclasses, or new dataclasses
- `codegen.py`: Add new `_emit_*()` functions
- `macros/`: Add new ACME macros
- `skills/SKILL.md`: Document the new capability

### Common 6502 assembly gotchas

- **No 16-bit operations**: You must handle 16-bit math with `ADC`/`SBC` chains
- **Branch range limited**: Branches only reach -128 to +127 bytes; use `JMP` for longer jumps.

  When adding code to a routine, existing branches may suddenly be out of range. The fix is a trampoline:
  ```asm
  ; Before (broken):
      bne .far_label

  ; After (fixed):
      beq .skip           ; invert condition, branch to nearby jmp
      jmp .far_label
  .skip:
  ```
  The build output now includes this tip when ACME reports "Target out of range".
- **X vs Y indexing**: `LDA $2000,X` uses X; `LDA ($02),Y` uses Y. They're not interchangeable
- **Stack depth**: Only 256 bytes of stack; recursion is impractical
- **No multiplication/division**: Use lookup tables or shift-add loops
- **NMI vs IRQ**: NMI on RESTORE key cannot be disabled; just `RTI` at the start of your program
- **$D019 write to ack**: Writing any value to $D019 acknowledges the interrupt; reading gives the status

---

## C64 Code Pattern Recipes

These are working, tested 6502 patterns for common C64 tasks. Copy and adapt them.

### Keyboard input (WASD → joystick_state)

Reads the C64 keyboard matrix using CIA1 ($dc00/$dc01). Sets `joystick_state`
to be consumed by the framework's `update_sprites` routine.

```asm
keyboard_read:
    lda #0
    sta joystick_state

    ;; W (up) — column 1 ($fd), row 1 ($02)
    lda #$fd
    sta $dc00
    lda $dc01
    and #$02
    bne k_chk_s
    lda joystick_state
    ora #JOY_UP
    sta joystick_state
k_chk_s:
    ;; S (down) — column 1 ($fd), row 5 ($20)
    lda #$fd
    sta $dc00
    lda $dc01
    and #$20
    bne k_chk_a
    lda joystick_state
    ora #JOY_DOWN
    sta joystick_state
k_chk_a:
    ;; A (left) — column 2 ($fb), row 1 ($02)
    lda #$fb
    sta $dc00
    lda $dc01
    and #$02
    bne k_chk_d
    lda joystick_state
    ora #JOY_LEFT
    sta joystick_state
k_chk_d:
    ;; D (right) — column 2 ($fb), row 3 ($08)
    lda #$fb
    sta $dc00
    lda $dc01
    and #$08
    bne k_done
    lda joystick_state
    ora #JOY_RIGHT
    sta joystick_state
k_done:
    rts
```

**Keyboard matrix reference:**
```
Column ($dc00 write):         Row ($dc01 read):
  $FE (bit 0 clear) = col 0     $01 (bit 0) = row 0  (DEL, RET, cursor keys)
  $FD (bit 1 clear) = col 1     $02 (bit 1) = row 1  (W, 3, A, 4, Z, S, E, shift)
  $FB (bit 2 clear) = col 2     $04 (bit 2) = row 2  (R, D, C, F, T, X)
  $F7 (bit 3 clear) = col 3     $08 (bit 3) = row 3  (5, 6, Y, G, space ...)
  $EF (bit 4 clear) = col 4     $10 (bit 4) = row 4
  $DF (bit 5 clear) = col 5     $20 (bit 5) = row 5  (S, U, H, J ...)
  $BF (bit 6 clear) = col 6     $40 (bit 6) = row 6
  $7F (bit 7 clear) = col 7     $80 (bit 7) = row 7  (1, stop, CTRL ...)
```

### Write text to screen RAM

Screen RAM at $0400-$07E7 (1000 bytes, 40x25). Each byte is a character code
(PETSCII). The charset is defined by the VIC-II memory pointer ($D018).

```asm
; Write "SCORE: 0000" to the top line of the screen
    ldx #0
txt_loop:
    lda score_text, x
    beq txt_done
    sta $0400, x         ; top-left corner of screen
    inx
    bne txt_loop         ; max 255 chars
txt_done:
    rts

score_text: !text "score: 0000", 0
```

**PETSCII quick reference:**
```
$20 = space  $30-$39 = 0-9  $01 = A  $02 = B ... $1A = Z
$00 = @     $1B = [         $1C = £          $1D = ]
$1E = ↑     $1F = ←
$41-$5A = a-z (lowercase in uppercase/graphics mode)
```

**Screen color RAM** at $D800-$DBE7 (1000 bytes, nybbles). Each byte sets
the foreground color (0-15) for the corresponding screen position.

```asm
; Set top line text color to yellow (7)
    ldx #0
    lda #7
col_loop:
    sta $d800, x
    inx
    cpx #40
    bne col_loop
```

### Sprite collision detection with cooldown

Reads $D01E (sprite-sprite collision register). Using a cooldown timer
prevents instant re-triggering.

```asm
hit_timer:  !byte 0       ; cooldown counter

check_collision:
    lda hit_timer
    beq c_check            ; cooldown expired, check
    dec hit_timer
    rts

c_check:
    lda $d01e               ; read collision register
    and #$03                ; sprite 0 + sprite 1 mask
    beq c_no_hit

    sta $d01e               ; acknowledge (write clears register)

    ;; --- collision response ---
    clc
    lda score
    adc #10
    sta score
    lda score+1
    adc #0
    sta score+1

    lda #30
    sta hit_timer           ; 30-frame cooldown

c_no_hit:
    rts
```

**Note**: `$D01E` reads return the collision state, then the register auto-clears
on the next write. Reading `$D01F` (sprite-data collision) works the same way.
Always `STA $D01E` after reading to ensure cleanup.

### SID sound — play a note with duration timer

```asm
snd_timer:  !byte 0

play_sound_c4:
    ;; C-4 frequency = 4455 ($1167)
    lda #<4455
    sta $D400               ; voice 1 freq lo
    lda #>4455
    sta $D401               ; voice 1 freq hi
    ;; ADSR: attack=2, decay=9
    lda #$29
    sta $D405
    ;; Sustain=8, release=0
    lda #$80
    sta $D406
    ;; Triangle wave + gate on
    lda #$11
    sta $D404
    ;; Master volume = 15
    lda #$0F
    sta $D418
    ;; 20 frame duration
    lda #20
    sta snd_timer
    rts

sound_tick:                 ; call once per frame
    lda snd_timer
    beq s_done
    dec snd_timer
    bne s_done
    ;; Gate off voice 1
    lda $D404
    and #$FE
    sta $D404
s_done:
    rts
```

### 16-bit score management

```asm
score:  !byte 0, 0         ; 16-bit little-endian

add_to_score:
    clc
    lda score
    adc #10                 ; low byte
    sta score
    lda score+1
    adc #0                  ; carry into high byte
    sta score+1
    rts

subtract_from_score:
    sec
    lda score
    sbc #10
    sta score
    lda score+1
    sbc #0
    sta score+1
    rts
```

### Pseudo-random number (using framework `random` variable)

The framework provides a `random` byte advanced each frame by an independent Galois LFSR.
Just use `lda random` — no setup, no conflicts with DMZ or other systems.

```asm
; Use the framework random variable directly
    lda random
    and #$0F                ; 0-15
    sta my_value
```

For range-bounded random (e.g. 40-167):
```asm
    lda random
    and #$7F                ; 0-127
    clc
    adc #40                 ; 40-167
    rts
```

### Pseudo-random number (manual, using raster line)

As an alternative to the framework `random` variable, you can roll your own:
```asm
; Returns random-ish byte in A.
get_random:
    lda $d012               ; raster line (changes rapidly)
    eor $dc04               ; CIA1 timer A lo (free-running)
    rts

; Get random position in range 40-167 for X
random_x:
    jsr get_random
    and #$7F                ; 0-127
    clc
    adc #40                 ; 40-167
    rts
```

### Simple state machine (playing → dying → game over)

```asm
GAME_PLAYING = 0
GAME_DYING   = 1
GAME_OVER    = 2

game_state:  !byte GAME_PLAYING
state_timer: !byte 0
lives:       !byte 3

game_logic:
    lda game_state
    cmp #GAME_PLAYING
    beq do_playing
    cmp #GAME_DYING
    beq do_dying
    cmp #GAME_OVER
    beq do_game_over
    rts

do_playing:
    ; ... normal game logic ...
    ; on death:
    dec lives
    lda lives
    beq .go_game_over
    lda #GAME_DYING
    sta game_state
    lda #60
    sta state_timer
    rts
.go_game_over:
    lda #GAME_OVER
    sta game_state
    rts

do_dying:
    ; flash sprites, wait
    dec state_timer
    bne .still_dying
    lda #GAME_PLAYING
    sta game_state
.still_dying:
    rts

do_game_over:
    ; wait for SPACE to restart
    lda #$EF               ; column for space bar
    sta $dc00
    lda $dc01
    and #$10
    bne .waiting
    ; restart
    lda #3
    sta lives
    lda #0
    sta score
    sta score+1
    lda #GAME_PLAYING
    sta game_state
.waiting:
    rts
```

### Inline variable data (avoid executing data as code)

When placing variable data at the top of a routine file included via `!source`,
always jump past it:

```asm
    jmp gcode              ; skip variable data

my_var:   !byte 0
counter:  !byte 0, 0

gcode:                     ; actual code starts here
    inc my_var
    rts
```

**Never do this:**
```asm
my_var:  !byte 100         ; CPU executes 100 ($64) as opcode!
counter: !byte 0
    lda my_var             ; this code is unreachable junk
```

The first byte of data gets executed as an instruction. `$64` on NMOS 6502 is
undefined (may crash/NOP). `$00` is BRK (causes KERNAL interrupt → back to BASIC).

