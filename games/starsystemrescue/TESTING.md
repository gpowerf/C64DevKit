# TESTING — STAR SYSTEM RESCUE

## Method

- Built with `ca65`/`ld65` from cc65 2.19 (extracted Debian package;
  the development machine did not have cc65 installed system-wide):
  `make clean && make`.
- Ran `build/starsystemrescue.prg` in headless VICE `x64sc` with the remote
  monitor, breaking at the `state_update` label and reading/writing the
  zero-page state, screen RAM, color RAM, VIC-II sprite registers and
  SID registers. The generated `build/starsystemrescue.lbl` symbol file was
  used to locate variables and labels.
- Input-dependent scenarios were driven by writing the active-high
  `input_state` bits at the frame boundary (`$01` up, `$02` down,
  `$04` left, `$08` right, `$10` fire) and edge-triggering `fire_edge`
  for title/game-over; the joystick/CIA and Space matrix scan paths
  were checked by source inspection. Static checks used the linker
  map (`ZEROPAGE` 135 bytes `$0002–$0088`, `SPRITES` 768 bytes at
  `$2000–$22FF`, `DATA` `$2300–$255D`, `BITMAP` 2240 bytes at
  `$3680–$3F3F`, `BGDATA` `$4000–$67FD`; `CODE` ends at `$1E3D`, leaving
  `$1C2` bytes before the sprite area).
- Measured frame rate in VICE: 127 frames over 2.59 real seconds
  (~49.1 fps; PAL target 50 Hz) while the title loop ran.
- Multicolor bitmap backdrop verified in headless VICE with the remote
  monitor and `-VICIIfilter 0` exit screenshots: band rendering in
  intro/title/play/game-over, raster split timing (top IRQ at raster line
  194, bottom at 251), ocean phases copied byte-for-byte to `$3B80`,
  per-phase ocean attributes and shore accent (white/light-blue) colour
  RAM, beacon/window colour-RAM sequences, platform/ship alignment at
  Y=155, and per-frame cycle cost via the monitor stopwatch. Surf update:
  8-phase animation advances every 4 frames; verified phase 7 then phase 0
  (bitmap and attrs matched generator tables), shore row 22 colour RAM
  accent cells follow the swash palette rule (phase 0/7 calm: 0 white / 20
  light blue across the 20 non-platform shore cells; phase 3 peak swash:
  20 white / 0 light blue; platform cells use `$06` blue), phase-7 light
  nibbles were beacon 0 / window 8 / window 8, and the worst phase-tick
  frame measured 10,513 cycles of the 19,656-cycle PAL frame. Swash update:
  `SWASH = [0.05,0.32,0.72,1.0,0.94,0.70,0.40,0.16]` drives the waterline
  up onto the shore over phases 0–3 and back down over 4–7; the top ocean
  row renders blue land, a growing dark-grey wet shore band with white foam
  remnants on recede, a lacy foam edge with holes, trailing foam flecks, and
  deep-water swells with sparse horizontal ripple dashes. Under the
  platform/lab the waterline is clamped to at least rel y 5.0 so the
  platform deck/foundation stay clear above the high-water line. Updated
  quantized phase previews show the foam edge advancing and retreating like
  surf washing in and out.
- Story intro verified with VICE `-warp -exitscreenshot` captures: the
  starfield caption and yellow `PRESS FIRE` remain on screen indefinitely
  with no input (well past the former 500-frame timeout). Fire branches
  directly from `intro_update` to `enter_title` (source inspection).
- Manual check: `make run` launches the bundled PAL `x64sc` with the
  built PRG.
- Cargo-full cue verified in headless VICE with the remote monitor:
  breaking at `play_update`, placing the player over a pod with
  `cargo=5` and running one frame gave `cargo=6`, voice 1 control `$41`,
  first note C6 (`$D400=$9C/$45`), and `snd1_ptr` at
  `sfx_cargofull_tbl+6`; repeating with `cargo=4` gave `cargo=5` and
  the normal pickup sequence (C5, `sfx_pickup_tbl+6`).
- Aimed enemy fire verified in headless VICE with the remote monitor
  (enemy speeds zeroed, player at `x=160, y=130`, invulnerable to avoid
  unrelated collisions): patrol with timer 0 fired at X=160, 170 and
  150 (`es_active=1`, `es_x=pt_x`, `es_y=34` after the same-frame +2
  move from 32, `pt_fire_tmr=90`), did not fire at X=171 or 149 (timer
  stayed 0), did not fire with timer 5 (became 4), did not fire when
  the player was at Y=20 (patrol not above), and did not fire while the
  shot slot was occupied (timer stayed 0); a miss at timer 0 followed
  by an aligned frame fired immediately. Formations (level 15, double,
  `fx_y=40`) with timer 0 fired at `fx_x`=160, 170, 150 and 296/296
  (`es_active=1`, `es_x=fx_x`, `es_y=54`, `fx_fire_tmr=90`), did not
  fire at 171/149 (timer stayed 0), decremented timer 5→4, and did not
  fire when `fx_y`=130 or 131 (not above), at level 14, for a single
  fighter, or while the shot slot was occupied (timer stayed 0).
