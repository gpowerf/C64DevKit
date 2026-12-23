# STAR SYSTEM RESCUE — C64 Game Specification

**Version:** 1.0
**Platform:** Commodore 64 (PAL, 50 Hz)
**Toolchain:** cc65 suite (`ca65` / `ld65`)
**Status:** Ready for implementation

---

## 0. Document Control

| Field | Value |
|---|---|
| Target | Commodore 64, PAL, `.d64` (boot splash `SPLASH` + game `STARSYSTEMRESCUE`), plus standalone game `.prg` |
| Language | 6502 assembly (ca65 syntax) |
| Reference title | Atari 2600 *Seaquest* (1983, Activision) — mechanics only, no assets |
| Shared continuity | *LAST STAR SYSTEM* prequel — Guzmán as a rookie pilot |
| Requirement levels | **MUST** = blocking, **SHOULD** = expected, **MAY** = optional |

If any value appears ambiguous, prefer the tables in §9 and §10, and record the chosen value in `README.md`.

---

## 1. Agent Instructions (read first)

1. Implement in **6502 assembly using ca65/ld65**. Do not use BASIC. C is a fallback only if assembly proves impossible; if used, all sprite, raster, and timing code **MUST** still be assembly.
2. **No external runtime assets.** All sprites, charset glyphs, and sound data **MUST** be defined as `.byte` tables in source. The boot splash bitmap is generated from `reference/CoverArt.jpeg` into `src/data/splash.inc` by `tools/generate_splash.py` (using the framework's `c64devk image` converter) and included as `.byte` data; no image file is read at runtime.
3. Build incrementally, verifying in VICE at each step:
   (a) boot + story intro + title → (b) player movement → (c) shooting + enemies → (d) rescue + cargo → (e) fuel + landing → (f) difficulty scaling → (g) sound → (h) polish.
4. Test in **VICE** (`x64sc`, PAL model). Ship a `Makefile` and a `README.md` with build/run instructions.
5. Every acceptance criterion in §14 **MUST** be demonstrably verified; record how in `TESTING.md`.

---

## 2. Game Overview & Design Provenance

A single-screen space rescue shooter. It is a reskin of *Seaquest*'s loop with two deliberate changes: the "surface" becomes **Earth at La Guaira** at the bottom of the screen, and the rescued objects are **life pods** rather than divers.

**Core loop:** fly up into the field → shoot enemies → collect pods → return to La Guaira before fuel runs out → land with a full load to advance.

### Story & Pilot (Prequel)

*Star System Rescue* is a prequel to *LAST STAR SYSTEM*, sharing its protagonist and home port. It is set years before 2126, when José Gregorio Guzmán is a newly qualified junior pilot.

| Field | Value |
|---|---|
| Era | Prequel — years before *LAST STAR SYSTEM* (2126) |
| Pilot | Junior pilot **José Gregorio Guzmán** (rendered `JOSE GREGORIO GUZMAN` on the C64 screen). A rookie — not yet the Aegis of the Sentinel Quantum Wren 144. |
| Vessel | An **Icterus-class rescue ship** — not the Sentinel Quantum Wren 144, which he will fly later in *LAST STAR SYSTEM*. |
| Home base | Earth — the port of **La Guaira**, where Guzmán grew up |
| Mission | Rescue stranded life pods, fend off hostile fighters, and return safely to La Guaira before fuel runs out |

Before he flew the Sentinel Quantum Wren 144, Guzmán was a junior pilot out of La Guaira, flying an Icterus-class rescue ship and learning the watchman's trade on his first rescue sortie. The port is in range, the pods are down, and the watch is his.

### Seaquest → Star System Rescue mapping

| Seaquest | Star System Rescue |
|---|---|
| Submarine | Icterus-class rescue ship |
| Divers (6 max) | Life pods (6 max) |
| Oxygen meter | Fuel / life-support meter |
| Surfacing (top of screen) | Landing on Earth at La Guaira (bottom of screen) |
| Sharks | Alien fighters |
| Enemy submarines | Patrol ship |
| Torpedoes | Forward guns |

---

## 3. Game States & Flow

State machine: `INTRO → TITLE → PLAY → LANDING → LEVEL_COMPLETE → PLAY` (with `DISEMBARK` between `LANDING` and `LEVEL_COMPLETE` on a full-cargo landing), plus `DEATH` and `GAME_OVER`.

| State | Behavior |
|---|---|
| `INTRO` | Boot story caption over the starfield (see below). Waits for fire, then advances to `TITLE`. |
| `TITLE` | Show "STAR SYSTEM RESCUE", "PRESS FIRE", high score. Fire starts game. |
| `PLAY` | Main loop. All gameplay. |
| `LANDING` | 25-frame (~0.5 s) animation: ship flashes, fuel refills. Player control locked. |
| `DISEMBARK` | Full-cargo only: 24-frame (~0.5 s) sequence; six crew leave the cargo HUD one at a time (4 frames each), each awarding `rescue_points` and one ascending chime note. After the sixth, the landing bonus is applied and the completed-landing banner is drawn. Player control locked. |
| `LEVEL_COMPLETE` | 50-frame (~1 s) "LANDING n" flash showing the landing just completed, then reset field and return to `PLAY`. |
| `DEATH` | Explosion, 75-frame (~1.5 s) pause, then respawn or `GAME_OVER`. |
| `GAME_OVER` | Show final score, "PRESS FIRE" to return to `TITLE`. |

**MUST** return to `TITLE` from `GAME_OVER`; high score persists in RAM until reset. The `INTRO` plays once at boot only; returning to `TITLE` from `GAME_OVER` does not replay it.

### Boot splash screen (`.d64`)

The disk image `build/starsystemrescue.d64` contains two PRGs:

| Order | CBM filename | Role |
|---|---|---|
| 1 | `SPLASH` | Boot splash loader (`build/splash.prg`, BASIC `SYS 2061`) |
| 2 | `STARSYSTEMRESCUE` | Unchanged game PRG (`build/starsystemrescue.prg`) |

On boot from the disk (`LOAD"*",8,1` + `RUN`, VICE disk autostart, or TheC64), `SPLASH` displays a full-screen **multicolor bitmap** (160×200 fat / 320×200 physical pixels, black global background, ≤3 extra colours per 8×8 cell) converted from `reference/CoverArt.jpeg`: the stacked `STAR SYSTEM RESCUE` logo, two winged cyber-demons firing beams/fire, the saucer rescue ship, and the La Guaira coastal city/palms/beach/ocean at sunset. The splash is static (no animation or music) and skips after **250 PAL frames (~5 s)** or immediately on the rising edge of **Fire** (joystick port 2) or **Space**; a held fire at boot must be released before it can skip.

On skip/timeout, `SPLASH` calls KERNAL `SETNAM`/`SETLFS`/`LOAD` (`$FFBD`/`$FFBA`/`$FFD5`) for `STARSYSTEMRESCUE` (device 8, secondary address 1, loading to its header address `$0801`). The game load overwrites the splash at `$0801–$6FFF`, so a small trampoline at `$C000` (`BCC` success → `JMP $080D`, else `JMP load_error`) is used as the `LOAD` return address (pushed as `$BFFF`, because `RTS` increments it). On success execution jumps to the game entry `$080D`, which initialises the game normally and enters `STORY INTRO`. On load failure the splash restores a red border and waits for Fire to retry; Fire/Space does not animate the splash. The standalone game `.prg` still boots directly to `STORY INTRO` without the splash.

### Story intro screen (`INTRO`)

On boot, before `TITLE`, show the starfield with no HUD and no sprites, and display the following caption centered horizontally at character rows 4–12 (uppercase, one line per row):

```
BEFORE THE LAST STAR SYSTEM...
ROOKIE PILOT JOSE GREGORIO GUZMAN,
STATIONED ON EARTH AT LA GUAIRA.

HIS FIRST WATCH.
ALIEN FIGHTERS SWEEP THE APPROACH.
LIFE PODS ARE DOWN.
RESCUE SIX PODS AND BRING THEM HOME
TO LA GUAIRA BEFORE YOUR FUEL RUNS OUT.
```

Below the caption at row 17, show `PRESS FIRE` centered in a contrasting colour (yellow). The caption uses white text; `PRESS FIRE` is yellow. The `INTRO` **MUST** wait for fire and then advance immediately to `TITLE`; there is no automatic timeout. The `INTRO` **MUST NOT** start the game directly.

---

## 4. Screen Layout & HUD

Standard 40×25 character screen, 320×200 pixels, VIC bank 0.

| Region | Character rows | Pixel rows | Contents |
|---|---|---|---|
| HUD | 0–1 | 0–15 | Score, landing, lives, fuel bar, cargo bar |
| Playfield | 2–21 | 16–175 | Starfield, all sprites |
| La Guaira coast backdrop | 18–24 | 144–199 | Multicolor bitmap band: Mount Ávila twin peaks, research lab and landing platform; landing line at pixel **176** (top of row 22) |

**HUD contents (MUST):**
- `SCORE 000000` — 6-digit, left-aligned
- `LANDING 00` — landing counter, 2-digit, starts at `00` (display = internal `level` − 1), capped display at 99
- Ship icons for remaining lives, right side (cap display at 5)
- **Fuel bar:** 20 characters, each = 5 fuel units (100 total), in two colour sections: the leftmost **4 cells (0–20 fuel) are red** (low-fuel warning zone) and the remaining **16 cells are green**. Flashes when ≤ 20.
- **Cargo bar:** 6 pod icons, filled as pods are collected. When cargo is full (6 pods), the bar turns **yellow** to make the full state obvious.

**Earth — La Guaira coast backdrop (MUST):** screen rows 18–24 (pixel rows 144–199, 160×56 fat pixels) use VIC-II multicolor bitmap mode to depict the home port of La Guaira from the ocean side. The look is quantised with ordered dithering from the dithered reference mockups `reference/proposed_basic_background.jpeg` (standard base) and `reference/proposed_evolved_background.jpeg` (level-20 base) at 160×56 fat-pixel resolution, respecting the black global background and at most three extra palette colours per 8×8 cell:

- **Mount Ávila:** shallow twin-peak ridge spanning the whole width; left peak carries a small tower/antenna, right peak rises behind the lab.
- **Modernist research lab on the right:** white/light-grey structural frame, dark purple-blue walls, cyan/light-blue glass, a glowing yellow arched window, and a mast with a blinking beacon.
- **Level-20 lab upgrade (base enhancement):** from level 20 onward the static rows 18–21 block (ridge and lab) is replaced by the upgraded dithered base from `proposed_evolved_background.jpeg`: a grander, futuristic white concave A-frame with a slender spire-topped apex flaring outward to a wide base, a swept overhanging roof cap with dark underside, a tall black-outlined arched portal window at the base with a cool light-blue glint (three animated light cells), an upper cyan skylight slit, dark-framed cyan side glass, and a white/dark-grey mast tower with beacon. The ocean and platform rows are unchanged; the standard scene returns on a new game. The upgrade refreshes on the valid landing that advances internal `level` to 20 (HUD `LANDING 19`), including partial and zero-cargo landings, without waiting for a full-cargo field reset.
- **Landing platform:** a wide pier-less platform extending left from the lab at the waterline; its light-grey deck spans pixel columns **144–247**, and its deck top sits at pixel row **176** (top of row 22), where the rescue ship's bottom edge rests at Y=155. The vertical landing line remains pixel row 176, but a landing only succeeds when the ship is horizontally over the platform (see §7).
- **Animated ocean (rows 22–24):** derived from the dithered mockup ocean texture (black/blue/cyan/light-blue deep water, dark-grey/blue/white shore) as an 8-phase animation: deep swells are displaced by a phase-shifted travelling wave and the top ocean row combines the static platform with an animated swash and the 8-phase shoreline palette swap (waves wash in over phases 0–3 and recede over phases 4–7; shore cells swap their accent colour per cell/phase between white foam during active swash and light blue in calm/receded phases; the platform/lab foundation stay clear above the high-water line). The lab beacon blinks and the arch window pulses on the same 4-frame phase tick (8-phase cycle).
- **Sky:** solid black, with the status-quo starfield/moon kept on the text-mode sky in rows 0–17.

Rows 0–17 remain standard text mode with the HUD, title/intro/game-over strings and starfield. A raster split switches both BMM (`$D011` bit 5) and MCM (`$D016` bit 4) on for raster lines 195–250 and restores standard text mode on line 251; the split is driven by a custom raster IRQ so long redraws cannot desync it. The landing line is pixel row 176, i.e. the top edge of character row 22. Landing returns the Icterus-class rescue ship and its rescued pods to La Guaira.

---

## 5. Sprites & Object Budget

The C64 provides **8 hardware sprites total**. All 8 are used, hires mode (no multicolor), 24×21 pixels, one color each.

| Sprite # | Object | Max active | Color | Pointer |
|---|---|---|---|---|
| 0 | Player ship — Icterus-class rescue ship (Guzmán's pre-Wren ship) | 1 | White / cyan | `$80` |
| 1 | Player shot | 1 | Yellow | `$81` |
| 2 | Patrol ship | 1 | Red | `$82` |
| 3 | Fighter A | 1 | Green (`$05`), pink (`$0A`) from level 5; yellow (`$07`) for formations from level 15 | `$83` |
| 4 | Fighter B | 1 | Green (`$05`), pink (`$0A`) from level 5; yellow (`$07`) for formations from level 15 | `$84` |
| 5 | Rescue pod A | 1 | Cyan | `$85` |
| 6 | Rescue pod B | 1 | Cyan | `$86` |
| 7 | Enemy shot | 1 | Red | `$87` |

**Constraints:**
- Sprite data at `$2000–$22FF` (64 bytes each): eight slot blocks `$80–$87`, three double-fighter formation animation blocks `$88–$8A` used by fighter sprites 3–4 from level 10 onward, and block `$8B` holding fighter animation frame 3 (still only 8 hardware sprites). Blocks `$83`, `$84` and `$8B` hold the 16×12 demon-hybrid fighter's three wing-flap keyframes (wings up, mid, down); single fighters ping-pong their slot sprite pointer through `$83 → $84 → $8B → $84` every 4 frames using `frame_ctr` bits 2–3. Formations use the same 4-frame cadence and wing cycle, but the two mini-fighters flap with opposite phase (left phase = `(frame_ctr >> 2) & 3`, right phase = left phase + 2): the combined formation frames are `$88` (left up / right down), `$89` (both mid), `$8A` (left down / right up), `$89` (both mid). On the same 4-frame cadence, both single fighters and formations bounce upward with the downward wing stroke — rendered Y offset `0, −1, −2, −1` px for the base phases up, mid, down, mid — so the wings-down pose visibly pushes the body up; collision boxes follow the bounced Y for singles and formations.
- Slot sprite pointers at `$07F8–$07FF` = `$80–$87`; formation animation pointers `$88`/`$89`/`$8A` are written to a fighter slot's pointer while that slot displays a formation, and single fighter slots cycle through animation pointers `$83`/`$84`/`$8B`.
- Sprite colors via `$D027–$D02E`. Enable all via `$D015 = $FF`.
- **MUST** stay within the 8-sprite budget. Sprite multiplexing is **not** required in v1.

### Collision boxes

Use manual AABB collision with per-object boxes smaller than the 24×21 sprite cell. Offsets are from the sprite's top-left pixel (the sprite X/Y register).

| Object | Box width | Box height | X offset | Y offset |
|---|---|---|---|---|
| Player ship | 16 | 14 | 4 | 4 |
| Player shot | 8 | 6 | 8 | 8 |
| Fighter | 16 | 12 | 4 | 5 |
| Fighter formation (per mini-fighter, two boxes) | 10 | 10 | 0 and 14 | 8 and 3 |
| Patrol ship | 20 | 10 | 2 | 6 |
| Rescue pod | 12 | 12 | 6 | 5 |
| Enemy shot | 6 | 8 | 9 | 7 |

### Sprite sketches (24×21, hires)

```
PLAYER          FIGHTER          PATROL          POD
.....XX.....    XX...........    XXXXXXXXXXXX    ....XXXX....
....XXXX....    XXX..........    X...XXXX...X    ...XXXXXX...
...XXXXXX...    XXXX.........    X..XXXXXX..X    ...XX..XX...
..XX.XX.XX..    XXXXX........    X.XX.XX.XX.X    ...XXXXXX...
.XX..XX..XX.    .XXXX........    X.XXXXXXXX.X    ....XXXX....
XX...XX...XX    ..XXX........    XXXXXXXXXXXX    .....XX.....
```

Art **MUST** be distinguishable at 1× scale on a CRT-style display. Ships face up; fighters face left/right (flip X by using a second frame or by mirroring the byte table).

---

## 6. Player Controls & Physics

- **Joystick port 2**, read from `$DC00` bits 0–4 (active low): 0=up, 1=down, 2=left, 3=right, 4=fire. Set `$DC02 = $FF` at init.
- **Keyboard fallback:** `Space` also fires. **MAY** add cursor-key movement.
- **Movement:** `$0200` (2.0 px/frame) horizontal, `$0180` (1.5 px/frame) vertical, 8.8 fixed point.
- **Horizontal clamp:** the ship is bounded to the playfield like *Seaquest*; it **MUST NOT** wrap. Valid X range `$000–$128` (0–296) so the 24 px sprite stays fully on screen. **MUST** use the 9-bit X register (`$D010` MSB).
- **Vertical clamp:** sprite Y register range `$12–$9B` (18–155). Lower bound keeps the ship below the HUD; upper bound is the landing position (sprite bottom edge at pixel 176).
- **Facing:** remember the last horizontal direction moved; the player shot travels in that direction. Default facing right.
- **Shooting:** one shot at a time. Shot travels at `$0400` (4 px/frame), despawns off-screen or on hit.
- **Respawn:** on death, ship appears at `X=160, Y=200` (screen centre), 100 frames (2 s) of invulnerability with sprite-enable blink every 4 frames. Cargo resets to 0, fuel refills to 100.

---

## 7. Rescue Mechanic, Cargo & Landing

**Pod spawning:**
- Max **2** pods active (sprites 5 and 6).
- Spawn at random X within `$018–$130`, random Y within `$18–$96`.
- Drift horizontally at `$0040` (0.25 px/frame), bouncing at the screen edges.
- On collection, schedule the next spawn after a random 50–150 frames.

**Collection:** AABB overlap of player and pod → pod sprite disabled, `cargo++`, pickup sound. When the collected pod fills the cargo (reaches **6**), the pickup sound is replaced by a distinct **cargo-full cue** so the player knows it is time to land. Cargo max 6; collection is ignored at 6.

**Landing trigger:** player sprite bottom edge reaches the La Guaira landing line, i.e. sprite Y ≥ `$9B` (155) while descending. **MUST** latch so it fires once per descent. The landing counts when all of the ship's landing legs are fully on the platform deck: the legs occupy sprite columns **3–20** (rows 17–20) and the light-grey deck spans pixel columns **144–247**, so the ship's left edge `p_x` **MUST** be within **141–227** inclusive (`p_x` + 3 ≥ 144 and `p_x` + 20 ≤ 247). The rest of the hull may overhang slightly. Landing anywhere else horizontally fails (missed approach) and costs a life.

**Landing outcomes:**

| Condition | Result |
|---|---|
| Outside platform X range (`p_x` < 141 or > 227) | **Missed approach:** lose 1 life (death/respawn). No landing, no fuel refill, no cargo or landing change. |
| On platform, cargo **6** | **Full rescue landing.** Disembark sequence removes the six crew from the cargo HUD one by one; each awards `rescue_points` (at the pre-increment stage) and plays one note of an ascending six-note chime. After the sixth, award `landing_bonus` (`fuel_remaining × 10`). Refill fuel. `level++`. Completion banner shows the landing number just completed. Reset field. |
| On platform, cargo **1–5** | Lose 1 cargo. Refill fuel. **No** score or bonus. `level++` (every valid landing advances difficulty). Return to play. |
| On platform, cargo **0** | Lose 1 life. Refill fuel. `level++` (landing still advances difficulty). Death/respawn. |

**Fuel:**
- 100 units, decrement 1 every **12 frames** (≈ 24 s total at 50 Hz).
- At 0 → ship explodes, lose a life.
- Warning alarm every 50 frames while fuel ≤ 20.
- Fuel refills instantly to 100 on any valid landing.

---

## 8. Enemies & Projectiles

**Fighter (max 2, sprites 3–4):** 16×12 demon-hybrid art, green (`$05`) on levels 1–4 and pink / light red (`$0A`) from level 5 onward, with a three-frame wing-flap animation (wings up `$83`, mid `$84`, down `$8B`, ping-ponged every 4 frames; formations use `$88`/`$89`/`$8A`). Single fighters bounce 1–2 px upward as the wings sweep down (rendered Y offset `0, −1, −2, −1` for wings up, mid, down, mid) to suggest the downstroke pushing the body up; the bounce is tied to the flap phase and the fighter's collision boxes move with it. Formations bounce on the same table.
- Spawns just off-screen at a side edge at random depth (`X = -24` entering from the left, moving right, or `X = 320` entering from the right, moving left), scrolls into the playfield, then moves horizontally at `fighter_speed` (§9), with occasional random vertical drift (±1 px per ~30 frames).
- Despawns after fully exiting the opposite edge (`X <= -24` or `X >= 320`).
- A fighter that is still fully off-screen cannot collide with the player or a shot.
- Colliding with the player kills the player. Destroyed by a player shot.
- **Double-fighter formation (level ≥ 10):** At levels 10–21, each fighter spawn has a 1-in-4 chance (`rand_byte & 3 == 0`) to be a formation; from level 22 onward the chance rises to 1-in-2 (`rand_byte & 1 == 0`). One hardware sprite slot renders two smaller 10×10 fighters side by side within its 24×21 cell at X offsets 0 and 14, vertically staggered by 5 px: the left fighter sits at Y offset 8 (bottom) and the right fighter at Y offset 3 (top), so the pair's visible art spans the same 12-row band as a single fighter (rows 5–16 when placed at Y 0). Each mini-fighter flaps with the three-frame wing cycle, phase-offset by two phases (opposite wing stroke), giving combined art frames `$88` (left up / right down), `$89` (both mid), `$8A` (left down / right up), then `$89` (both mid). The formation bounces with the same `0, −1, −2, −1` Y offset table as single fighters, and its collision boxes track the bounced Y. The formation has two 10×10 collision boxes, one per mini-fighter (X offsets 0 and 14; Y offsets 8 for the left/bottom fighter and 3 for the right/top fighter), used for both player and shot collisions. Touching either half kills the player; a player shot hitting either half destroys the whole formation and awards `2 × fighter_points`. Formations otherwise move, drift and despawn exactly like single fighters. The sprite budget remains 8 hardware sprites.
- **Formation fire (level ≥ 15):** From level 15 onward, formation fighters also turn yellow (`$07`, the same level they start firing), while single fighters stay pink. From level 15 onward, each formation has a 90-frame fire cooldown that starts at 0 on spawn, so the formation is ready to fire as it crosses above the player instead of losing its only firing window to a spawn-time delay. When the cooldown is 0, the formation fires only when it is directly above the player: its Y must be strictly above the player's Y (`fx_y < p_y`) and its shot origin X must be within ±10 px of the player's X (`|fx_x − p_x| ≤ 10`), so the downward shot would hit a stationary player. It fires one downward enemy shot from its X (`fx_x`, `fx_y + 12`) if the single enemy-shot slot is free, then resets the cooldown to 90. While not aligned above the player, or while the enemy-shot slot is occupied, the cooldown stays at 0 and the attempt retries each frame until it can fire.

**Patrol ship (max 1, sprite 2):**
- Spawns **when cargo reaches 6, on even-numbered levels** (2, 4, 6, …). From level 21 onward it appears on **every** level.
- Spawns just off-screen at a side edge at the top of the playfield (`Y = 20`): `X = -24` moving right or `X = 320` moving left, chosen at random, and scrolls into view. While fully off-screen it cannot collide with the player or a shot.
- Moves horizontally at `patrol_speed` (§9), bouncing between the visible left and right edges.
- Fires one downward shot when directly above the player: patrol Y must be strictly above the player's Y (`pt_y < p_y`) and its shot origin X must be within ±10 px of the player's X (`|pt_x − p_x| ≤ 10`). Uses a 90-frame cooldown; when the cooldown reaches 0 it fires as soon as the condition holds and the enemy-shot slot is free, then resets the cooldown to 90. If not aligned above the player or the slot is busy, the cooldown stays at 0 and the ship retries each frame.
- Colliding with the player or an enemy shot kills the player; destroyed by a player shot.

**Enemy shot (max 1, sprite 7):**
- Fired by the patrol ship and (from level 15) by double-fighter formations; the single slot is shared.
- Travels downward at `$0200` (2 px/frame). Despawns at the La Guaira landing line or on hit.

**Collision:** manual AABB using the boxes in §5. Sprite-sprite register `$D01E` **MAY** be used as a broad-phase prefilter but **MUST NOT** be the sole test.

---

## 9. Difficulty Progression

Internal difficulty `level` starts at 1; the player-facing `LANDING` counter starts at `00` and displays `level − 1`. The internal level advances by one on **every valid platform landing** (6, 1–5, or 0 cargo); missed approaches do not advance it. All speeds are 8.8 fixed point.

```
fighter_speed = min($00C0 + $0020 × (level − 1), $0300)
patrol_speed  = min($0100 + $0010 × (level − 1), $0200)
max_fighters  = (level == 1) ? 1 : 2
patrol_active = (level >= 2) && ((level % 2 == 0) || (level >= 21))
fighter_color   = (level >= 5) ? $0A : $05
formation_color = (level >= 15) ? $07 : fighter_color
base_upgraded   = (level >= 20)
formation_spawn = (level >= 10) && ((level >= 22 ? (rand_byte & 1) : (rand_byte & 3)) == 0)
enemy_aim       = (enemy_y < p_y) && (|enemy_x - p_x| <= 10)
formation_fire  = (level >= 15) && formation && (fire_timer == 0) && enemy_aim
patrol_fire     = patrol && (fire_timer == 0) && enemy_aim && !es_active
```

Cap thresholds: fighter speed caps at **level 19**; patrol speed at **level 17**; fighter points at **level 8**; rescue points at **level 20**.

| Level | Fighter speed (px/frame) | Max fighters | Patrol? | Fighter pts | Rescue pts |
|---|---|---|---|---|---|
| 1 | 0.750 | 1 | No | 20 | 50 |
| 2 | 0.875 | 2 | Yes | 30 | 100 |
| 3 | 1.000 | 2 | No | 40 | 150 |
| 4 | 1.125 | 2 | Yes | 50 | 200 |
| 5 | 1.250 | 2 | No | 60 | 250 |
| 8 | 1.750 | 2 | Yes | 90 (cap) | 400 |
| 10 | 2.250 | 2 | Yes | 90 | 500 |
| 15 | 2.500 | 2 | No | 90 | 750 |
| 19 | 3.000 (cap) | 2 | No | 90 | 950 |
| 20 | 3.000 | 2 | Yes | 90 | 1000 (cap) |
| 21+ | 3.000 | 2 | **Every level** | 90 | 1000 |

Landing counter displays capped at 99 (display = internal `level − 1`); internal level continues to increment for the patrol rule and formations. Formation spawn chance is 1-in-4 from level 10 through 21, then 1-in-2 from level 22 onward; formations fire aimed downward shots from level 15 onward and are ready to fire from spawn. Patrol ship and formation fire is aimed: they fire only when directly above the player (`enemy_aim`).

---

## 10. Scoring & Lives

```
fighter_points = min(20 + 10 × (level − 1), 90)
patrol_points  = 200
rescue_points  = min(50 + 50 × (level − 1), 1000)   // per pod, awarded one by one during full-cargo disembark (pre-increment level)
landing_bonus  = fuel_remaining × 10                 // added after all six pods disembark on a full-cargo landing
```

- Start with **3 lives**; display cap 5; hard cap 5.
- Extra life awarded at every **25,000** cumulative points (25,000, 50,000, 75,000, …). Track the next threshold and increment it by 25,000 on award.
- Score is 6 decimal digits, displayed zero-padded. Clamp at **999,999**; no killscreen required.

---

## 11. Sound (SID, `$D400`)

Voice 1 = player shot, pickup, cargo-full cue, disembark chime, UI, landing. Voice 2 = explosions, enemy shot, fuel warning. **MUST** implement all nine effects. Music is **not** required; a short title jingle is **MAY**.

| Event | Effect | Voice |
|---|---|---|
| Player shoot | Short high blip, fast decay (~4 frames) | 1 |
| Fighter / patrol kill | Noise burst, medium decay (~10 frames) | 2 |
| Pod pickup | Rising two-tone blip (~6 frames) | 1 |
| Cargo full (6 pods) | Three-note high rising alert replacing the pickup blip (~18 frames) | 1 |
| Landing | 3-note ascending arpeggio (~25 frames) | 1 |
| Full-cargo disembark | Ascending six-note ring chime, one note per crew removed (C6–E6–G6–C7–E7–G7, 4 frames per note / ~24 frames total) | 1 |
| Fuel warning | Urgent two-tone klaxon alternating 1200/800 Hz (~16 frames) every 50 frames while fuel ≤ 20 | 2 |
| Death | Descending sweep (~30 frames) | 2 |
| Game over | 4-note descending phrase (~60 frames) | 1 |

All sound updates **MUST** be non-blocking and driven from the frame loop.

---

## 12. Memory Map & Technical Constraints

```
$0801–$1FAB   Code (entry at $0801, SYS 2061; extends into $1000–$1FFF)
$2000–$22FF   Sprite data (8 slot × 64 bytes + formation frames $88–$8A + fighter frame 3 $8B)
$2300–$258B   Read-only data tables (strings, starfield, glyph patch, sound)
$2800–$2FFF   Custom charset (2 KB, copied from ROM at init)
$3000–$367F   Free
$3680–$3F3F   Multicolor bitmap band data: static standard rows 18–21 (1280 bytes) + ocean phase 0 rows 22–24 (960 bytes), cell-major (2240 bytes total)
$4000–$6B5D   Background source tables (standard/upgraded full 4-row static bitmap+attribute blocks, shared ocean screen attrs, 8 ocean colour-attribute tables, 7 further ocean phase bitmaps, light tables)
$0400–$07E7   Screen RAM (40×25; rows 18–24 hold multicolor attribute bytes)
$07F8–$07FF   Sprite pointers ($80–$87; fighter slots may hold $88–$8B)
$D800–$DBE7   Color RAM (rows 18–24 hold multicolor colour attributes)
$D018         = $1A   (screen $0400, charset $2800; bitmap base $2000)
$D015         = $FF   (enable all 8 sprites)
$D010         = 9th X bits per sprite
```
In rows 18–24 multicolor bitmap mode, bitmap data is organised cell-major (each 8×8 character cell owns 8 contiguous bytes), and attributes use the standard pair mapping: `00` background/black, `01` screen-RAM high nibble, `10` screen-RAM low nibble, `11` colour-RAM low nibble.

**Boot splash PRG (`build/splash.prg`):** separate memory layout, loaded before the game and overwritten by it — `$0801–$0978` code/data, `$2000–$3F3F` 8000-byte cell-major multicolor bitmap (`splash_bitmap`), `$3F40–$4327` 1000-byte screen attributes (`splash_screen`), `$4328–$470F` 1000-byte colour attributes (`splash_color`); `$0002–$0008` zero-page scratch. Init copies the attribute tables to `$0400`/`$D800`, sets `$D011=$3B` (BMM), `$D016=$D8` (MCM), `$D018=$18` (screen `$0400`, bitmap `$2000`), border/background black and sprites off. The game's own memory map is unchanged.

**Zero page:** reserve `$02–$8F`. Do **not** use `$90–$FF` (KERNAL/BASIC workspace). Suggested allocations: player X/Y (16-bit), shot X/Y/active, per-sprite state arrays, fuel, cargo, level, score (3 bytes BCD or binary), RNG seed, frame counter.

**Frame loop (MUST):**
- Raster-synchronized, exactly one game tick per frame. Wait for raster line 250 (`$D012`) or use a VIC IRQ.
- All per-frame work **MUST** complete within one frame (19,656 cycles at 50 Hz). Never busy-wait on the joystick.
- Joystick read from `$DC00` directly; no KERNAL I/O in the loop.

**Charset (MUST):**
- Copy 2 KB from `$D000` at init: set `$01 = $33` to expose the character ROM, copy `$D000–$D7FF` → `$2800–$2FFF`, restore `$01 = $37` (later the KERNAL ROM is hidden with `$01 = $35` for the direct raster IRQ vector while keeping I/O mapped).
- Overwrite only the glyphs you need (ship/life icon, stars, fuel block, pod icon). Keep the standard ASCII glyphs for HUD text. The coast backdrop uses the bitmap band, not charset tiles.

**RNG (MUST):** implement an 8-bit LFSR seeded from the frame counter at title start. Used for pod position, spawn delay, fighter spawn side/depth, and vertical drift.

**PAL timing:** all frame counts in this spec assume PAL 50 Hz. NTSC support is a **stretch goal** only.

---

## 13. Project Structure & Deliverables

```
starsystemrescue/
├── Makefile              # ca65/ld65 build → game .prg, splash .prg, .d64
├── starsystemrescue.cfg  # game ld65 memory layout
├── splash.cfg            # splash loader ld65 memory layout
├── README.md             # build, run, controls, design notes
├── TESTING.md            # acceptance criterion → verification method
├── reference/
│   ├── CoverArt.jpeg     # splash source illustration
│   ├── CoverArtReduced.jpeg
│   ├── splash_final_preview.png / splash_final_native.png
│   └── avila_lab_*.png   # coast band reference/mockups
├── tools/
│   ├── generate_background.py  # → src/data/background.inc + band preview
│   └── generate_splash.py      # → src/data/splash.inc + splash preview
└── src/
    ├── main.asm          # entry, init, frame loop, state machine
    ├── splash.asm        # boot splash loader PRG
    ├── player.asm        # movement, shooting, collision
    ├── enemies.asm       # fighters, patrol, projectiles
    ├── rescue.asm        # pod spawning, collection, landing
    ├── hud.asm           # score, lives, fuel, cargo rendering
    ├── sound.asm         # SID effects
    ├── background.asm    # multicolor bitmap band, raster split IRQ, animation
    ├── data/
    │   ├── sprites.inc   # 8 sprite definitions (.byte)
    │   ├── charset.inc   # custom glyphs
    │   ├── screens.inc   # story intro / title / game-over text
    │   ├── background.inc # generated bitmap band, attributes, ocean phases
    │   └── splash.inc    # generated multicolor splash bitmap/screen/colour
    └── zeropage.inc      # ZP variable definitions
```
`tools/generate_background.py` quantises `reference/proposed_basic_background.jpeg` and `reference/proposed_evolved_background.jpeg` into `src/data/background.inc` (standard/upgraded static blocks + 8-phase ocean) and the band previews `reference/avila_lab_band_final_preview.png`, `reference/avila_lab_band_level20_prototype.png` and `reference/avila_lab_level20_prototype.png`. `tools/generate_splash.py` generates `src/data/splash.inc` from `reference/CoverArt.jpeg` and the final splash previews.

**Deliverables:** working `.prg`, `build/splash.prg`, `build/starsystemrescue.d64`, `Makefile`, `README.md`, `TESTING.md`.

---

## 14. Acceptance Criteria (Definition of Done)

1. `.prg` boots to the story intro and then the title screen; fire starts the game.
2. Joystick moves the ship in 4 directions; the ship is bounded to the playfield left/right (no wrap), like *Seaquest*.
3. Fire shoots one projectile; it kills a fighter and awards the correct points for the current level.
4. Pods spawn, drift, bounce, are collected, and increment the cargo HUD; the cargo bar turns yellow when full.
5. Fuel depletes visibly on a two-colour bar (left 4 cells red, right 16 cells green); reaching 0 kills the player; the warning alarm fires at ≤ 20.
6. Landing with 6 cargo enters the disembark sequence: six crew leave the cargo HUD one by one, each awarding `rescue_points` and one ascending chime note; then `landing_bonus` is applied, fuel refills, the banner shows the completed landing number, and the landing counter advances.
7. Landing with 1–5 cargo loses 1 cargo, refills fuel, awards no points, and advances the landing counter/difficulty.
8. Landing with 0 cargo costs a life, refills fuel, and advances the landing counter/difficulty.
9. The patrol ship appears only on even levels and only once cargo reaches 6.
10. Fighter speed, max fighters, patrol presence, and point values match the §9 table at levels 1, 2, 4, 8, 19, 20, and 21.
11. An extra life is awarded at 25,000 points, and again at 50,000, 75,000, etc.
12. `GAME_OVER` at 0 lives; fire returns to title; high score persists until reset.
13. Runs at a stable 50 Hz with no visible flicker; all 8 sprites remain within budget on every frame.
14. All nine sound effects fire on their events and are non-blocking, including the cargo-full cue when the sixth pod is collected and the six-note disembark chime during a full-cargo landing.
15. `make` produces `build/starsystemrescue.prg`, `build/splash.prg` and `build/starsystemrescue.d64` cleanly; `README.md` documents controls and build; `TESTING.md` maps each criterion above to its verification method.
16. At boot, the story intro is shown before the title screen with the rookie-pilot Guzmán / La Guaira caption; it waits indefinitely for fire and then advances to `TITLE`.
17. From level 10 through 21, fighter spawns have a 1-in-4 chance to be double-fighter formations with two collision boxes; destroying a formation awards `2 × fighter_points`; from level 15 onward formations fire downward shots using the shared enemy-shot slot, only when directly above the player (X within ±10 px and enemy Y above player Y).
18. Rows 18–24 display the dithered multicolor bitmap La Guaira coast backdrop quantised from `proposed_basic_background.jpeg` (Mount Ávila twin peaks + tower, modernist research lab with animated arch window and blinking mast beacon, pier-less landing platform with deck at pixel 176, dithered shore/ocean), with an 8-phase animated ocean derived from the dithered mockup texture (travelling deep swells, animated shore swash, per-phase shore accent palette swapping) via a glitch-free raster IRQ split; rows 0–17/HUD, landing line, collisions and gameplay remain unchanged.
19. The patrol ship and double-fighter formations aim their downward fire at the player: they fire only when directly above the player (horizontally aligned within ±10 px and above the player's Y), and hold a zero cooldown until they can fire.
20. The ship can only land on the platform deck: landing succeeds when all of the ship's landing legs (sprite columns 3–20) are fully on the platform deck (left edge `p_x` within 141–227); attempting to land at the landing line outside that horizontal range loses a life without refilling fuel or completing a landing.
21. Fighters use the 16×12 green demon-hybrid design and ping-pong three wing-flap frames (`$83` wings up, `$84` wings mid, `$8B` wings down, then back through `$84`) every 4 frames; double-fighter formations render two staggered 10×10 mini-fighters with opposite-phase wing flaps in three combined animation frames (`$88` left up/right down, `$89` both mid, `$8A` left down/right up, then back through `$89`), staggered 5 px vertically (left at Y offset 8, right at Y offset 3), and the 8-hardware-sprite budget is unchanged.
22. Single fighters and double-fighter formations bounce upward on the wing downstroke: rendered Y offset `0, −1, −2, −1` px across the base-phase ping-pong frames, with collision boxes tracking the same Y; formation boxes remain staggered at Y offsets 8 (left) and 3 (right).
23. From level 22 onward, double-fighter formation spawns increase to 1-in-2; formations start with a 0 fire cooldown on spawn so they fire when crossing directly above the player rather than missing their pass due to an elapsed spawn cooldown.
24. Fighter sprites 3–4 are green (`$05`) on levels 1–4 and switch to pink / light red (`$0A`) from level 5 onward, reverting to green on a new game (formations at level 15+ are yellow instead; see criterion 25).
25. From level 15 onward (the level formations begin firing), double-fighter formations are drawn in yellow (`$07`) instead of pink, while single fighters remain pink; formation colour is set per spawned slot.
26. From level 20 onward, the static rows 18–21 scene is replaced by the upgraded dithered base quantised from `proposed_evolved_background.jpeg` (futuristic white concave A-frame base with spire-topped apex, swept roof cap, tall arched portal with light-blue glint, cyan skylight and side glass, white/dark-grey mast tower); the standard scene returns on a new game. The upgrade refreshes immediately on any valid landing that reaches level 20 (HUD `LANDING 19`), including partial and zero-cargo landings. The ocean animation, beacon/window light animation (now including three upgraded window light cells), platform, HUD and gameplay are unchanged.
27. `make` builds a boot splash PRG and a `.d64` containing `SPLASH` first and `STARSYSTEMRESCUE` second. Booting the disk shows the full-screen multicolor bitmap cover-art splash (title, cyber-demons, saucer ship, La Guaira coast) for 250 frames (~5 s) or until Fire/Space, then loads the game and enters the story intro; the standalone game `.prg` still boots directly to the intro.
28. Every valid platform landing (6, 1–5, or 0 cargo) advances the landing/difficulty counter; missed approaches do not. Partial and zero-cargo landings still lose their cargo/life and refill fuel, but award no score.
29. On a full-cargo landing, ship control stays locked through the ~24-frame disembark sequence: the cargo HUD icons disappear one by one, each adds `rescue_points` and plays one note of an ascending six-note chime, and the `fuel × 10` bonus is added only after the sixth crew leaves, before the completion banner and field reset.

---

## 15. Non-Goals & Stretch

**Non-goals (do not implement in v1):**
- Sprite multiplexing
- Vertical scrolling
- Music
- Two-player mode
- High-score disk save
- PAL/NTSC auto-detection

**Stretch (only after all §14 criteria pass):**
- Title-screen jingle
- Pod drift / rotation animation
- Starfield twinkle
- Two-player alternating mode
- NTSC 60 Hz timing support

---

## Appendix A — Constants Quick Reference

| Symbol | Value | Meaning |
|---|---|---|
| `SCREEN` | `$0400` | Screen RAM |
| `CHARSET` | `$2800` | Custom charset |
| `SPRITES` | `$2000` | Sprite data |
| `D018_VAL` | `$1A` | Screen `$0400`, charset `$2800`; bitmap base `$2000` |
| `BAND_BITMAP` | `$3680` | Multicolor bitmap band rows 18–24 (bitmap base + 144×40) |
| `OCEAN_BITMAP` | `$3B80` | Animated ocean rows 22–24 (bitmap base + 176×40) |
| `PF_TOP` | 16 | Playfield top pixel |
| `PF_BOTTOM` | 176 | La Guaira landing line pixel |
| `SHIP_X_MAX` | 296 | Ship X clamp (right, 24 px sprite fully on screen) |
| `ENEMY_AIM_TOL` | 10 | Max enemy-shot X offset from player X (shot hits player) |
| `SHIP_Y_MIN` | 18 | Ship Y clamp (top) |
| `SHIP_Y_LAND` | 155 | Ship Y at landing |
| `LAND_X_MIN` | 141 | Ship left-edge X min for a valid platform landing (legs fully on deck: 144 − leg col 3) |
| `LAND_X_MAX` | 227 | Ship left-edge X max for a valid platform landing (legs fully on deck: 247 − leg col 20) |
| `SHIP_VX` | `$0200` | 2.0 px/frame |
| `SHIP_VY` | `$0180` | 1.5 px/frame |
| `SHOT_V` | `$0400` | 4.0 px/frame |
| `POD_V` | `$0040` | 0.25 px/frame |
| `FUEL_MAX` | 100 | Fuel units |
| `FUEL_TICK` | 12 | Frames per fuel unit |
| `CARGO_MAX` | 6 | Pods per load |
| `START_LIVES` | 3 | Initial lives |
| `EXTRA_LIFE_STEP` | 25000 | Score per extra life |
| `MAX_SCORE` | 999999 | Score clamp |

---

## Appendix B — Seaquest Design Lesson

The single most important structural insight to preserve: **the "level" is defined by the act of returning to base.** That one action should trigger a transparent, multi-variable difficulty increase — enemy speed, enemy count, patrol presence, and point inflation — so tension rises without ever needing new level geometry. Do not add level layouts, boss fights, or scrolling; the escalating numbers are the content.

---

*End of specification.