- Horizontal ship bounds verified in headless VICE with the remote
  monitor at `state_update`: moving left from `p_x=0` stayed at 0
  (`1 → 0`, `2 → 0`); moving right from `p_x=296` stayed at 296
  (`295 → 296`, `294 → 296`); and in-bounds moves still stepped by 2
  (`0 → 2` right, `296 → 294` left). No wrap occurred at either edge.
- Left-edge partial-entry collisions verified in headless VICE with the
  remote monitor after shifting all collision-box X coordinates by
  `COLLISION_X_OFFSET` (`+24`): a single fighter at `x=-10` and a
  formation at `x=-10` killed the player at `x=0`, while fully off-screen
  sprites (`x=-24`, `x=-25`, and a formation at `x=-23`) did not; the
  patrol ship collided at `x=-10` and not at `x=-24`; normal center,
  formation right-half, and right-edge collisions still killed the player.
- Multicolor bitmap background verified in headless VICE: `make clean &&
  make` produced a clean build; earlier `-VICIIfilter 0 -exitscreenshot`
  captures showed the intro/title/play/game-over screens with the band
  rendered (Mount Ávila twin peaks + left tower, lab with pillars, glass
  bays, yellow/orange arch window, mast + red beacon, platform deck and
  ocean rows) and text rows 0–17/HUD unchanged. The top split IRQ was
  observed at raster line 194 and the bottom at 251; no mode glitch was
  visible on band lines. After the surf update, monitor reads confirmed the
  960-byte phase-7 and phase-0 ocean images matched
  `tools/generate_background.py` output at `$3B80`, `bg_phase` advanced on
  4-frame ticks through the 8-phase loop (forced 6→7 then 7→0), phase-7
  and phase-0 ocean screen/colour attributes matched their generated tables
  (colour RAM read with the VICE open-bus high nibble masked), shore row
  accents included both white and light-blue cells, and phase-7 light cells
  held low nibbles 0/8/8 (beacon / window / window). A ship placed at
  X=196, Y=155 sat with its bottom edge on the platform deck line (pixel
  176). Monitor stopwatch over the ocean update measured ~10,513 cycles on
  the worst phase-tick frame (attrs + lights + first 320-byte ocean row),
  leaving ~9,143 cycles of the 19,656-cycle PAL frame; other row-copy frames
  measured ~5.7k cycles.
- Left-edge collision regression re-verified after the background changes:
  a fighter at x=-24 did not collide with the player at x=0 (lives stayed
  3), while a fighter at x=-10 killed the player (lives 3→2, state DEATH).
- Double-fighter formations verified in headless VICE with the remote
  monitor: at level 10 with the LFSR seed chosen so the third
  `rand_byte` masks `& 3 == 0`, a fighter spawned with `fx_double=1` and
  a formation animation pointer (`$88–$8A`); with a non-matching seed
  (`& 3 == 1`) or at level 9 it spawned single with pointer `$83`. A
  shot overlapping the right mini-fighter destroyed the formation and
  added BCD `180` (`$80,$01,$00` = 2 × 90 points), and the player
  overlapping a formation lost a life. Formation firing verified at
  level 14 (no shot), level 15 (timer 0 fired one downward shot at the
  formation centre and reset the timer to 90), and level 15 with
  `es_active=1` (attempt skipped, existing shot untouched, timer still
  reset to 90).
- Staggered formation art, opposite-phase flap, bounce and collision
  boxes verified in headless VICE at `fx_anim_done` and `main_loop`
  (stationary formation `fx_double=1`, `fx_x=160`, `fx_y=100`): over 24
  frames `fx_bounce` followed `0 → 1 → 2 → 1` in lockstep with pointer
  cycle `$88 → $89 → $8A → $89` (4-frame cadence) and rendered sprite Y
  `150 → 149 → 148 → 149`; a stationary single fighter meanwhile cycled
  `$83 → $84 → $8B → $84` with the same `0 → 1 → 2 → 1` bounce. At
  bounce 0, shot box X178–186/Y102–108 overlapped only the right/top
  mini-fighter box (X174–184/Y103–113), and X162–170/Y113–119 overlapped
  only the left/bottom box (X160–170/Y108–118); each hit cleared the
  formation and added BCD 180. A lower shot (X162–170/Y116–122) hit the
  bottom box at bounce 0 but missed at bounce 2, when the boxes shifted
  up 2 px (`fx_bounce=2`, formation remained active).

- Boot splash and disk image verified in headless VICE (`x64sc -pal -warp
  -VICIIfilter 0 -exitscreenshot`): `make clean && make` produces
  `build/starsystemrescue.prg` (26,625 bytes), `build/splash.prg` (16,145
  bytes) and `build/starsystemrescue.d64`; `c1541 -list` shows `SPLASH`
  (64 blocks) first and `STARSYSTEMRESCUE` (105 blocks) second with
  standard uppercase CBM names (c1541 `-write` destinations passed in
  lowercase so directory bytes are standard `$41–$5A` PETSCII). A direct
  splash capture matched `reference/splash_final_preview.png` (40×25
  multicolor cells, max 4 colours/cell). The full loader flow
  (`-autostartprgmode 1 -autostart build/splash.prg -drive8type 1541 -8
  build/starsystemrescue.d64`) and authentic disk autostart
  (`-autostart build/starsystemrescue.d64`) both reached the story intro
  after the 250-frame timeout, confirming KERNAL `LOAD` and the `$C000`
  trampoline return to game entry `$080D` with clean VIC/screen/colour-RAM
  re-initialisation. Fire/Space skip uses a rising-edge gate on the same
  CIA1 joystick/Space matrix scan as the game (source-inspected);
  `load_error` restores the red border and waits for Fire to retry.

## Acceptance Criteria Verification

| # | Criterion | Verification method and observed result |
|---|---|---|
| 1 | `.prg` boots to the story intro and then the title screen; fire starts the game. | Built cleanly; VICE screen RAM at boot showed the intro caption and yellow `PRESS FIRE`, and after pressing fire the title screen showed `STAR SYSTEM RESCUE`, `PRESS FIRE`, `HIGH SCORE 000000` (screen codes at rows 6/12/16, coast band rows 22–24, starfield). With `fire_edge=1` at `state_update`, `game_state` changed `0` (TITLE) → `1` (PLAY), lives=3, level=1, fuel=100, cargo=0, `$D015=$FF`. |
| 2 | Joystick moves the ship in 4 directions; the ship is bounded to the playfield left/right (no wrap), like *Seaquest*. | With `input_state` set at the frame boundary: right moved `p_x` 160→162 (facing 0); left 160→158 (facing 1); up changed `p_y` fixed-point `$6400`→`$6280` (1.5 px/frame); down restored `$6400`. Horizontal clamp: from x=0 moving left stayed at x=0; from x=296 moving right stayed at x=296; x=1 moving left clamped to 0; x=295 moving right clamped to 296. Vertical clamp at 18 (`$1200`) and 155 (`$9B00`) also verified. Sprite writes add the VIC-II display offsets (`$D000 = p_x + 24` low byte, `$D010` bit 0 set when the 9-bit `p_x + 24` overflows 255; `$D001 = p_y + 50`), so at Y=155 the ship sits on the pixel-176 Earth line. Screenshot check: player at logical (160,155) rendered at VIC registers (184,205) with its bottom edge touching row-22 Earth. |
| 3 | Fire shoots one projectile; it kills a fighter and awards the correct points for the current level. | Fire set `s_active=1`, `s_x` spawned ahead, `s_dir` from facing, and `snd1` voice-1 shoot sequence (`ctrl=$41`, 1200 Hz) started. Shot moved +4 px/frame and despawned off-screen. Overlapping a level-1 fighter destroyed both, hid sprite 3 (`$D007=$FF`), started the voice-2 noise burst (`$D40B=$81`), and added BCD score 20 (`score_bcd = $20,$00,$00`; HUD showed `000020`). Level-scaled fighter points verified via `update_difficulty` (levels 1/2/4/8/19/20/21 = 20/30/50/90/90/90/90). |
| 4 | Pods spawn, drift, bounce, are collected, and increment the cargo HUD; the cargo bar turns yellow when full. | With `pod_spawn_tmr=0`, a pod spawned in slot 0 with a random X/Y in range, random direction, and spawn timer in 50–150 frames. Movement at 0.25 px/frame verified via fractional byte (`pod_xf` increments by `$40`). At x=296 with fraction `$C0`, the next step clamped to x=296 and reversed direction; at x=0 moving left clamped to x=0 and reversed. Overlap with player set `cargo=1`, cleared `pod_active`, hid sprite 5 (`$D00B=$FF`), triggered the pickup sound, and rescheduled spawn delay 50–150. HUD cargo row showed one pod glyph; at cargo=6 collection was ignored (pod stayed active, no sound). Max-two-pod spawn limit verified (third timer tick kept `active=(1,1)`). Cargo colour verified in headless VICE: `cargo=6` colour RAM at row 1 cols 32–37 was `07` (yellow) for all six cells, while `cargo=5` and `cargo=0` stayed `01` (white). |
| 5 | Fuel depletes visibly on a two-colour bar (left 4 cells red, right 16 cells green); reaching 0 kills the player; the warning alarm fires at ≤ 20. | Fuel tick verified: `fuel=50, fuel_tick=1` one frame later gave `fuel=49, fuel_tick=12`, and HUD render produced 10 filled fuel blocks (`ceil(49/5)`). Two-colour bar verified in headless VICE: at `fuel=60` the HUD row showed 12 filled blocks with colour RAM `02 02 02 02` then `05` for the rest; at `fuel=20` 4 red blocks; at `fuel=15` 3 red blocks. At `fuel=20, fuel_warn_tmr=1`, voice 2 played the two-tone alarm (`$D407=$D2`, `$D408=$4F` 1200 Hz first, then `$37/$35` 800 Hz, ctrl `$41`, 4 frames per note); blinking toggled `fuel_flash_on` and blanked/re-drew the bar every 6 frames. At `fuel=1, fuel_tick=1` one frame gave `fuel=0`, lives 3→2, state DEATH (4), timer 75, `$D015=0`. |
| 6 | Landing with 6 cargo completes the landing, awards `rescue_points × 6 + landing_bonus`, refills fuel, shows the completed landing number, and advances the landing counter. | Set player at Y=155, cargo=6, fuel=60, down input: one frame entered LANDING, timer=25, `land_fuel=60`, fuel refilled to 100, voice-1 landing arpeggio started (`ctrl=$11`, C5). After 24+1 frames, score was 900 (`300 + 60×10`) with BCD bytes `$00,$09,$00`, internal level=2, cargo=0, state LEVEL_COMPLETE timer=50, completion banner `LANDING 00` (the landing just completed) displayed and sprites disabled. After 49+1 frames, state returned to PLAY with level=2, fuel=100, cargo=0, player re-centred, `$D015=$FF`, HUD showing `LANDING 01` and score `000900`, field reset. |
| 7 | Landing with 1–5 cargo loses 1 cargo and refills fuel but does not advance the landing counter or award points. | Same trigger with cargo=3, fuel=40: after 25 landing frames, state PLAY, cargo=2, lives=3, level=2, score unchanged at 900, fuel=100, no bonus; HUD cargo row updated immediately to 2 pods. Landing latch stayed set at Y=155, so a second down frame did not re-trigger until the ship moved up. |
| 8 | Landing with 0 cargo costs a life and refills fuel. | Trigger with cargo=0, lives=3, fuel=30: after 25 landing frames state DEATH, lives=2, timer=75, fuel=100. After 75 death frames respawn at PLAY, lives=2, cargo=0, fuel=100, invulnerability=100, `p_x=160, p_y=$6400`. |
| 9 | The patrol ship appears only on even levels and only once cargo reaches 6. | Derived `pt_allowed` verified: level 1=0, 2=1, 4=1, 8=1, 19=0, 20=1, 21=1 (every level from 21). With `pt_allowed=0, cargo=6` no spawn; with `pt_allowed=1, cargo=5` no spawn; with `pt_allowed=1, cargo=6` patrol spawned just off-screen at a side at Y=20, timer 90, sprite 2 registers written. Headless VICE monitor with `rng_seed=$80` spawned at X=320 moving left (`pt_dir=1`); with `rng_seed=$01` it spawned at X=-24 moving right (`pt_dir=0`). Patrol bounce tested at x=296→296 with direction reversed. Enemy shot destroyed player on overlap (lives 3→2, shot cleared). Aimed firing condition verified in row 19. |
| 10 | Fighter speed, max fighters, patrol presence, and point values match the §9 table at levels 1, 2, 4, 8, 19, 20, and 21. | Inspected `update_difficulty` outputs after forced level transitions: level 1: speed `$00C0`, max 1, patrol no, fighter pts 20, rescue 50. Level 2: `$00E0`, max 2, patrol yes, pts 30, rescue 100. Level 4: `$0120`, max 2, patrol yes, pts 50, rescue 200. Level 8: `$01A0`, max 2, patrol yes, pts 90, rescue 400. Level 19: `$0300`, max 2, patrol no, pts 90, rescue 950. Level 20: `$0300`, max 2, patrol yes, pts 90, rescue 1000. Level 21: `$0300`, max 2, patrol yes (every level), pts 90, rescue 1000. Speeds are 8.8 fixed point (`$01A0` = 1.625 px/frame at level 8; note §9’s table says 1.750 there, but its formula gives 1.625 — see README “Chosen Values”). Fighter spawn/movement verified: level-1 max 1 blocked a second spawn; `max_fx=2` allowed slot 1; slot 0 moving right 4 frames at `$00C0` advanced x=100→103. Off-screen spawn verified in headless VICE: `rng_seed=$80` gave X=320 moving left (`fx_dir=1`), `rng_seed=$01` gave X=-24 moving right (`fx_dir=0`); a right-moving fighter at X=320 and a left-moving fighter at X=-24 each despawned on the next frame and hid its sprite (`$D007=$FF`). Patrol speed cap verified at `$0200` for levels 19–21. |
| 11 | An extra life is awarded at 25,000 points, and again at 50,000, 75,000, etc. | Headless VICE monitor: starting score 24,990 (`score_bcd=$90,$49,$02`), threshold 25,000 (`extra=$00,$50,$02`), lives=3; a 20-point fighter kill produced 25,010 (`$10,$50,$02`), lives=4, and threshold 50,000 (`$00,$00,$05`). From score 49,990 (`$90,$99,$04`), threshold `$00,$00,$05`: +20 produced 50,010 (`$10,$00,$05`), lives=4, threshold 75,000 (`$00,$50,$07`). Crossing the 100,000 BCD boundary with score 99,990 (`$90,$99,$09`), threshold 100,000 (`$00,$00,$10`) and +20 produced 100,010 (`$10,$00,$10`), lives=4, threshold 125,000 (`$00,$50,$12`). Lives cap verified: at lives=5 the same 25,000-point crossing kept lives=5 while still advancing the threshold to 50,000; at 999,999 score clamps to `$99,$99,$99` and a threshold overflow sets `extra_hi=$FF`, disabling further awards. |
| 12 | `GAME_OVER` at 0 lives; fire returns to title; high score persists until reset. | With lives=1, fuel=0 trigger gave DEATH lives=0; 75 frames later state GAME_OVER (5), screen showed `GAME OVER`, final score `000090`, high score `000090`, voice-1 4-note phrase started (timer 14 after update). `fire_edge=1` returned to TITLE (0) with high score still `000090` on the title screen. Pressing fire again started a new game with score reset to `000000` and high score still `000090`. High score was updated by `add_score_16` whenever score increased. |
| 13 | Runs at a stable 50 Hz with no visible flicker; all 8 sprites remain within budget on every frame. | Frame loop polls raster line 250 once per tick and runs sound/state updates in that same tick; no busy-wait on joystick. VICE measured 127 frames / 2.59 s ≈ 49.1 fps in real time (PAL nominal 50). Linker map shows `SPRITES` occupies `$2000–$22FF` (8 slot blocks `$80–$87`, formation animation blocks `$88–$8A`, fighter frame-3 block `$8B`); still only 8 hardware sprites, no multiplexing; inactive sprites are parked at Y=255; all per-frame work is short relative to 19,656 cycles (loops bounded to 2 objects, 8 sprites; score conversion only on score change; ocean animation copies one 320-byte row on at most three frames per 4-frame phase tick and copies 120 screen + 120 colour ocean attribute bytes on the tick frame, measured worst phase-tick frame 10,513 cycles with ~9.1k cycles headroom). Raster split is IRQ-driven and glitch-free. |
| 14 | All eight sound effects fire on their events and are non-blocking. | Monitor-verified triggers and SID registers: shoot (voice 1 pulse `$41`, 1200 Hz, timer 3 after update → sequence ended and `$D404=0` after 5 frames); pickup (voice 1 C5 `$CE/$22` rising to E5, then silence; cargo collected during the same frame); cargo full (sixth pod collection played `sfx_cargofull_tbl` on voice 1: C6/E6/G6 pulse `$41`, first note `$D400=$9C/$45`, `snd1_ptr` advanced to table+6, while a fifth-pod collection instead played `sfx_pickup_tbl` C5 `$CE/$22`); landing (voice 1 triangle `$11` C5/E5/G5 durations 8/8/9 = 25 frames); game over (voice 1 G4/E4/C4/A3, 4×15 = 60 frames); fighter/patrol kill (voice 2 noise `$81`, timer 9); fuel warning (voice 2 pulse `$41`, alternating `$D2/$4F` 1200 Hz and `$37/$35` 800 Hz, 4×4 = 16 frames); death (voice 2 sawtooth `$21`, descending 8×4 ≈ 32 frames). All triggers only set sequence pointers/registers; `sound_update` advances both voices from the main frame loop and silences the voice at the terminator. |
| 15 | `make` produces `build/starsystemrescue.prg` cleanly; `README.md` documents controls and build; `TESTING.md` maps each criterion above to its verification method. | `make clean && make` with cc65 2.19 completed with no warnings/errors, producing `build/starsystemrescue.prg` (load address `$0801`, BASIC stub `SYS 2061`). `README.md` documents build/run/controls/design and chosen values; this file maps every criterion to its check. |
| 16 | At boot, the story intro is shown before the title screen with the rookie-pilot Guzmán / La Guaira caption; it waits indefinitely for fire and then advances to `TITLE`. | VICE capture showed the starfield with the white caption (`BEFORE THE LAST STAR SYSTEM...` through `TO LA GUAIRA BEFORE YOUR FUEL RUNS OUT.`) at rows 4–12 and yellow `PRESS FIRE` at row 17. It stayed on the intro past the former 500-frame timeout with no input, and `intro_update` transitions to `enter_title` only when `fire_edge` is set. |
| 17 | From level 10 through 21, fighter spawns have a 1-in-4 chance to be double-fighter formations with two collision boxes; destroying a formation awards `2 × fighter_points`; from level 15 onward formations fire downward shots using the shared enemy-shot slot, only when directly above the player (X within ±10 px and enemy Y above player Y). | Headless VICE monitor: level 10 with `rng_seed=1` (third `rand_byte` = `$08`, `&3 == 0`) spawned fighter slot 0 with `fx_double=1` and a formation animation pointer (`$88–$8A`, leaving shot pointer `$07F9=$81` and patrol pointer `$07FA=$82` intact); level 10 with `rng_seed=160` (third `rand_byte` = `$69`, `&3 == 1`) and level 9 with `rng_seed=1` both spawned single (`fx_double=0`, `$07FB=$83`). With `fx_double=1`, `fx_x_lo=160`, `fx_y=100`, `fx_points=90` at bounce 0, a shot box X178–186/Y102–108 overlapped the right/top mini-fighter box (X174–184/Y103–113) but not the left/bottom (X160–170/Y108–118), clearing `fx_active`, `s_active` and adding BCD `$80,$01,$00` (180); X162–170/Y113–119 overlapped only the left/bottom box and also killed the formation; the same lower shot at bounce 2 (boxes shifted up 2 px) missed. Overlapping the player box with a formation reduced lives 3→2. Firing: at level 14 with `fx_fire_tmr=0`, `fx_x_lo=160`, `fx_y=40`, player at (160,130) no shot spawned (`es_active=0`); at level 15 with `fx_fire_tmr=0` the same aligned/above setup one frame spawned an enemy shot (`es_active=1`, `es_x=160`, `es_y=54` after the same-frame +2 move from 52) and reset `fx_fire_tmr=90`; with `es_active=1` already set, the formation skipped firing and left its timer at 0 to retry. Alignment/above conditions verified in row 19. |
| 18 | Rows 18–24 display the multicolor bitmap La Guaira coast backdrop (Mount Ávila twin peaks + tower, modernist lab with animated arch window and blinking mast beacon, pier-less platform with deck at pixel 176, a wavy coastline/land strip keeping the platform/lab clear of the shoreline, and an 8-phase swash animation washing lacy foam in and out over a wet shore band with per-phase shore palette swapping) via a glitch-free raster IRQ split; rows 0–17/HUD, landing line, collisions and gameplay remain unchanged. | `make clean && make` clean; VICE `-VICIIfilter 0 -exitscreenshot` captures of intro/title/play/game-over showed the band with Ávila, lab, platform, ocean and unchanged text/HUD/stars; monitor confirmed phase-7 and phase-0 960-byte ocean images matched generator output at `$3B80`, `bg_phase` advanced every 4 frames through the 8-phase loop, phase ocean screen/colour attrs matched generator tables, beacon/window colour-RAM nibbles followed the 8-phase tables (phase-7 low nibbles 0/8/8), and the top/bottom split IRQs fired at raster lines 194/251 (timed to blanking; no band-line glitch). Swash update regenerated bitmaps/attrs cleanly: quantized previews across phases 0–7 show the lacy white foam edge advancing onto the shore (peak phase 3) and receding over a growing dark-grey wet band with foam remnants (phases 4–7/0), horizontal ripple dashes in deep water, and a clear platform/lab land margin under the clamped waterline (≥ rel y 5.0). Ship at X=196,Y=155 aligned with the platform deck at pixel 176; left-edge collision regression (−24 no hit, −10 hit) passed; stopwatch worst phase-tick update 10,513 cycles (19,656-cycle frame). |
| 19 | The patrol ship and double-fighter formations aim their downward fire at the player: they fire only when directly above the player (horizontally aligned within ±10 px and above the player's Y), and hold a zero cooldown until they can fire. | Headless VICE monitor with enemy speeds zeroed and player at (160,130): patrol (`pt_y=20`) with timer 0 fired at `pt_x`=160, 170, 150 (`es_active=1`, `es_x=pt_x`, `es_y=34` after +2 move, `pt_fire_tmr=90`), did not fire at 171/149 (timer stayed 0), decremented timer 5→4, did not fire with player at Y=20 (patrol not above), and did not fire while `es_active=1` (timer stayed 0); level 20 aligned fired; a miss left timer 0 and the next aligned frame fired immediately. Formation (`level=15`, double, `fx_y=40`) with timer 0 fired at `fx_x`=160, 170, 150 and 296 with player X=296 (`es_active=1`, `es_x=fx_x`, `es_y=54`, `fx_fire_tmr=90`), did not fire at 171/149 (timer stayed 0), decremented timer 5→4, and did not fire at `fx_y`=130/131 (not above), at level 14, as a single fighter, or while `es_active=1` (timer stayed 0). |
| 20 | The ship can only land on the platform deck: landing succeeds when all of the ship's landing legs (sprite columns 3–20) are fully on the platform deck (left edge `p_x` within 141–227); attempting to land at the landing line outside that horizontal range loses a life without refilling fuel or completing a landing. | Headless VICE monitor at `state_update` with `game_state=PLAY`, `lives=3`, `cargo=6`, `fuel=60`, `fuel_tick=12`, `input_state=DOWN` and `p_y=155`: valid platform X values 142, 226 and 196 entered `ST_LANDING` (state 2) with lives unchanged, `fuel=100` and cargo preserved; off-platform X values 140, 228, 296 and 0 entered `ST_DEATH` (state 4) with lives 3→2 and `fuel=60` unchanged. Below the landing line at `p_y=153` no landing triggered. |

| 21 | Fighters use the 16×12 green demon-hybrid design and ping-pong three wing-flap frames (`$83` wings up, `$84` wings mid, `$8B` wings down, then back through `$84`) every 4 frames; double-fighter formations render two staggered 10×10 mini-fighters with opposite-phase wing flaps in three combined animation frames (`$88` left up/right down, `$89` both mid, `$8A` left down/right up, then back through `$89`), staggered 5 px vertically (left at Y offset 8, right at Y offset 3), and the 8-hardware-sprite budget is unchanged. | Sprite blocks `$83` (wings up), `$84` (wings mid) and `$8B` (wings down, at `$22C0`) hold the 16×12 demon-hybrid art centered in the 24×21 fighter cell at cols 4–19/rows 5–16; `fx_write` selects from the ping-pong table `$83,$84,$8B,$84` using `(frame_ctr >> 2) & 3` (4-frame cadence) for single fighters. Formation blocks `$88–$8A` at `$2200–$22BF` hold two staggered 10×10 mini-fighters (left/bottom box at Y offset 8, right/top at Y offset 3) with opposite-phase wing flaps, selected from `$88,$89,$8A,$89`. Headless VICE monitor confirmed active single pointers cycle `$83 → $84 → $8B → $84` and formation pointers cycle `$88 → $89 → $8A → $89` every 4 frames; linker map shows 12 blocks in `$2000–$22FF` and DATA at `$2300–$255D` with no overlap. |
| 22 | Single fighters and double-fighter formations bounce upward on the wing downstroke: rendered Y offset `0, −1, −2, −1` px across the base-phase ping-pong frames, with collision boxes tracking the same Y; formation boxes remain staggered at Y offsets 8 (left) and 3 (right). | Headless VICE monitor at `main_loop` with stationary fighters (`fx_y=100`): a single fighter (`fx_double=0`) over 16 frames showed `fx_bounce` `0 → 1 → 2 → 1` in lockstep with pointers `$83 → $84 → $8B → $84`, and a formation (`fx_double=1`) over 24 frames showed the same `0 → 1 → 2 → 1` bounce in lockstep with pointers `$88 → $89 → $8A → $89`; sprite 3 `$D007` read `150 → 149 → 148 → 149` (`fx_y − fx_bounce + SPRITE_Y_OFFSET`) in both cases. `check_fighter_hit` subtracts `fx_bounce` from `fx_y` for the single box and both formation boxes; shot tests confirmed left/bottom and right/top boxes hit independently at bounce 0 and shift up 2 px at bounce 2. Build clean, `ZEROPAGE` `$0002–$0088`, `CODE` ends `$1E3D` with no overlap. |
| 23 | From level 22 onward, double-fighter formation spawns increase to 1-in-2; formations start with a 0 fire cooldown on spawn so they fire when crossing directly above the player rather than missing their pass due to an elapsed spawn cooldown. | Headless VICE monitor spawn tests with `rng_seed` fixed: level 9/seed 1 single; level 10/seed 1 double; level 10/seed 160 single; level 21/seed 64 (`rand_byte=$3A`, `&3==2`) single; level 21/seed 1 double; level 22/seed 64 double (`&1==0`); level 22/seed 160 single; level 30/seed 64 double. Every spawned formation (`fx_double=1`, formation animation pointer `$88–$8A`) had `fx_fire_tmr=0` immediately after spawn. Crossing test at level 22 with `fx_x=-24` moving right at `$0300`, `fx_y=40`, player at `(160,130)`: formation fired at `x=150` (`es_active=1`, `es_x=150`, `es_y=53`, `fx_fire_tmr=90`). |
| 24 | Fighter sprites 3–4 are green (`$05`) on levels 1–4 and switch to pink / light red (`$0A`) from level 5 onward, reverting to green on a new game (formations at level 15+ are yellow instead; see criterion 25). | `update_difficulty` compares `level` against `FIGHTER_PINK_LEVEL` (5) and writes `FIGHTER_COLOR_GREEN` (`$05`) or `FIGHTER_COLOR_PINK` (`$0A`) to `VIC_SPR_COL+3` and `VIC_SPR_COL+4` (`$D02A`/`$D02B`). Because `update_difficulty` runs at init, on every `start_game` (level reset to 1 → green), and after each level increment on a full-cargo landing (level 5 → pink), the colour follows progression automatically. Build clean; `ca65`/`ld65` produce `build/starsystemrescue.prg`. |
| 25 | From level 15 onward (the level formations begin firing), double-fighter formations are drawn in yellow (`$07`) instead of pink, while single fighters remain pink; formation colour is set per spawned slot. | In `enemies.asm` `fx_do_spawn` (after `fx_ptr_write`), the spawned slot's colour (`VIC_SPR_COL+3,x`, i.e. `$D02A`/`$D02B`) is written per spawn: if `fx_double` is set and `level >= FORMATION_FIRE_LEVEL` (15) it writes yellow (`7`); otherwise it applies the base rule (`FIGHTER_PINK_LEVEL` 5 → pink `$0A`, else green `$05`). This overrides the slot-wide base colour from `update_difficulty`, so a level-15+ formation and a simultaneous single fighter in the other slot can show yellow and pink at once, and a later single spawn in the same slot reverts to pink. |
| 26 | From level 20 onward, the La Guaira lab is replaced by the upgraded futuristic white concave A-frame base (spire-topped apex flaring to a wide base, swept roof cap, tall arched portal with light-blue glint, cyan skylight and side glass, white/dark-grey mast tower); the standard lab returns on a new game. The ocean animation, beacon/window light animation (now including three upgraded window light cells), platform, HUD and gameplay are unchanged. | `tools/generate_background.py` emits `std_lab_bitmap` and `up_lab_bitmap` (288-byte blocks: 4 rows × 9 cells × 8 bytes), `up_lab_screen_attrs`/`up_lab_color_attrs` (36 bytes each), `up_light_cell_addrs` (4 words: beacon + 3 window cells) and `up_light_colors` (8×4 bytes), and the prototype previews `reference/avila_lab_band_level20_prototype.png` / `avila_lab_level20_prototype.png` match the frozen art. `draw_background` selects the block from `level >= LAB_UPGRADE_LEVEL` (20), copies 4×72-byte bitmap rows (source stride 72, destination stride 320) and, for upgraded, 4×9-byte screen/colour attribute rows (source stride 9, destination stride 40), sets `base_upgraded`, and `apply_light_colors` uses 3 standard vs 4 upgraded light cells per phase. Verified with headless VICE (`x64sc -pal -warp`) screenshots: the normal build renders the standard lab at level 1; a temporary level-20-init build renders the upgraded white curved lab at the intro; the standard and upgraded previews are regenerated by the generator. Linker map: BGDATA `$4000–$6AAD` (within `$4000–$6FFF`), ZEROPAGE `$0002–$0089`; build clean. |
| 27 | `make` builds a boot splash PRG and a `.d64` containing `SPLASH` first and `STARSYSTEMRESCUE` second. Booting the disk shows the full-screen multicolor bitmap cover-art splash (title, cyber-demons, saucer ship, La Guaira coast) for 250 frames (~5 s) or until Fire/Space, then loads the game and enters the story intro; the standalone game `.prg` still boots directly to the intro. | `make clean && make` built `build/starsystemrescue.prg` (26,625 bytes), `build/splash.prg` (16,145 bytes; `CODE` `$0801–$0978`, `SPLASH` data `$2000–$470F` = 8000-byte bitmap + 2×1000-byte attribute tables, ≤4 colours/cell) and `build/starsystemrescue.d64` (`c1541 -list`: `SPLASH` 64 blocks first, `STARSYSTEMRESCUE` 105 blocks second). Headless VICE `-exitscreenshot` capture of the splash matched `reference/splash_final_preview.png`; both the splash-PRG-plus-d64 flow and authentic `.d64` disk autostart reached the story intro after the timeout. Splash init copies screen/colour tables to `$0400`/`$D800`, sets `$D011=$3B`/`$D016=$D8`/`$D018=$18`, and returns through `$C000` (RTS address pushed as `$BFFF`) to game entry `$080D`. Fire/Space rising-edge skip and the red-border load-error retry are source-verified. The game PRG remains standalone and boots directly to the intro. |

## Regression Notes

- **Multicolor bitmap band:** rows 18–24 require both BMM (`$D011` bit 5)
  and MCM (`$D016` bit 4); the raster IRQ split at lines 194/251 toggles
  both and restores text mode before line 251. The band bitmap bytes at
  `$3680–$3F3F` are cell-major (8 contiguous bytes per 8×8 cell) and the
  ocean rows (`$3B80–$3F3F`) are refreshed one 320-byte character row per
  frame across three frames to stay well inside the PAL frame budget.
  Light cells animate solely through colour-RAM nibbles, so their pixels
  are forced onto bit pair `11`. On the 4-frame ocean phase tick,
  `apply_ocean_attrs` copies 120 screen + 120 colour attribute bytes for
  rows 22–24; row-4 shore cells use palette black/blue/dark-grey/accent,
  with colour-RAM bit pair `11` as a foam accent that alternates white
  (`$01`) and light blue (`$0E`) per cell and phase. The top ocean row's
  land/shore strip is bounded by `shore_line(x, ph)` so the ocean top edge
  is a wavy coastline and the platform/lab stay clear above the waterline.
  VICE monitor reads of colour RAM include an open-bus high nibble; mask
  with `$0F` when comparing against generated attribute tables.
- **Left-edge collision:** fighters and the patrol ship spawn at `x=-24`
  and are partly visible before their left edge reaches `x=0`. Collision
  box X coordinates are shifted by `+24` (translation-invariant AABB)
  so these negative logical positions stay unsigned and remain solid
  over their visible pixels.

- **Boot splash / RTS +1:** the KERNAL `LOAD` return trampoline lives at
  `$C000` (safe RAM not overwritten by the game load); the pushed return
  address must be `$BFFF` because `RTS` increments the pulled address.
  `c1541 -write` destination names must be passed in lowercase
  (`splash`, `starsystemrescue`) to store standard uppercase CBM PETSCII
  filename bytes; uppercase CLI names become high-bit PETSCII and are not
  found by KERNAL `LOAD`.
- **Landing wording (Feature A):** player-facing labels use `LANDING`; internal identifiers stay `level`. The displayed landing is `level - 1`, starting at `LANDING 00`; a full-cargo landing banner shows the pre-increment landing number just completed.
- **Splash screen state:** the splash PRG must copy screen and colour
  attribute tables to `$0400`/`$D800` before setting BMM+MCM. Before
  calling KERNAL `LOAD`, the splash blanks the display (`$D011=$0B`,
  `$D016=$C8`) because the game loads over `$0801–$6FFF`, including the
  splash bitmap at `$2000–$3F3F`; otherwise the splash visibly corrupts
  into garbage colours during the load. The game PRG likewise leaves
  bitmap mode and blanks the display at the start of its init (before the
  charset copy overwrites `$2800–$2FFF`), clears screen and colour RAM
  before enabling display, and then draws the intro, so no splash residue
  or corrupted frame is shown during load/init.

## Known Spec Conflicts / Choices

- **Level 8 fighter speed:** §9 formula produces `$01A0` (1.625 px/frame);
  the §9 table row prints 1.750. The formula matches every other table
  row and all caps, so it was implemented; see README.
- **Respawn Y:** chose Y=100 (true visible screen centre) rather than
  the spec’s literal Y=200, which is outside the 200-line display.
- **Pod spawn X:** chose 24–296 (sprite stays fully on-screen) rather
  than 24–304.
- **Multicolor bitmap mode:** the planned-feature document listed BMM
  (`$D011` bit 5) but not MCM (`$D016` bit 4); VICE verification confirmed
  both bits are required for multicolor bitmap, so the split toggles both.
