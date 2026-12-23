# Changelog — C64DevKit

Historical change log in the spirit of OpenSpec: every change is a
semantic unit with a date-prefixed ID, a **What** (the concrete
change), and a **Why** (the problem or intent it addressed).  Commit
hashes link each entry back to the git record.

**Conventions**

- One entry per change (a change may span several commits).
- ID: `YYYY-MM-DD · short slug`, newest first.
- **What** — behaviour, files, systems touched.
- **Why** — the motivation.  For bug fixes, the symptom.
- **Commits** — the contributing hashes.
- Maintain by hand: when you commit a change, append its entry at the
  top of the list.  `git log --oneline` remains the raw record.

---

## 2026-12-23 · framework: playtest/QA automation (playtest, profile, soak)

- **What:** added `c64devk playtest`, `c64devk profile` and `c64devk soak`
  plus `c64devk/playtest.py`, an isolated-Xvfb VICE harness, and the
  `qa-playtest` skill. `playtest` runs YAML scenarios (`qa/*.yaml` or
  `spec/playtest.yaml`) with frame-stepped joystick/keyboard input,
  `poke`/`check` assertions, deterministic monitor screenshots with
  golden PNG diffing, and memory-snapshot golden comparison; `profile`
  measures per-frame or label-to-label stopwatch cycles against PAL/NTSC
  budgets; `soak` drives seeded random input chunks to detect hangs and
  invalid game state. Extended `c64devk shot` with `--golden`,
  `--update-golden`, `--threshold` and `--diff`. Added
  `vice_bridge.launch_qa` (no keybuf double-run, randomized autostart
  delay disabled, deterministic entry breakpoint), monitor
  `screenshot_to`/`save_memory`/stopwatch helpers, VICE `.lbl` symbol
  parsing, batched `run_until_break(ignore_hits=...)`, and fixed
  `run_until_break` consuming the breakpoint definition reply, deleting
  all checkpoints (not only 1-5), and waiting for the real stop notice
  plus prompt. Updated `c64devk doctor`, `bin/install-skill`,
  `skills/SKILL.md`, `README.md` and `.gitignore` (`qa/artifacts/`).
- **Why:** the roadmap's highest-priority gap was automated
  playtesting/QA to back `shot`, `audio` and `test` with repeatable
  input, visual/state regression and performance checks.
- **Verification:** `python3 -m pytest -q` (all tests pass, including new
  playtest/vice_bridge unit tests). Live checks against the existing
  dodge and starsystemrescue builds (no rebuild): dodge smoke script
  produced identical golden screenshot (0/104448 pixels differ) and
  snapshot (96 bytes match) across repeated runs with deterministic
  sprite movement; starsystemrescue intro produced identical PNG and
  zero-page snapshot across repeats; `profile` on dodge reported
  19656-cycle PAL frame period and label-to-label logic spikes;
  `soak --seconds 2 --seed 7` passed with valid state.
- **Commits:** (this change set)

---

## 2026-12-23 · framework: roadmap of high-value skill/tooling improvements

- **What:** added a "High-value next improvements" roadmap section to
  `README.md` covering the biggest missing skills/tooling relative to
  agent-oriented game-dev toolkits: playtest/QA automation, art &
  animation pipeline, SID audio/music authoring, level & encounter
  design, supporting tooling (screenshot regression diffing, cycle
  profiler, SID helpers, `.tap`/`.crt` builders) and secondary skills
  (6502 optimisation, release packaging, GDD/spec authoring,
  reverse-engineering/porting, advanced C64 effects, accessibility).
- **Why:** the gap analysis should live in the repository roadmap so
  future work is prioritised around the existing spec → build → VICE →
  balance loop.
- **Verification:** documentation-only change; roadmap renders in
  `README.md` and no code/build artifacts changed.
- **Commits:** (this change set)

---

## 2026-12-23 · framework: `game-balance` skill for gameplay fairness review

- **What:** added `skills/game-balance/SKILL.md`, a reusable agent skill
  for auditing C64DevKit games (YAML spec-driven and standalone):
  builds the game model, checks farming/point-farming loopholes,
  impossible/unfair levels, difficulty curves, scoring/lives/fuel
  economies, softlocks, hardware/C64 arithmetic traps, and
  spec-vs-implementation mismatches; provides VICE-monitor verification
  steps, a severity rubric, and a required evidence-backed report
  format. Updated `bin/install-skill` to install `game-balance` (and
  fixed the `c64devk` skill symlink source to `skills/SKILL.md`), and
  cross-referenced the new skill from `skills/SKILL.md` and `README.md`.
- **Why:** requested a framework capability that surfaces gameplay
  balance issues such as farming loopholes and impossible levels before
  release.
- **Verification:** installed via `bin/install-skill`; skill frontmatter
  (`name`, `description`) matches the existing skill convention and the
  new symlink resolves to the framework file.
- **Commits:** (this change set)

---

## 2026-12-23 · starsystemrescue: dithered reference-based coast backdrop

- **What:** replaced the procedurally authored background band with an
  ordered-dithered quantisation of the two new look mockups
  (`reference/proposed_basic_background.jpeg` standard and
  `reference/proposed_evolved_background.jpeg` level-20) at 160×56 fat
  pixels, keeping black background + at most three extra colours per cell.
  `tools/generate_background.py` now quantises both static 4-row blocks
  (ridge + lab bitmap and screen/colour attrs), derives an 8-phase animated
  ocean from the mockup ocean texture (travelling deep swell displacement +
  shore swash + the existing per-phase shore accent swap), and keeps the
  beacon/arch-window light-cell animation (3 standard / 4 upgraded cells).
  `src/background.asm` swaps the full static rows 18–21 block via `draw_lab`
  (1280 bitmap + 160 screen + 160 colour bytes), shares the ocean screen
  attributes across phases, aliases ocean phase 0 to `OCEAN_BITMAP` to drop
  the duplicate 960-byte table, and uses compact 160-byte/1280-byte copy
  routines. BGDATA now ends at `$6B5D`; `zeropage.inc` drops the old lab
  sub-block constants. Updated `spec.md`, `README.md`, `TESTING.md`,
  `FEATURES/multicolor-bitmap-background.md` and regenerated
  `src/data/background.inc` + previews.
- **Why:** the user supplied dithered basic/evolved backdrop mockups to give
  the La Guaira coast a richer, smoother dithered look than the blocky
  procedural art could achieve, while retaining ocean/light animation and
  the level-20 base upgrade.
- **Verification:** `make clean && make` clean (CODE ends `$1F4C`, BITMAP
  2240 bytes `$3680–$3F3F`, BGDATA `$4000–$6B5D`, ZEROPAGE `$0002–$0089`).
  Headless VICE monitor matched the runtime standard static bitmap, screen
  and colour attrs rows 18–21, shared ocean screen attrs, active-phase ocean
  colour/bitmap tables and light nibbles against the generated tables; a
  temporary level-20-init build rendered the upgraded dithered scene with
  all 1280/160/160 static bytes matching `up_static_*` and four upgraded
  light nibbles (`2/7/7/7`). VICE window captures confirmed the standard and
  upgraded dithered scenes and platform deck at pixel 176. Regenerated
  previews match the mockups.
- **Commits:** (this change set)

---

## 2026-12-22 · starsystemrescue: base upgrade refreshes on any landing

- **What:** factored the la Guaira lab copy/attribute/light refresh into
  `draw_lab` and called it both from `draw_background` (full screen setup)
  and from `advance_landing_stage` when a valid landing advances internal
  `level` to 20. The upgraded lab now appears immediately on partial and
  zero-cargo landings that cross the threshold, without waiting for a
  full-cargo field reset. Documented that `level >= 20` corresponds to HUD
  `LANDING 19` (the 19th valid landing). Updated `src/background.asm`,
  `src/rescue.asm`, `spec.md`, `README.md` and `TESTING.md`.
- **Why:** a player who advanced via partial landings reached `LANDING 23`
  with the standard lab still showing, because the lab was only redrawn by
  `draw_background` during a full-cargo field reset.
- **Verification:** headless VICE monitor with `level=19`, `cargo=3`,
  `fuel=60`: a valid partial landing returned to `PLAY` with `level=20`,
  `base_upgraded=1` and the upgraded lab drawn immediately; build clean
  (`CODE` ends `$1FAB`).
- **Commits:** (this change set)

---

## 2026-12-22 · starsystemrescue: full-cargo disembark points and chime (Feature C)

- **What:** added a `DISEMBARK` state between `LANDING` and `LEVEL_COMPLETE`
  for full-cargo landings. Six crew leave the cargo HUD one at a time
  (4 frames each, 24 frames total); each removal awards `rescue_points`
  using the pre-increment level and plays the next note of a new ascending
  six-note chime (`sfx_chime_tbl`, C6–E6–G6–C7–E7–G7 pulse) on voice 1.
  After the sixth removal the `land_fuel × 10` landing bonus is added, the
  completed-landing banner is drawn, the landing counter advances, and the
  field resets. Player input stays locked throughout. Updated
  `src/rescue.asm`, `src/sound.asm`, `src/zeropage.inc`, `src/main.asm`,
  `spec.md`, `README.md` and `TESTING.md`.
- **Why:** the full-cargo payout previously jumped straight to the total;
  the requested presentation makes the per-human rescue reward visible and
  audible before the landing bonus.
- **Verification:** headless VICE monitor on a full-cargo landing at level 1
  (cargo=6, fuel=60): cargo decreased 6→0 and score increased 50 per 4-frame
  tick (50→250) with SID voice-1 notes C6/E6/G6/C7/E7/G7 (`ctrl=$41`,
  frequencies `$9C/$45`, `$B4/$57`, `$4C/$68`, `$38/$8B`, `$68/$AF`,
  `$98/$D0`); on the sixth removal the 600-point bonus brought the total to
  900, state became `LEVEL_COMPLETE` (timer=50), level=2, banner showed
  `LANDING 00`, HUD `LANDING 01`, and sprites were disabled. Build clean.
- **Commits:** (this change set)

---

## 2026-12-22 · starsystemrescue: every valid landing raises difficulty (Feature B)

- **What:** every valid platform landing now advances the landing/difficulty
  stage (`level++`, capped at 255, then `update_difficulty`): 1–5 cargo
  loses one cargo, refills fuel, awards no score, and advances; 0 cargo
  loses a life, refills fuel, and advances; missed approaches still do not
  advance. Extracted `advance_landing_stage` and used it for partial,
  zero-cargo and full-cargo landings. Updated `src/rescue.asm`, `spec.md`,
  `README.md` and `TESTING.md`.
- **Why:** partial landings previously refilled fuel with no difficulty
  increase, allowing indefinite farming at landing 00/level 1; difficulty
  must increase with every single landing.
- **Verification:** headless VICE monitor: partial landing (cargo=3, fuel=40)
  returned to PLAY with cargo=2, fuel=100, score unchanged, level=2 and
  recomputed difficulty (`rescue_pts` 50→100, `pt_allowed` 0→1, `max_fx` 1→2,
  `fx_speed` `$00C0`→`$00E0`, `fx_points` 20→30); zero-cargo landing
  (cargo=0, fuel=30) entered DEATH with lives 3→2, fuel=100 and level=2.
- **Commits:** (this change set)

---

## 2026-12-22 · starsystemrescue: Landing HUD wording (Feature A)

- **What:** renamed the player-facing progression label from `LV nn` to
  `LANDING nn` and the completion banner from `LEVEL nn` to `LANDING nn`.
  The Landing counter starts at `LANDING 00` and displays internal
  `level - 1`; internal `level` stays 1-based. A full-cargo landing draws
  the banner before incrementing `level`, so it shows the landing just
  completed, then the HUD advances to the next Landing. Updated
  `src/data/screens.inc`, `src/hud.asm`, `src/rescue.asm`, `spec.md`,
  `README.md` and `TESTING.md`.
- **Why:** "Level" suggested landing frequently was the objective; the
  counter is actually the landing/difficulty stage, and the banner should
  make clear which landing was completed.
- **Verification:** `make clean && make` clean; headless VICE showed the
  play HUD as `LANDING 00` at level 1.
- **Commits:** (this change set)

---

## 2026-12-22 · starsystemrescue: clean splash-to-game load transition

- **What:** blanked the display in `src/splash.asm` before KERNAL `LOAD`
  (`$D011=$0B`, `$D016=$C8`), because the game loads over `$0801–$6FFF`
  and overwrote the splash bitmap at `$2000–$3F3F` during loading. In
  `src/main.asm`, leave splash multicolor bitmap mode and blank the
  display before copying the charset over `$2800–$2FFF`, then clear
  screen and colour RAM before enabling display. Updated `README.md` and
  `TESTING.md`.
- **Why:** the splash visibly corrupted into weird colours while the game
  loaded and initialised.
- **Verification:** headless VICE captures show a clean black screen
  during load and the story intro after loading.
- **Commits:** (this change set)

---

## 2026-12-22 · starsystemrescue: boot splash + .d64 distribution

- **What:** added a boot splash loader PRG (`src/splash.asm`,
  `splash.cfg`, generated `src/data/splash.inc` via
  `tools/generate_splash.py` using framework `c64devk image`) that
  displays `reference/CoverArt.jpeg` as a full-screen 160×200 fat /
  320×200 physical multicolor bitmap (black background, ≤3 extra colours
  per cell, detail-masked ordered dither), waits 250 PAL frames (~5 s) or
  a Fire/Space rising edge, then KERNAL-loads `STARSYSTEMRESCUE` from
  drive 8 (SA 1) and returns through a `$C000` trampoline (pushed
  `$BFFF` for RTS +1) to game entry `$080D`. Makefile now builds
  `build/splash.prg` and `build/starsystemrescue.d64` with `c1541`
  (`SPLASH` first, `STARSYSTEMRESCUE` second, lowercase write names for
  standard CBM uppercase directory names); `run` launches the game PRG
  and new `run-splash` boots the disk with warp. Load failure shows a
  red border and waits for Fire to retry. Game memory map/code unchanged.
- **Why:** distribute a single `.d64` with a painted cover-art splash
  instead of raw PRGs, while keeping the standalone game PRG usable.
- **Verification:** `make clean && make` builds game PRG (26,625 bytes),
  splash PRG (16,145 bytes) and d64 (`SPLASH` 64 blocks first,
  `STARSYSTEMRESCUE` 105 blocks second). Headless VICE screenshots match
  `reference/splash_final_preview.png`, and both splash-PRG-plus-d64 and
  authentic `.d64` disk autostart reach the story intro after timeout.
- **Commits:** (this change set)

---

## 2026-12-22 · framework: bitmap image conversion (`c64devk image`)

- **What:** added `c64devk/bitmap.py` and the `c64devk image` CLI command
  for converting PNG/JPG artwork to C64 bitmap-mode data tables. Supports
  multicolor bitmap (160×200 fat / 320×200 physical, fixed global
  background + ≤3 extra colours per 8×8 cell; 8000-byte cell-major
  bitmap, 1000-byte screen RAM, 1000-byte colour RAM) and hires bitmap
  (320×200, 2 colours per cell; bitmap + screen RAM). Options cover crop,
  saturation/contrast, background colour, 8×8 Bayer ordered dither or
  none, dither strength, detail-mask attenuation, output format
  (`bin`/`inc`/`both`) and preview scale. Emits binary tables and/or an
  ACME include plus a preview PNG. `c64devk doctor`/`setup` report Pillow
  and numpy as optional image dependencies; README and `skills/SKILL.md`
  document the workflow.
- **Why:** automatic palette-constrained conversion plus detail-masked
  ordered dithering makes painterly artwork usable as C64 multicolor
  bitmap screens; sharing it in the framework avoids duplicated
  per-project conversion scripts.
- **Verification:** `python3 -m pytest -q` — 171 passed, including 19 new
  bitmap/CLI tests (constraint sizes, decode round-trip for multicolor and
  hires, custom background, dither/detail-mask behaviour, crop/option
  validation, bin/inc output, CLI integration, doctor output). Verified
  `c64devk image` on `CoverArt.jpeg` produces 8000/1000/1000-byte tables
  with max 4 colours/cell (371 full cells) and a matching preview.
- **Commits:** (this change set)

---

## 2026-12-21 · framework: requirement/scenario test traceability

- **What:** added optional `spec/requirements.yaml` registry
  (`requirements` with `id`, `text`, and `scenarios` ids/texts) and
  `requirement` / `scenario` / `covers` tags on `spec/tests.yaml` cases.
  New `c64devk/requirements.py` loads/validates the registry (duplicate
  or malformed IDs) and `validate_links` reports unknown/orphan test
  references as errors and uncovered requirements/scenarios as warnings.
  `c64devk check` runs this validation when the registry is present and
  reports requirement/scenario counts; `c64devk test` parses the tags
  and prints linked IDs beside live test results. New project template
  scaffolds a commented `spec/requirements.yaml` and mentions the tags
  in `spec/tests.yaml`; README, `AGENTS.md` and tests updated.
- **Why:** closes the last high-value OpenSpec gap for a solo workflow —
  makes the test suite provably trace back to documented behaviour and
  flags requirements/scenarios that have no test.
- **Verification:** `python3 -m pytest -q` — 152 passed, including 25 new
  requirement/traceability tests (registry loading/validation, link
  resolution, coverage warnings, tag parsing, result display, and CLI
  `check` integration).
- **Commits:** (this change set)

---

## 2026-12-21 · framework: delta specs in change folders

- **What:** `c64devk change new` now scaffolds `delta.yaml` alongside
  `proposal.md` and `tasks.md`. A delta supports `added` (full
  definitions), `modified` (partial field updates keyed by name; lists
  and maps replace wholesale), and `removed` (names) for `sprites` and
  `behaviors`. `c64devk check` validates active deltas (sections, ops,
  allowed fields, duplicate/conflicting names, and add/modify/remove
  references against `spec/*.yaml`). `c64devk change archive` validates
  the delta, promotes it into `spec/sprites.yaml` / `spec/behaviors.yaml`
  before archiving, and reports promoted files; promotion edits only the
  affected list item/fields, preserving comments and formatting
  elsewhere. `build`, `test`, `run` and `check` overlay active deltas
  in memory when loading `ProjectSpec`, so the feature can be built and
  verified before archiving while canonical `spec/*.yaml` stays clean.
  `change show` prints `delta.yaml`; README, `AGENTS.md`,
  `skills/SKILL.md` and tests updated.
- **Why:** lets canonical specs stay stable while a feature is in
  flight, makes spec changes explicit and reviewable, and closes the
  drift between `spec/*.yaml` and code without losing the comment-heavy
  design documentation in `behaviors.yaml`.
- **Verification:** `python3 -m pytest -q` — 127 passed, including new
  tests for delta validation rules, comment-preserving promotion,
  rejected invalid deltas, missing-spec creation, `check` integration,
  in-memory build overlay and CLI archive promotion.
- **Commits:** (this change set)

---

## 2026-12-21 · framework: change folders (new/list/show/archive)

- **What:** added a change-folder lifecycle: `c64devk change new <slug>`
  scaffolds `changes/<slug>/proposal.md` + `tasks.md`, `change list`
  shows active changes with checkbox progress, `change show <slug>`
  prints both files, and `change archive <slug>` moves the folder to
  `changes/archive/<YYYY-MM-DD>-<slug>/` and prepends a CHANGELOG entry
  (What/Why/Verification/Commits) built from the proposal sections.
  `archive` refuses incomplete checklists unless `--force` is passed.
  New projects scaffold `changes/` and `CHANGELOG.md`; README,
  `skills/SKILL.md` and `AGENTS.md` document the workflow. New module
  `c64devk/changes.py` and tests `tests/test_changes.py`.
- **Why:** a single dev working across sessions needs a durable planning
  unit (proposal + tasks) and an automated archive/CHANGELOG step instead
  of ad-hoc session notes and hand-maintained change history.
- **Verification:** `python3 -m pytest -q` — 118 passed, including 21 new
  change-lifecycle tests (slug validation, scaffolding, task counting,
  proposal parsing, force/incomplete archive, changelog prepend ordering,
  CLI new/list/show/archive and new-project scaffolding).
- **Commits:** (this change set)

---

## 2026-12-21 · starsystemrescue: staggered opposite-phase formation fighters

- **What:** double-fighter formations now render two staggered 10×10
  mini-fighters (new small-fighter art) side by side at X offsets 0 and
  14, with the left/bottom fighter at Y offset 8 and the right/top
  fighter at Y offset 3 (5 px stagger). The pair flaps in opposite phase
  across three combined animation blocks `$88–$8A`
  (`$88` left up/right down, `$89` both mid, `$8A` left down/right up,
  then back through `$89`), ping-ponged every 4 frames like the single
  fighter; the single wing-down frame moved to `$8B`. Formations now use
  the same `0, −1, −2, −1` flap bounce `fx_bounce_tbl` as single
  fighters, and both formation collision boxes follow the bounced Y at
  their staggered offsets. Extended `SPRITES` to `$2000–$22FF` (12
  blocks), shifted `DATA` to `$2300–$255D`, and updated
  `src/data/sprites.inc`, `src/enemies.asm`, `src/player.asm`,
  `src/zeropage.inc`, `starsystemrescue.cfg`, `spec.md`
  §5/§8/§12/§14, `README.md`, `TESTING.md` and this changelog.
- **Why:** the smaller 10×10 mini-fighter needed a staggered formation so
  the pair reads as a coordinated two-ship element while staying within
  one hardware sprite; opposite-phase flapping and the downstroke bounce
  make the formation feel alive like the larger single fighter.
- **Verification:** `make clean && make` clean; linker map `SPRITES`
  `$2000–$22FF`, `DATA` `$2300–$255D`, `CODE` ends `$1E3D`, `ZEROPAGE`
  `$0002–$0088`. Headless VICE monitor at `fx_anim_done`/`main_loop`:
  formation pointer cycle `$88 → $89 → $8A → $89` with `fx_bounce`
  `0 → 1 → 2 → 1` and rendered sprite Y `150 → 149 → 148 → 149`;
  single cycle `$83 → $84 → $8B → $84` with the same bounce. Shot tests
  at bounce 0 hit the right/top box alone (X174–184/Y103–113) and the
  left/bottom box alone (X160–170/Y108–118), each awarding BCD 180, and
  a lower shot hit at bounce 0 but missed at bounce 2 when boxes shifted
  up 2 px.
- **Commits:** (this change set)

---

## 2026-12-20 · starsystemrescue: post-21 formation ramp + formation fire readiness

- **What:** double-fighter formation spawn chance now rises from 1-in-4
  (levels 10–21) to 1-in-2 (level 22 onward). Formation spawns now start
  with `fx_fire_tmr=0` instead of 90, so a formation is ready to fire as
  it crosses above the player; after firing it still resets the cooldown
  to 90. Updated `src/enemies.asm`, `spec.md` §8/§9/criteria 17/23,
  `README.md`, `TESTING.md` and this changelog.
- **Why:** level 21+ lacked high-level pressure, and formations were
  missing their single firing pass because the 90-frame spawn cooldown
  outlasted the ~55–60 frames needed to reach a centred player at
  `$0300` speed. Ready-on-spawn fire lets them shoot when they cross
  directly above the player; 1-in-2 doubles from level 22 raises the
  late-game density.
- **Verification:** `make clean && make` clean; linker map `CODE` ends
  `$1E2D`, `ZEROPAGE` `$0002–$0088`. Headless VICE monitor spawn tests:
  level 21/seed 64 (`$3A & 3 == 2`) single vs level 22/seed 64 double;
  every spawned formation had `fx_fire_tmr=0`. Crossing test at level 22
  (`fx_x=-24`, speed `$0300`, `fx_y=40`, player `x=160,y=130`) fired at
  `x=150` with `es_active=1`, `es_x=150`, `es_y=53`, `fx_fire_tmr=90`.
- **Commits:** (this change set)

---

## 2026-12-20 · starsystemrescue: fighter wing-down bounce

- **What:** single fighters now bounce upward with the downstroke of the
  wing-flap cycle. Added `fx_bounce` (2 zero-page bytes) and a
  `fx_bounce_tbl` (`0, 1, 2, 1`) parallel to the ping-pong frame table
  `$83, $84, $89, $84`; `fx_write` subtracts the bounce from rendered
  `fx_y` (so the wings-down frame `$89` sits 2 px higher), `check_fighter_hit`
  subtracts the same offset so the collision box tracks the sprite, and
  double-fighter formations stay at a fixed Y. Spawn resets `fx_bounce=0`.
  Updated `spec.md` §5/§8/criterion 22, `README.md`, `TESTING.md` and this
  changelog.
- **Why:** the user asked for a small 1–2 px upward bounce on the
  wings-down pose so the downstroke reads as pushing the fighter upward.
- **Verification:** `make clean && make` clean; linker map `ZEROPAGE`
  `$0002–$0088`, `CODE` ends `$1E1F`, `DATA` `$2280–$24DD` unchanged;
  headless VICE monitor confirmed `fx_bounce` `0→1→2→1` and sprite 3
  `$D007` `150→149→148→149` in lockstep with pointers
  `$83→$84→$89→$84`.
- **Commits:** (this change set)

---

## 2026-12-20 · starsystemrescue: demon-hybrid fighter with 3-frame wing-flap ping-pong

- **What:** replaced the fighter art with the supplied 16×12 green
  demon-hybrid design in three frames: `$83` wings up, `$84` wings mid,
  and new block `$89` (at `$2240`) wings down. `fx_write` now selects
  from a ping-pong table `$83,$84,$89,$84` using `(frame_ctr >> 2) & 3`
  (4-frame cadence, 16-frame wingbeat cycle); formations remain `$88`.
  Added the extra 64-byte block to the `SPRITES` segment and shifted the
  `DATA` segment from `$2240` to `$2280` in `starsystemrescue.cfg`.
  Updated `spec.md` §5/§8/§12/§14, `README.md`, `TESTING.md` and this
  changelog.
- **Why:** the user supplied a new 16×12 demon-hybrid fighter design plus
  three reference poses (wings up, mid, down) and asked to replace the
  fighter art and animate it smoothly.
- **Verification:** `make clean && make` clean; linker map confirmed
  SPRITES `$2000–$227F`, DATA `$2280–$24DD`, BITMAP `$3680–$3F3F` with
  no overlap; headless VICE monitor confirmed single-fighter pointer
  cycle `$83 → $84 → $89 → $84` every 4 frames and formation pointer
  stayed `$88`; still 8 hardware sprites.
- **Commits:** (this change set)

---

## 2026-12-20 · starsystemrescue: winged insect fighter design with wing-flap animation

- **What:** replaced the 16×12 fighter art in `src/data/sprites.inc` with
  the supplied green winged-insect design as two 16×12 wing-flap frames:
  block `$83` (frame A, wings spread) and block `$84` (frame B, wings
  raised). Added pointer-swap animation in `src/enemies.asm` (`fx_write`)
  that alternates single-fighter slot pointers `$83`/`$84` every 8 frames
  from `frame_ctr` bit 3, leaving double-fighter formations on block
  `$88`. Updated `spec.md` §5/§8/§14, `README.md`, `TESTING.md` and
  `CHANGELOG.md`.
- **Why:** the user supplied a 16×12 green insect design grid and an
  animation reference, asking for the fighter sprites to use that design
  and flap like the reference.
- **Verification:** `make clean && make` clean; sprite blocks extracted
  from the design, centered at fighter cell cols 4–19/rows 5–16; headless
  VICE confirmed single-fighter pointers toggle `$83`↔`$84` every 8
  frames while formation pointer stays `$88`; still 9 blocks in
  `$2000–$223F` and 8 hardware sprites.
- **Commits:** (this change set)

---

## 2026-12-20 · starsystemrescue: landing requires all legs on the platform

- **What:** corrected the landing X bounds to **141–227**
  (`LAND_X_MIN=141`, `LAND_X_MAX=227`) so all three landing legs (sprite
  columns 3–20, rows 17–20) are fully on the platform deck (pixel columns
  144–247), while the rest of the hull may overhang slightly. Updated
  `src/zeropage.inc`, `spec.md` §7/§14/Appendix A, `README.md` and
  `TESTING.md`.
- **Why:** the generous "any hull overlap" tuning (121–247) was too loose;
  the user clarified the ship's little legs have to fully be on the
  platform.
- **Verification:** `make clean && make` clean; headless VICE confirmed
  X=142/226/196 enter LANDING (fuel 100), while X=140/228/296/0 enter
  DEATH (lives 3→2, fuel unchanged at 60).
- **Commits:** (this change set)

---

## 2026-12-20 · starsystemrescue: generous platform landing overlap for testing

- **What:** widened the landing X bounds to **121–247**
  (`LAND_X_MIN=121`, `LAND_X_MAX=247`) so any overlap of the 24 px ship
  hull with the platform deck (pixel columns 144–247) counts as a landing.
  Updated `src/zeropage.inc`, `spec.md` §7/§14/Appendix A, `README.md`
  and `TESTING.md`.
- **Why:** the user asked for generous landing bounds while testing the
  new ship design, instead of requiring the whole hull to sit on the deck.
- **Verification:** `make clean && make` clean; headless VICE confirmed
  X=122/246/196 enter LANDING (fuel 100), while X=120/248/296/0 enter
  DEATH (lives 3→2, fuel unchanged at 60).
- **Commits:** (this change set)

---

## 2026-12-20 · starsystemrescue: new full-width 24×21 player ship sprite

- **What:** replaced sprite 0 in `src/data/sprites.inc` with the supplied
  24×21 three-legged design (white hires silhouette, 63 bytes + pad). The
  new hull uses the full 24 px width (sprite columns 0–23), so landing
  bounds returned to `LAND_X_MIN=144`, `LAND_X_MAX=224` to keep the
  visible hull wholly on the platform deck (pixel columns 144–247).
  Updated `spec.md` §7/§14/Appendix A, `README.md` and `TESTING.md`.
- **Why:** the user supplied a pixel-grid PNG of a new ship and asked to
  add it in; the wider opaque hull also required realigning the platform
  landing bounds with the visible hull.
- **Verification:** `make clean && make` clean; extracted sprite bytes
  match the 24×21 grid cell-for-cell; headless VICE confirmed X=144/224/196
  enter LANDING (fuel 100) and X=142/226/296/0 enter DEATH (lives 3→2,
  fuel unchanged at 60).
- **Commits:** (this change set)

---

## 2026-12-20 · starsystemrescue: loosen platform landing bounds to visible hull

- **What:** widened the platform landing X bounds from 144–224 to
  **139–227** (`LAND_X_MIN=139`, `LAND_X_MAX=227`) so they measure the
  ship's 16 px opaque hull (sprite columns 5–20) rather than the full
  24 px sprite cell including transparent side margins. Updated
  `src/zeropage.inc`, `spec.md` §7/§14/Appendix A, `README.md` and
  `TESTING.md`.
- **Why:** the bug report noted landings were a little too strict,
  especially at the left edge, where the ship could visually rest on the
  platform yet still die because of the 5 px transparent left margin.
- **Verification:** `make clean && make` clean; headless VICE monitor with
  `input_state=DOWN` at Y=155 confirmed X=140/226 (edges of reachable even
  range) and X=144/224/196 land, while X=138/228/296/0 still lose a life
  (3→2, fuel unchanged at 60).
- **Commits:** (this change set)

---

## 2026-12-20 · starsystemrescue: land only on the platform

- **What:** added horizontal platform bounds (`LAND_X_MIN=144`,
  `LAND_X_MAX=224`) to the landing trigger in `src/player.asm`: the 24 px
  ship must be wholly over the light-grey platform deck (pixel columns
  144–247) when descending at the landing line. Pressing down at the
  landing line outside that X range now takes the missed-approach branch
  and calls `lose_life` (death/respawn) without starting a landing, refilling
  fuel or completing the level. Updated `spec.md` §4/§7/§14/Appendix A,
  `README.md` and `TESTING.md` (acceptance criterion 20).
- **Why:** the vertical landing spot was already correct, but the ship
  could previously land anywhere along the bottom at row 176; the user
  asked for landings to succeed only over the base platform, with a life
  lost for attempts anywhere else on the horizontal axis.
- **Verification:** `make clean && make` clean; headless VICE monitor drove
  `input_state=DOWN` at Y=155: X=144/224/196 entered LANDING with fuel
  refilled to 100, while X=142/226/296/0 entered DEATH, lives 3→2, fuel
  unchanged at 60, and Y=153 did not trigger landing.
- **Commits:** (this change set)

---

## 2026-12-20 · starsystemrescue: shoreline swash washes in and out

- **What:** reworked the top ocean row in `tools/generate_background.py` into
  a phase-driven swash cycle (`SWASH = [0.05,0.32,0.72,1.0,0.94,0.70,0.40,
  0.16]`): waterline/foam lacy edge washes up onto the shore over phases
  0–3 and recedes over 4–7; land renders blue with a dark-grey wet shore
  band that grows as water pulls back and white foam remnants left on wet
  shore; leading foam has a solid edge plus lacy holes; trailing foam flecks
  remain on the water; deep water keeps rolling swells and adds sparse
  horizontal ripple dashes. Platform/lab waterline is clamped ≥ rel y 5.0
  for a clear land margin. Shore colour-RAM accent swaps white during active
  swash (`swash_local > 0.25`) and light blue in calm/receded phases.
  Regenerated `src/data/background.inc`/preview; updated `spec.md`
  §4/§14, `README.md`, `TESTING.md` and
  `FEATURES/multicolor-bitmap-background.md`.
- **Why:** the previous shoreline was a static wavy edge with waves sliding
  past; the user supplied a Pixel Beach Wave Loop GIF and asked for waves
  washing in and out from the shore like real pixel-art surf.
- **Verification:** `make clean && make` clean; quantized previews for
  phases 0–7 show the foam edge advancing to peak wash-in at phase 3 and
  receding to a dark wet shore band with foam remnants; headless VICE
  confirmed phase-0/7 bitmaps and attrs match generator tables, shore accent
  counts follow the swash rule (phases 0/7: 0 white / 20 light blue; phase
  3: 20 white / 0 light blue across the 20 shore cells), and light/phase
  timing unchanged.
- **Commits:** (this change set)

---

## 2026-12-20 · starsystemrescue: wavy coastline; platform set back from shore

- **What:** added `shore_line(x, ph)` to `tools/generate_background.py` and
  rebuilt the top ocean row as a land/shore strip: blue land fills down to a
  two-wave undulating shoreline with a dark-grey rocky edge; under the
  platform/lab x-range the waterline is clamped to at least 5.0 fat px from
  the band top, leaving a clear land margin beneath the platform deck and
  foundation. Row-4 shore cells now use palette black/blue/dark-grey/accent
  (screen attr `(BLUE<<4)|DARK_GREY`, accent from colour RAM swapped between
  white foam and light blue). Foam follows the wavy waterline and surf
  below; deep rows remain black/blue/cyan/light-blue. Regenerated
  `src/data/background.inc` and preview; updated `spec.md` §4/§14,
  `README.md`, `TESTING.md` and `FEATURES/multicolor-bitmap-background.md`.
- **Why:** the ocean met the land/platform in a harsh straight horizontal
  line and sat flush against the base/platform, looking ugly. The user asked
  for the base/platform to be a little away from the shore so the platform
  is clear and for the sea not to finish in a straight line.
- **Verification:** `make clean && make` clean; regenerated preview shows
  the wavy dark-grey shoreline with blue land and a clear platform/lab
  margin; headless VICE confirmed phase-7/phase-0 bitmap and screen attrs
  matched generator tables, shore accents included white and light-blue
  cells (phase 7: 4 white / 16 light blue across 20 shore cells), light
  nibbles 0/8/8, and phase tick still every 4 frames.
- **Commits:** (this change set)

---

## 2026-12-20 · starsystemrescue: 8-phase surf ocean with foam palette swaps

- **What:** replaced the 4-phase sideways-sliding ocean with an 8-phase surf
  loop in `tools/generate_background.py`: primary swells roll upward toward
  the shore (8-px vertical period, 1 fat px/phase) with undulating crests;
  breaking crests on the top ocean row become whitecap foam. Ocean cells are
  split into shore (row 22 outside the platform) and deep zones: shore cells
  use palette codes `00`=black, `01`=blue, `10`=cyan, `11`=accent, where
  per-phase ocean colour-RAM tables swap the accent between white (breaking
  foam) and light blue; deep rows stay black/blue/cyan/light-blue. Added
  per-phase 120-byte ocean screen/colour attribute tables and pointers,
  `copy_120`/`apply_ocean_attrs` in `background.asm`, and changed the phase
  tick to every 4 frames over 8 phases (`frame_ctr >> 2 & 7`). Expanded the
  `BGDATA` window to `$4000–$6FFF` (data ends `$67FD`) and updated
  `spec.md` §4/§12/§14, `README.md`, `TESTING.md` and
  `FEATURES/multicolor-bitmap-background.md`. Light blink/pulse sequences
  repeat the 4-step pattern across 8 phases to preserve timing.
- **Why:** the previous 4-phase ocean read as thin lines sliding sideways and
  was not visually pleasing; the user asked whether C64 colour-swapping
  tricks could make it look like waves hitting the shore. Cell attributes
  plus per-phase colour-RAM accents give readable upward surf and pulsing
  white foam without adding raster-split complexity.
- **Verification:** `make clean && make` clean; generated preview updated
  with whitecaps along the top ocean row; headless VICE monitor confirmed
  phase-7 and phase-0 960-byte ocean bitmaps matched generator output at
  `$3B80`, per-phase ocean screen/colour attrs matched tables (shore row
  accents included 11 white and 7 light-blue cells), `bg_phase` advanced on
  4-frame ticks through the 8-phase loop, phase-7 light nibbles were 0/8/8,
  and the worst phase-tick frame measured 10,513 cycles of the 19,656-cycle
  PAL frame (~9.1k headroom).
- **Commits:** (this change set)

---

## 2026-12-20 · starsystemrescue: aimed enemy fire (patrol and twin fighters)

- **What:** patrol ship and level-15+ double-fighter formations now fire
  only when directly above the player: enemy Y strictly above player Y
  and enemy shot-origin X within `ENEMY_AIM_TOL` (10 px) of `p_x`, so
  the downward shot would hit a stationary player. Added `check_aim_x`
  in `enemies.asm` and `ENEMY_AIM_TOL` in `zeropage.inc`; both firing
  paths hold a zero cooldown until aligned and the shared enemy-shot
  slot is free, then reset to 90 on firing. Replaced the patrol's old
  ±32 px vertical-band check and the formation's unconditional 90-frame
  timer fire. Updated `spec.md` §8/§9/§14/Appendix A, `README.md` and
  `TESTING.md`.
- **Why:** the patrol rarely fired near the player (only inside a
  ±32 px vertical band, ignoring X) and formations fired on a blind
  timer, so enemy fire was rarely a threat. The user wanted both to
  fire when directly above the player to make the danger meaningful.
- **Verification:** `make clean && make` clean; headless VICE monitor
  confirmed patrol and formation fire at |ΔX| ≤ 10 and above the
  player, do not fire at |ΔX| = 11 or when not above, leave their
  timer at 0 on a miss/slot-busy and fire on the next aligned frame,
  preserve level gates (formation level 15, singles do not fire), and
  decrement nonzero timers normally.
- **Commits:** (this change set)

---

## 2026-12-20 · starsystemrescue: ship bounded to playfield (no wrap)

- **What:** player horizontal movement now clamps to the playfield
  instead of wrapping: `player_move_right` clamps at `SHIP_X_MAX`
  (`296`, so the 24 px ship sprite stays fully on screen) and
  `player_move_left` clamps at X=0, matching how pods and the patrol
  ship are bounded. `SHIP_X_MAX` added to `zeropage.inc`; updated
  `spec.md` §2/§6/§14/Appendix A, `README.md` and `TESTING.md`.
- **Why:** the ship wrapped from left to right (and right to left); the
  user wants it bounded to the playing field exactly like *Seaquest*.
- **Verification:** `make clean && make` clean; headless VICE monitor
  at `state_update` confirmed left from X=0 stayed 0 (also 1→0, 2→0),
  right from X=296 stayed 296 (also 295→296, 294→296), and in-bounds
  moves still stepped by 2 (0→2 right, 296→294 left).
- **Commits:** (this change set)

---

## 2026-12-20 · starsystemrescue: multicolor bitmap coast backdrop

- **What:** implemented the planned rows 18–24 multicolor bitmap band:
  Mount Ávila twin peaks with left-peak tower/antenna, modernist research
  lab on the right (white/grey frame, dark blue-purple walls, cyan/blue
  glass, glowing yellow/orange arch window, mast with blinking red
  beacon), pier-less landing platform with deck at pixel 176 (top of row
  22), and a 4-phase animated ocean (rows 22–24). Added
  `tools/generate_background.py` → `src/data/background.inc` and
  `src/background.asm`: raster IRQ split toggling BMM+MCM (`$D011` bit 5
  and `$D016` bit 4) for lines 195–250, direct IRQ vector in RAM under
  KERNAL (`$01=$35`), charset relocated `$3000 → $2800` (`$D018=$1A`),
  BITMAP segment at `$3680–$3F3F` and BGDATA tables at `$4000–$5149`.
  Ocean copies are spread over three frames (one 320-byte character row
  per frame) and lab lights animate via colour-RAM nibbles. Removed the
  old `draw_earth`/earth glyphs and trimmed the starfield to rows 2–17.
  Updated `spec.md` §4/§12/§13/§14/Appendix A, `README.md`, `TESTING.md`
  and `FEATURES/multicolor-bitmap-background.md`.
- **Why:** replaced the rejected glyph-tile backdrop with the planned
  multicolor bitmap La Guaira coast scene; VICE verification also showed
  multicolor bitmap needs both BMM and MCM bits and that C64 bitmap data
  is cell-major, so the generator and split were built accordingly.
- **Verification:** `make clean && make` clean; VICE `-VICIIfilter 0
  -exitscreenshot` captures of intro/title/play/game-over show the band
  with text/HUD/stars intact; monitor confirmed split IRQs at raster
  lines 194/251, all four 960-byte ocean phases copied byte-for-byte to
  `$3B80`, beacon/window colour RAM sequences (2/2/0/0 and 7/1/7/8),
  ship/platform alignment at Y=155, left-edge collision regression
  (−24 no hit, −10 hit), and worst PLAY update 6,891 cycles of the
  19,656-cycle PAL frame (~12.7k headroom).
- **Commits:** (this change set)

---

## 2026-12-20 · starsystemrescue: left-edge fighter/patrol collision fix

- **What:** all collision-box X coordinates are now shifted by
  `COLLISION_X_OFFSET` (`+24`, matching the VIC-II sprite origin):
  player, player shot, pods, enemy shot, patrol, and both single and
  formation fighter boxes. `check_patrol_hit` now skips only a patrol
  ship fully off the right edge (`x >= 320`), not negative left-entry
  positions. Updated `README.md` and `TESTING.md`.
- **Why:** fighters and the patrol ship spawn at `x=-24` and enter from
  the left; their boxes used two's-complement negative 16-bit values,
  which the unsigned `check_boxes` comparisons treated as huge or wrapped
  values. As a result, partially visible left-edge fighters and patrols
  could overlap the player sprite without colliding (the pointer-offset
  regression that previously corrupted shot/patrol pointer writes is
  already fixed and re-verified in the current build).
- **Verification:** `make clean && make` clean; headless VICE monitor
  confirmed a single fighter and formation at `x=-10` kill the player at
  `x=0` while fully off-screen sprites (`x=-24`, `x=-25`, formation
  `x=-23`) do not, patrol collides at `x=-10` and not `x=-24`, and
  normal center/formation-right-half/right-edge collisions still work.
- **Commits:** (this change set)

---

## 2026-12-19 · starsystemrescue: extra life every 25,000 points

- **What:** extra-life threshold changed from every 10,000 to every
  25,000 points. Threshold is now tracked as a three-byte packed-BCD
  value `extra_lo`/`extra_mid`/`extra_hi` (starts `$00,$50,$02` =
  25,000) and incremented by 25,000 in decimal mode, comparing all
  three score bytes. Updated `spec.md` §10/§14/Appendix A, `README.md`
  and `TESTING.md`.
- **Why:** the user found 10,000 too easy (70–80k scores with a poor
  joystick); 25,000 keeps the Seaquest-style threshold shape but makes
  extra lives meaningful.
- **Verification:** `make clean && make` clean; headless VICE monitor
  confirmed awards at 25,000, 50,000 and 100,000 BCD-boundary crossings
  with thresholds advancing to 50,000, 75,000 and 125,000, lives cap
  preserving lives at 5 while still advancing the threshold.
- **Commits:** (this change set)

---

## 2026-12-19 · starsystemrescue: formations from level 10; formation fire from level 15

- **What:** double-fighter formation spawn chance lowered from level 20
  to level 10; added `fx_fire_tmr` per fighter slot and at level 15+
  formations fire one downward enemy shot from their centre when the
  90-frame timer expires (using the shared enemy-shot slot, skipped if
  occupied). Updated `spec.md` §5/§8/§9/§14, `README.md` and
  `TESTING.md`; moved a too-far branch in `update_fighters` to the
  trampoline pattern.
- **Why:** the user wanted side-by-side fighters earlier and downward
  fire as an additional level-15 escalation.
- **Verification:** `make clean && make` clean; headless VICE monitor
  confirmed level 9 spawns single while level 10 spawns formations on
  the matching RNG roll, level 14 formations do not fire, level 15
  formations fire from the centre and reset the timer to 90, and an
  occupied enemy-shot slot skips the shot without overwriting it.
- **Commits:** (this change set)

---

## 2026-12-19 · starsystemrescue: fix fighter pointer offset clobbering player shot

- **What:** formation pointer writes now target `$07FB,X` (sprite 3/4
  pointers `$07FB`/`$07FC`) instead of `$07F9,X`, which was sprite 1
  (player shot) / sprite 2 (patrol). Updated `TESTING.md` row 17.
- **Why:** spawning a fighter overwrote the player-shot pointer with
  `$83`/`$88`, making shots render as fighters and also corrupting the
  patrol pointer for fighter slot 1.
- **Verification:** rebuild clean; headless VICE showed formation spawn
  writes fighter pointer `$07FB=$88` while shot pointer `$07F9` stays
  `$81` and patrol `$07FA` stays `$82`.
- **Commits:** (this change set)

---

## 2026-12-19 · starsystemrescue: level-20 double-fighter formations

- **What:** from level 20 onward, 1-in-4 fighter spawns use a new
  double-fighter formation sprite (two small fighters side-by-side in
  one 24×21 hardware sprite, extra art block `$88` at `$2200`), with
  two 10×10 collision boxes per fighter slot. Touching either half
  kills the player; a shot hitting either half destroys the formation
  and awards `2 × fighter_points`. Added `fx_double`, `check_fighter_hit`,
  spawn-time formation roll/pointer switch, double score in
  `add_fighter_score`, and moved DATA start to `$2240`; updated
  `spec.md` §5/§8/§9/§12/§14, `README.md`, `TESTING.md`.
- **Why:** the difficulty curve plateaued at level 20; paired fighters
  (the Seaquest-style cheap alternative to sprite multiplexing) make
  late levels harder to dodge while staying within the 8-hardware-sprite
  budget.
- **Verification:** `make clean && make` clean; headless VICE monitor
  confirmed level 20/seed 1 spawns a formation (`fx_double=1`, pointer
  `$88`), non-matching seed and level 19 spawn singles (`$83`), a shot
  on the right half awards 180 BCD (`$80,$01,$00`), and player overlap
  costs a life.
- **Commits:** (this change set)

---

## 2026-12-19 · starsystemrescue: cargo bar full colour — green → yellow

- **What:** the full-cargo bar colour changed from green (`5`) to
  yellow (`7`) in `render_cargo`; `spec.md`, `README.md` and
  `TESTING.md` now describe the yellow state.
- **Why:** the user preferred yellow over the initial green choice.
- **Verification:** `make clean && make` clean; headless VICE monitor
  read colour RAM at row 1 cols 32–37 as `07×6` at `cargo=6`, and
  `01×6` at `cargo=5` and `cargo=0`.
- **Commits:** (this change set)

---

## 2026-12-19 · starsystemrescue: cargo bar turns green when full

- **What:** `render_cargo` now writes colour RAM for the six cargo cells:
  green (`5`) when `cargo == CARGO_MAX`, white (`1`) otherwise. Updated
  `spec.md` §4/§14, `README.md` and `TESTING.md`.
- **Why:** a full cargo bar looked no different in colour from a
  partially filled one; green makes the ready-to-land state obvious at
  a glance alongside the cargo-full sound cue.
- **Verification:** `make clean && make` clean; headless VICE monitor
  read colour RAM at row 1 cols 32–37 as `05×6` at `cargo=6`, and
  `01×6` at `cargo=5` and `cargo=0`.
- **Commits:** (this change set)

---

## 2026-12-19 · starsystemrescue: urgent low-fuel alarm

- **What:** `sfx_fuel_tbl` is now a four-note alternating 1200/800 Hz
  pulse klaxon (~16 frames) instead of a single 1 kHz beep, still on
  voice 2 every 50 frames at fuel ≤ 20. Updated `spec.md` §7/§11/§14,
  `README.md` and `TESTING.md`.
- **Why:** the single beep did not convey the urgency of the Seaquest
  low-oxygen alarm; the alternating two-tone klaxon reads as an alarm.
- **Verification:** `make clean && make` clean; headless VICE monitor
  showed `fuel=20, fuel_warn_tmr=1` triggering voice 2 `$D407=$D2/$4F`
  (1200 Hz) then `$37/$35` (800 Hz), ctrl `$41`.
- **Commits:** (this change set)

---

## 2026-12-19 · starsystemrescue: two-colour fuel gauge

- **What:** the 20-cell HUD fuel bar is now split into a red low-fuel
  zone on the left (4 cells = 0–20 fuel) and green on the right (16
  cells); `render_fuel` writes matching colour RAM entries. Updated
  `spec.md` §4/§14, `README.md` and `TESTING.md`.
- **Why:** a single-colour bar gave no visual read of the low-fuel
  reserve until the ≤20 flash; the red left section makes the warning
  zone legible at a glance.
- **Verification:** `make clean && make` clean; headless VICE monitor
  showed `fuel=60` → 12 filled cells with colour RAM `02×4` then `05`,
  `fuel=20` → 4 red cells, `fuel=15` → 3 red cells.
- **Commits:** (this change set)

---

## 2026-12-19 · starsystemrescue: cargo-full sound cue

- **What:** collecting the sixth pod now plays a dedicated three-note
  high rising cue (`sfx_cargofull_tbl`, C6–E6–G6 pulse on voice 1)
  instead of the ordinary two-tone pickup blip.
  `games/starsystemrescue/spec.md` §7/§11/§14, `src/sound.asm`,
  `src/player.asm`, `README.md` and `TESTING.md` updated together.
- **Why:** when the cargo bar filled there was no clear audio signal
  that it was time to return to La Guaira; the player could keep
  collecting (ignored at 6) without noticing the load was complete.
- **Verification:** `make clean && make` clean; headless VICE monitor
  test showed cargo 5→6 triggers `sfx_cargofull_tbl` (voice 1 ctrl
  `$41`, first note C6 `$9C/$45`) while cargo 4→5 still triggers
  `sfx_pickup_tbl` (C5 `$CE/$22`).
- **Commits:** (this change set)

---

## 2026-10-01 · c64devkit: binary freeze guard — RELEASE.sha256 + check-release

- **What:** `games/dodge/RELEASE.sha256` pins the blessed PRG (the
  binary under play-test / shipped — currently `22cb97f8…`, the
  joystick-only menu-fix build); `games/dodge/tools/check-release.sh`
  compares any PRG against it (PASS / DRIFT, exit code); AGENTS.md
  gains a "Build freeze" rule: manual, marketing, screenshot-capture,
  and comment/spec-prose work must NEVER trigger `c64devk build`; doc
  captures run against the blessed build; intended binary changes
  update RELEASE.sha256 in the same commit.
- **Why:** while rewriting the manual, an agent rebuilt the game twice
  although the edits (comments, marketing prose) could not affect the
  binary — pointless churn that invalidated play-test assumptions and
  briefly shipped a bogus manual screenshot (a capture artifact the
  freeze would have caught earlier).  The guard makes silent binary
  drift a process bug: visible via DRIFT, acknowledged via the hash
  update, and prevented by instruction.
- **Verification:** check-release PASS on the on-disk build
  (matches the blessed hash); DRIFT + exit 1 verified against a
  deliberately modified copy.
- **Commits:** (this change set)

---

## 2026-09-30 · dodge: joystick-only input — TheC64 classic-mode fix

- **What:** removed every keyboard matrix scan from `games/dodge`
  (input routine renamed `keyboard_read` → `input_read`, WASD movement
  deleted; SPACE/M/F1/digit probes and both keyboard release-gate arms
  removed; powerup, splash start, menu confirm and game-over restart
  are fire-only).  The loader opens with a hold-DOWN gesture (45
  frames) on the splash and backs out with hold-LEFT; loader footer and
  splash hint strings updated.  **TheC64 classic-mode port rule
  (hardware-verified, fw 1.6.1, community-documented): the joystick
  port is decided by the LAUNCH DEVICE** — keyboard (B key) launch
  assigns Port 1, joystick FIRE launch assigns Port 2; carousel always
  Port 2.  A port-2-only build therefore shows a dead stick in
  keyboard-launched classic sessions (observed), which with the
  original "down is up" phantoms pins the whole mechanism: port-1
  stick lines grounded the keyboard rows the old build scanned.
  Resolution: launch with FIRE — documented in behaviors.yaml System 3,
  DESIGN.md, instructions.md, manual.html; a PORTTEST probe PRG
  (live $DC00/$DC01 display) was built to confirm the rule on the
  console.  Follow-up fix: menu_prev now tracks menu_raw every frame —
  entering the loader while holding DOWN latched "DOWN held" into the
  edge-detection reference permanently, deadening the stick in the
  level-select menu.  Marketing copy rewritten for the new
  input (instructions.md + manual.html + PDF rebuild, image_assets.md
  briefs): joystick-only tables, hold-DOWN Mission Select, hold-LEFT
  back-out; the delivered control-diagram art still shows WASD/SPACE
  and is flagged for redraw (marketing/ is gitignored — local only).
  Spec-first: behaviors.yaml System 3/14/
  15/17 + state table rewritten, DESIGN.md / ASSEMBLY.md /
  SPRITE_SPECS.md / game.yaml / tests.yaml comments synced.  PRG
  rebuilt (13462 B, unchanged size, stub `10 SYS2061`, load $0801);
  D64 repacked (DODGE, 53 blocks, t17/s0 chain, `c1541 -validate`
  clean) and copied to the CJM folder as `LastGalaxy.d64`.
- **Why:** TheC64 classic mode (fw 1.6.1) injects the controller into
  port 1 as well as port 2; port-1 stick lines share CIA1 port B with
  the keyboard rows, so the game's column-driven keyboard scans read
  phantom keys — held stick DOWN grounded PB1 and the W scan (PA1/PB1)
  read it as "up" ("down is up").  Carousel mode worked because the
  CJM pins the stick to port 2; VICE worked because it injects only
  the configured port.  With no keyboard scan left, port-1 grounding
  cannot reach gameplay input; PC VICE port-1-only injection (the
  repro setup) can no longer affect the game by construction (zero
  `LDA $DC01` sites in the binary).
- **Verification:** `c64devk check` PASS; live VICE suite 24/36 twice
  — both runs fail only the known flaky frame-sync class (see
  tests.yaml header), input-critical tests (splash start, movement
  bounds, collision, loader plumbing, HUD) green in both; `c1541
  -read` of the D64 byte-identical to `dodge.prg`; PRG grep: no `LDA
  $DC01` remains.  VICE disk-autostart is broken in this environment
  for ALL images (control `crash.d64` also hangs at "SEARCHING FOR *")
  — real-hardware boot is the remaining acceptance step.
- **Commits:** (this change set)

---

## 2026-09-18 · thec64: `c64devk geos` — GEOS 2.0 kit for TheC64

- **What:** `geos` subcommand composing the flags/CJM tools for a
  GEOS folder: computes one uniform flag suffix
  (`M6 TP R5 P1 AD` by default) applied to every disk (preview /
  `--rename` / `--copy`), or writes `thec64-default.cjm` via `--cjm`
  (`X:64,pal,accuratedisk,reu512` + `J:1M:`); `--reu 512|2048|16m|none`,
  `--video pal|ntsc`, `--no-mouse` (J1 route for fw < 1.6.1), and
  `--vice` sanity boot (persistent `geos.reu` image, framework ROM
  dir as VICE cwd). `geos` CJM preset now includes `accuratedisk`.
  Docs/skill GEOS examples updated: AD is required (TURBOBOOT breaks
  on fast-disk mode) and every disk of a set must carry the identical
  suffix (disk swap reconfigures the machine from the inserted disk's
  flags).
- **Why:** community-verified GEOS-on-TheC64 requirements (uniform
  `_J1AD`-style suffixes, accurate disk, fw ≥ 1.5.2 for REU, ≥ 1.6.1
  for the 1351 mouse) were not encoded anywhere; hand-maintaining
  suffixes across a multi-disk set is exactly the error the flags
  validation exists to prevent.
- **Verification:** live VICE boot of GEOS 64 v2.0 (zimmers
  geos20_d64.zip, uniform suffix) with 512 kB REU attached —
  autostart attached the image, GEOS kernal signature ("BERKELEY",
  $EEAC) found in memory via remote monitor. 87/87 pytest.
- **Commits:** (this change set)

---

## 2026-09-18 · framework: TheC64 kit — `c64devk flags` + `c64devk cjm`

- **What:** new TheC64 customization kit implementing both official
  THEC64/THEVIC20 media-customization formats (fw v1.6.1 manual, ch. 8)
  in a shared spec core (`c64devk/thec64.py`).  `c64devk flags` parses,
  merges, validates and applies two-character filename flags
  (M6/MV, TN/TP, J1/J2, JA, P1/P2, AD/RO/CD, FH, B0–B5, R5/R2/RM,
  NI/NS) — preview by default, with `--rename`, `--copy DIR`,
  `--strip` and `--explain` modes; validation rejects conflicting or
  model/extension-gated flags with manual-derived messages and warns
  when a same-basename CJM would trump the flags.  `c64devk cjm`
  generates CJM sidecar files from presets (`joystick`, `wasd`,
  `two-stick`, `geos`) or explicit options (model, video, REU, X
  options, 15-position `J:` button maps with key-ID validation, mouse
  markers, `V:` ranges) and writes exact-basename `.cjm` files or
  `thec64-default.cjm`.  Docs: `docs/thec64-flags.md` +
  `docs/thec64-cjm.md` (full tables, precedence rules, flags-vs-CJM
  decision guide, GEOS 2.0 worked example).  New **thec64** skill
  (`skills/thec64/SKILL.md`, installed via the updated
  `bin/install-skill`, which now links both skills); c64devk skill
  cross-references it.  Tests: `tests/test_thec64.py` (44 cases:
  flag parsing/validation/round-trips, CJM generation/validation,
  CLI integration incl. rename/copy/strip on tmp_path fixtures).
- **Why:** deploying c64devk-built programs (and other media) to real
  TheC64 hardware needs per-file configuration — REU, video, joystick
  remapping — and both official mechanisms are error-prone by hand
  (exact-basename CJM matching, 15-position button order, lowercase X
  values, flag conflicts, CJM-trumps-flags precedence).  Tools make it
  deterministic and validated; the skill lets agents drive them.
- **Verification:** `python3 -m pytest tests/` — 87 passed (44 new);
  smoke-tested GEOS preset CJM generation, flag preview/rename/explain
  against the v1.6.1 manual's examples.
- **Commits:** (this change set)

---

## 2026-08-30 · asteroid spin: rocks tumble on a 3-frame rotation cycle

- **What:** every asteroid rotates while it flies.  Two new frames
  (`rock1.spr` +20°, `rock2.spr` −20°, generated by the new
  `games/dodge/tools/rock_spin.py`) are emitted into the two free
  sprite slots at $3880/$38C0 (pointers $E2/$E3) — immediately before
  the sound presets at $3900, with a build guard that errors on
  overlap.  At the tail of `ast_update` a 10-frame cadence advances
  `ast_spin` (mod 3), and a small per-slot loop writes
  `rock_ptrs[(ast_spin + slot) mod 3]` to $07FA–$07FC, so multiple
  rocks tumble out of phase.  `restart()` resets the two new vars.
  Docs synced: behaviors.yaml (System 10 "Rock rotation" + variable
  table), sprites.yaml memory map, ASSEMBLY.md.
- **Why:** a motionless rock read as a static hazard; the tumbling
  silhouette (approved via GIF preview at the 200 ms cadence) reads
  as tumbling mass and telegraphs "moving object" at a glance.
- **Verification:** live monitor tape — phase cycles 0→1→2 with
  10-frame holds; all three pointers match `rock_ptrs[(spin+slot)%3]`
  across frames; frames byte-verified at $3880/$38C0 in the PRG.
  The live test suite's remaining failures are pre-existing harness
  flakiness (identical failure set reproduced on the pre-change
  build from a clean environment).
- **Commits:** (this change set)

---

## 2026-08-29 · framework: `c64devk audio` — ears for agent-driven sound work

- **What:** new `audio` subcommand (c64devk/audio_diag.py) — launches
  VICE with `-sound` (ALSA), drives a scripted monitor scenario
  (`--scene still|moving` — a monitor-driven kill with optional engine
  rumble), records the real PCM output via `arecord`, and prints a
  per-window spectrogram fingerprint (RMS / peak / centroid / tonality)
  so two sound states can be compared objectively.  `launch_headless`
  gained a `sound=` flag (default off — the silent test harness is
  unchanged).  Requirements are checked and degrade gracefully
  (arecord, numpy).
- **Why:** headless agents cannot hear; the dodge death-sound bugs were
  only root-caused once the real audio was captured and spectrogrammed
  ("alarm" vs "explosion" became measurable).  `shot` already gave
  eyes; this gives ears.
- **Docs:** README "Agent verification" section — models should be
  VISION-CAPABLE so `c64devk shot` images can be seen; SKILL.md notes
  both senses.
- **Commits:** (this change set)

---

## 2026-08-29 · level-up jingle: proof-first fix for the "missing" sound

- **Proof (audio capture + SID register tape, before touching the
  game):** the level-up sound existed — a two-note triangle ding
  (E-5 → A-5, 6 frames/note, decay-only) — but was effectively
  inaudible: ~0.15 s at rms ~20–50 versus the death boom's 200–800,
  and its opening note could be clipped by a radar-boop sfx_dur tail
  (voice 1 is shared; the boop's gate-off killed the chime's start).
  A `levelup` scene was added to `c64devk audio` to prove it.
- **What:** `sfx_coin` is now a 4-note ascending sparkle
  ($0500/$0800/$0B00/$0F00 ≈ 1.4k → 4.1k Hz, 6 frames per note),
  with per-tick CTRL_1 re-assertion (an expiring sfx_dur can't cut
  it) and sfx_dur cleared at start.  Final note rings (sustain 6,
  12-frame gate-off).  Verified post-fix by register tape
  (kind=1 → note hi-bytes 05/08/0B/0F, one per 6 frames, CTRL_1=$11
  every frame through the transition) and by audio capture
  (ascending note components in the tone bands).
- **Commits:** (this change set)

---

## 2026-08-29 · death boom: one sound for moving and still (off the engine's voice)

- **What:** after the sweep-down fix the user reported the STILL death
  sounding much cooler than the MOVING death — same boom code, different
  percept.  The coupon: the boom was still wired to voice 2, the very
  voice the engine (thrust rumble) owns — a moving death hands the
  voice from noise-rumble to pulse in one frame (zipper/click and a
  masked onset), which never happens when still.  The boom now uses
  voices 1+3 only: `death_boom` sets the pulse thump on voice 1
  (PW $0800, hi $13, same downward sweep in `boom_tick` with a
  per-frame gate re-assert — sfx_gate_off manages voice 1 too), gates
  the engine off (`CTRL_2 = $80`) without touching its registers, and
  `.bt_off` clears voices 1+3.  The engine's release nibble is now 10
  ($8A) so its gate-off fades ~0.2 s instead of clicking.
- **Why:** one death sound, identical by construction: there is no
  longer a waveform handoff on the engine's voice, and the engine's
  cut is a smooth fade in both cases.
- **Verified:** audio capture + spectrogram of both cases — same boom
  signature (broadband crack + low descending thump at 86–345 Hz), no
  rising siren, no engine click.
- **Commits:** (this change set)

---

## 2026-08-29 · death boom: voice-2 sweep down (alarm → explosion)

- **Bug:** dying while standing still produced a loud rising ALARM;
  moving deaths sounded like a small explosion.  Real root cause (found
  by capturing VICE's audio output and spectrogram-matching): the death
  boom's voice-2 pulse swept UP ($04 → $40 ≈ 240 Hz → 2 kHz) — a rising
  siren by construction.  The noise crack fades over the boom's last 24
  frames, so a silent screen was left ringing with the pure rising
  pulse tail.  Static players (no engine rumble masking the hang) heard
  the siren loud; the code comment even documented the intended
  direction as a DROP.
- **What:** `boom_tick` now sweeps voice 2 DOWN, $13 → $04 (~300 Hz →
  ~60 Hz — an explosion thud; new `bo_tmp` scratch so the sweep does not
  clobber `sfx_tmp` owned by the multi-frame presets); `death_boom`
  starts it at $13.  Verified by audio capture + spectrogram: post-fix
  both death types show a broadband crack + low descending thump, no
  rising element.  The earlier arp-related guards remain as hardening.
- **Commits:** (this change set)

---

## 2026-08-29 · powerup arp no longer plays on death (static-death alarm fix)

- **Bug:** dying while standing still played the powerup arpeggio ("loud
  alarm") instead of the death boom alone; moving deaths played only the
  boom.  The charge (earned at level 3+) was kept through death, and the
  `pwr_key` fire-edge latch survived the 150-frame dying window: a press
  held/released around the hit read as a fresh released→pressed edge on
  the death or respawn frame, so `pwr_check` consumed the charge and
  played `sfx_powerup` over the boom.
- **What:** two guards in the powerup path — (1) `pwr_check` moved to
  run AFTER the collision checks in `do_play` with a `state == PLAYING`
  early exit, so a hit frame can never trigger it; (2) the `do_die`
  respawn path edge-resyncs `pwr_key` to the physical fire state, so a
  press held through dying never debounces into an edge at respawn.
  Deliberate release-then-press still spends the charge.  Verified live
  via monitor tape: death frame and respawn both show `sfx_kind = 0`
  and voice 1 idle; boom unchanged (SID timeline identical — no edits
  to `death_boom`/`boom_tick`).
- **Commits:** (this change set)

---

## 2026-08-28 · game over: press-release gate before splash return

- **Bug:** pressing fire/SPACE at the game-over screen booted a fresh
  level-1 game instead of showing the title.  The press that ends the
  game-over screen is still held 2–5 frames, and the splash's own
  fire/SPACE start trigger re-checked it on its first frame → ds_start
  → do_init → playing (the splash existed for less than one frame).
- **What:** `ov_wait` now enters a RELEASE GATE after first detecting a
  press: it polls `$DC01`/`$DC00` (still ticking `sound_tick`) until
  BOTH SPACE and port-2 fire read released, and only then runs
  `ov_restart` (restart + state=SPLASH + splash_done=0).  Classic
  arcade debounce; no new variables.
- **Why:** fixes the reported regression — fire at "press fire" now
  lands on the title screen.
- **Commits:** (this change set)

---

## 2026-08-28 · game over: prompt shortened to "press fire"

- **What:** the game-over prompt reads just "press fire" (10 chars,
  centred at row 13 col 15, lt.grey) instead of "press fire to play
  again" (row 13 col 8).  String, column, test addresses
  (`$0617`/`$da17`) and spec docs synced.
- **Why:** shorter, cleaner line under the title; the screen reader
  doesn't need the words "to play again" — the game-over flow already
  says what happens.
- **Commits:** (this change set)

---

## 2026-08-28 · game over: full screen + splash return

- **What:** the game-over screen now renders "game over" (white, row 12
  col 16) plus a centred "press fire to play again" prompt (lt.grey
  row 13 col 8), keeps the HUD live for the final score (behaviors_update
  already ran every frame — verified + tested), and fire/SPACE returns
  to the SPLASH screen instead of jumping straight into a new game.
  `ov_restart` now calls `restart()` (full state reset) then sets
  `state = GAME_SPLASH` and `splash_done = 0` so the splash block
  re-renders the title; the splash's own fire path starts the fresh
  level-1 game via do_init.  `restart()` also clears `start_level` so a
  stale loader pick (e.g. level 3) doesn't leak into the next play.
- **Why:** deaths now end with a proper payoff — see the run you beat,
  read the prompt, go back to the title like the arcade loop the game
  started on.
- **Commits:** (this change set)

---

## 2026-08-28 · asteroids: no radar marker on level 1

- **Bug:** the radar crosshair appeared on level 1 even though no rocks
  exist there.  Root cause: `ast_update`'s post-spawn pre-roll ran
  whenever `ast_warn_dir == 255 && ast_pdly == 0` — which is always
  true on a level-1 fresh start, since `ast_spawn` is a no-op below
  level 2.  The warning was rolled every spawn-timer cycle and the
  marker just sat at a cell warning for a rock that could never exist.
- **What:** the post-spawn pre-roll in `ast_update` is now gated on
  `level >= 2` (single point fix — `ast_preview` itself stays
  ungated; its other two call sites, `level_update` and the linger
  expiry, cannot fire on level 1).  `no_asteroids_at_level_1`
  extended with `ast_warn_dir == 255` and radar sprite parked at
  `$d00a/$d00b = 0/250`; specs (behaviors.yaml, ASSEMBLY.md,
  DESIGN.md) documented the level-1 no-warning rule.
- **Why:** a warning for nothing undercuts the game's honest telegraphs
  and reads as a bug.
- **Commits:** (this change set)

---

## 2026-08-28 · asteroids: top rock spawns behind the radar marker (Y=50)

- **What:** top-edge asteroids now materialise at sprite-Y **50**, 10 px
  behind the Y=60 marker cell, and slide down through the crosshair.
  Both spawn paths changed: `ast_spawn`'s pre-rolled path subtracts 10
  from `ast_warn_y` when `ast_warn_dir == 1`, and the random-pick path
  uses Y=50 outright.  `ast_preview` still rolls the marker at Y=60 —
  it is now the crossing cell.  Specs (behaviors.yaml, DESIGN.md,
  ASSEMBLY.md) and the `top_spawn_enters_at_top_border` test synced.
- **Why:** the rock popped in ON the marker (dodging past the glance
  warning — visually it appeared in front of, or exactly at, the
  crosshair).  Spawning behind the marker keeps the warning cell clear
  so the arrival always reads as the warned rock crossing the border.
- **Commits:** (this change set)

---

## 2026-08-28 · asteroids: entry cells realigned (top 60, bottom 228, right X=224)

- **What:** the asteroid top entry (marker + rock spawn) moved from
  sprite-Y 62 to **60** — row 1 (58-66) on the corrected sprite-Y map,
  flush edge-to-edge with the HUD row; the bottom entry moved from 234
  to **228** — row 22 (226-234), 6 px above its old baseline so it
  clears the bottom text-row edge; the right entry moved from X=230 to
  **224** — 6 px left of the DMZ threshold.  Both paths (`ast_spawn` and
  `ast_preview`) changed together so marker and rock still share one
  exact cell; tests/docs synced.
- **Why:** the markers rendered off the natural grid cells the player
  perceives — top sat 2 px low against the HUD, bottom 4 px low against
  the last text row.  Alignment fix, no behaviour change.
- **Commits:** (this change set)

---

## 2026-08-28 · asteroids: one rock per marker (warning consumption fix)

- **Bug:** from the first level with asteroids onwards, several rocks
  left from a single radar marker on every level.  Root cause: the
  marker-linger change (3a25a78) stopped `ast_spawn` from clearing the
  pre-rolled warning and moved the re-pre-roll into the spawn path —
  but `ast_pdly` ticked **once per spawn** instead of once per frame,
  and the pre-rolled cell was never marked used.  Result: up to 8
  spawns reused the same `ast_warn_x/y` + `ast_next_vx/vy`, so rocks
  (and at L4+ whole clusters) poured out of one cell at 24–40-frame
  intervals.
- **Fix (`routines/game_logic.acme`):** the warning is now CONSUMED at
  spawn (`ast_warn_dir = 255` + `ast_pdly = 8` claim); `ast_update`
  decrements the linger **per frame** and re-pre-rolls the next
  warning when it expires; `radar_do` keeps the crosshair on the
  consumed cell while the rock crosses it (linger-aware visibility);
  `restart()` and the level transition reset `ast_pdly` with the warn
  state.  Every pre-roll feeds exactly one spawn.
- **Spec/tests synced:** `spec/behaviors.yaml` (variable entry +
  spawn/preview/radar docs), `spec/tests.yaml` (3 new regression
  tests: consumption, no-reuse across spawns, per-frame linger tick),
  `ASSEMBLY.md` (layout + asteroid system docs).
- **Commits:** (this change set)

---

- **Sprite-Y map corrected (the actual root cause of every round's
  complaints):** the C64 text window spans sprite-Y **50..250** when
  rows are 8 px — row 0 = 50-58 … row 24 = 242-250.  All previous
  coordinates (0/16/21/24/110/176/190/210…) were computed against a
  0-based field, so top markers/rocks rendered above the top border and
  bottoms showed up 1/4–1/3 of a screen high on real hardware: the
  "above the border" & "spawns far up" reports were literally correct.
  Entries now: TOP Y=62 (row 1, below the HUD), BOTTOM Y=234 (row 23),
  sides X=24/230 × Y 62-226, marker = exact warn cell.
- **No-marker regression fixed:** the marker-linger ast_pdly countdown
  skipped the preview entirely when nothing had claimed a warning yet
  (fresh start at level ≥2 via the loader: warn_dir=255 forever → no
  markers at all).  `beq .pd_d` now falls through to jsr ast_preview
  when ast_pdly==0, so the pre-roll always happens.
- **Verified visually** (X11 captures of real level-5 play): crosshair
  rendering one row below the HUD, rocks spawning there and descending.
- **Commits:** (this change set)

---
## 2026-08-26 · radar/entries: in-field cells, marker linger, edge-class fix

- **Edge classification by angle GROUP** (0-7 bottom, 8-15 top, 16-23
  right, 24-31 left) in both ast_preview and ast_spawn — the old sign
  tests sent down-left top angles to the right branch (markers/rocks in
  the DMZ) and horizontal angles with dy≠0 to top/bottom.  Byte-verified
  in the built PRG (spawn $1853 / preview $19CC ladders).
- **Entry cells moved INSIDE the visible playfield** — top Y=24
  (row 3), bottom Y=176 (row 22), right X=230, left X=24 — previous
  values (top 16/0, bottom 210) sat at the border line and rendered
  differently depending on the window's border crop, reading as "above
  the border" / "far off the edge" on some setups.  Never any border
  dependence now.
- **Marker linger**: when a rock spawns, its warning stays displayed on
  the arrival cell for ~8 frames (ast_pdly) while the rock crosses it,
  then the next warning pre-rolls — the marker no longer teleports to
  the next edge at the exact spawn frame.
- **Tests**: all four marker/spawn tests pinned to the new cells
  ((100,24) / (120,176) markers; spawns 27/174 after first move).
- **Verified live**: captures show the top marker at row ~3 and the rock
  descending exactly from it; level-5 cycles running.
- **Commits:** (this change set)

---
## 2026-08-26 · asteroid edge classification fixed (root cause, finally)

- **What:** Edges are now classified by the ANGLE GROUP INDEX, not sign
  tests.  The 32-entry ast_angles table is grouped 0-7 bottom, 8-15
  top, 16-23 right, 24-31 left — but the old classifier routed
  diagonals by dy/dx signs, so a down-left TOP-angle (dx=-1/-2, e.g.
  the (255,2)/(254,2) entries) fell into the RIGHT-edge branch:
  warning+spawn landed at X=230 in the DMZ while the rock flew
  down-left, top warnings went missing for those picks, and several
  horizontal-group angles with dy≠0 misrouted to top/bottom.  This is
  the source of the recurring "markers in the DMZ / wrong edges /
  shifted" complaints across all previous coordinate tuning — the
  coordinates were fine once grouped correctly.
- **Fix:** ast_preview and ast_spawn both classify by group index
  (TXA/LSR + CMP #8/#16/#24) — one rule everywhere.  Byte-verified in
  the assembled PRG ($1853 spawn, $19CC preview): ladders + the exact
  entry constants (dir 0/210, 1/16, 2/230, 3/24).
- **Also re-confirmed:** marker = exact warn cell for all edges; entry
  points fully visible (top 16, bottom 210, right 230, left 24);
  despawn direction guard in the binary; sound presets anchored post
  sprite data.
- **Tests:** existing poke-driven marker/spawn tests pass; live level-5
  observation shows right-edge warning+rock at the same cell.
- **Commits:** (this change set)

---
## 2026-08-26 · radar marker = exact entry point; top rocks enter at the border

- **What:** Asteroid entry points now match the radar warning exactly.
  Top rocks spawn flush with the top border (Y=110 → Y=0, entering
  downward right under the HUD row) instead of popping in at mid-field;
  side entries clamp to the visible band (Y 50-190, was 50-229 — rocks
  could previously enter below the screen and stay invisible); and
  radar_do positions the marker at the rock's ENTRY POINT on the
  visible screen: (warn_x, warn_y) clamped into the band Y=10..190 —
  below the HUD row, above the bottom overflow.  The raw spawn coords
  sit at/behind the edges by design (top Y=0 arrives over the HUD,
  bottom Y=210 climbs in from below), so a marker pinned to them sat
  ON the HUD text or off-screen.  The old per-edge pins (top Y=59,
  bottom Y=229, right X=230) drifted 19-51 px from the real entry —
  the "rock appears in front of the radar" bug (the top spawn was
  moved 50→110 in d9cd3d9 without moving the radar pin).
- **Also:** the despawn Y<10 sweep is now gated on direction (dy<0
  only) — top rocks entering at Y=0 would otherwise be killed by their
  own first movement step.
- **Why:** rocks visibly materialised ahead of their radar marker,
  breaking the warning's purpose; top entries appeared mid-field.
- **Tests:** radar_marker_matches_warn_top,
  radar_marker_bottom_clamped_to_entry_band,
  top_spawn_enters_flush_and_survives,
  bottom_spawn_enters_below_screen (poke-driven, deterministic).
- **Commits:** (this change set)

---
## 2026-08-26 · SPACE = keyboard fire; cheat keys removed; cracked-loader level select

- **What:** The SPACE-bar level-cycle cheat (`cheat_keys` + `chk_sid` +
  `CHEAT_KEYS`) is gone, and keyboard fire is now SPACE across the board
  (powerup trigger — LEFT SHIFT retired).  Level select ships as a
  cracked-loader screen: **M** on the splash opens it (white border,
  "***** start level *****", ">" marker); digits 1-5 jump straight to a
  level, joystick up/down + fire/SPACE confirm, F1 backs out.  Starting
  at level n applies its speed, threshold score (256/512/1024/1536) and
  enemy colour via `do_init` consuming `start_level` — no charge/life
  awards (transition-only).  Game-over restart always resets to level 1.
- **Framework fix (the actual crash):** sound_presets emitted linearly
  after game_logic — once game_logic grew past ~$3024 the section
  crossed $3400 and `_emit_sprite_data` overwrote the running sound
  code; `sfx_tick_all` became sprite bytes (`BRK` → READY., the
  "SYS2061" symptom).  `_emit_sound_presets` now anchors the section at
  `memory.sound_presets` (default $3900, dodge: $3900; ~$400 bytes,
  overflow-guarded) above all sprite data.
- **Loader hardening (lessons from the first cut):** menu strings typed
  in lowercase (`!scr` stores bytes as typed — uppercase renders as
  graphics garbage in this charset); loader entry on **M** (matrix
  line 4) — line 0 is RETURN's line and the harness types "sys2061\r"
  at boot, so a line-0 scan ate the CR; menu input runs edge detection
  with an arming frame (`menu_prev`/`menu_armed`) so floating or stuck
  joystick lines can't phantom-confirm a level; branch trampolines where
  the grew block outgrew beq range.
- **Verified:** deterministic VICE-monitor boot (`g 080D`), loader screen
  drawn and stable through an 8s phantom-input soak (state stays 3),
  level-plumbing poke test (start_level=5 → level 5, speed 179, score
  $0600, playing), static 6/6, spec check PASS.
- **Commits:** (this change set)

---
---
---


## 2026-08-26 · splash title glyphs: Orbitron, distinct & uniform scale

- **What:** The chrome splash title "LAST STAR SYSTEM" is now rendered
  from the Orbitron variable font at weight ExtraBold (downloaded to
  `games/dodge/tools/fonts/`, plus Russo One / Audiowide / Michroma /
  Rajdhani as reviewed candidates via `title_font.py --compare`).
  Two glyph bugs fixed on the way:
  1. **Blobby, merged letters** — the 8-neighbour post-render dilation
     (+1px on a 16px letter ≈ +50% stroke fat, sealed counters) is
     dropped from the live path; each letter is downscaled from a
     large render and padded (1px gutter, 2px inter-letter spacing)
     instead of being width-fit edge-to-edge.
  2. **Letter size disparity ("SYSTEM")** — per-letter width-fit scaled
     each cap independently (Orbitron ExtraBold caps are near-square
     blocks: E 43×46, L/A/S/T/R 46×46, M 52×46, Y 53×46), making E
     taller and Y/M shorter.  `build_letters` now computes ONE shared
     scale (`_uniform_scale`: ≤13px cap height, ≤15px width) so all
     letters share a cap height with natural width variation, like the
     cover logo.
- **Why:** The `splash_stays_until_space` and boot-time screenshot
  checks all passed, but the title read as a smear rather than the
  cover's angular sci-fi letterforms; and within "SYSTEM" the Y/M/E
  visibly mismatched the rest of the title.
- **Commits:** `13b7c8b`, `2cb355f`, + this session's uniform-scale
  commit (see git log).  Assets: `assets/title_font.bin` regenerated.

## 2026-08-25 · chrome block-logo splash title + charset relocation

- **What:** The splash title "LAST STAR SYSTEM" is now drawn in chrome
  block letters (2 cols x 3 rows of custom 8x8 glyphs per letter,
  16x24 px, rows 8-10, cols 4-35) with a white/yellow/orange gradient
  via colour RAM — styled after the marketing cover.  Generator at
  `games/dodge/tools/title_font.py` (DejaVu Serif Bold → 48 glyphs →
  `assets/title_font.bin`).  The splash shimmer bars narrowed from
  cols 0-5/34-39 to 0-3/36-39 so they no longer clobber the title's
  edge colours.
- **Why:** The plain text title didn't match the game's own marketing
  cover; the cover's chrome treatment needed custom glyphs.
- **Under the hood — memory relocation (root of two bugs):** the
  charset moved from $3800 (never read by the VIC — all text came from
  the char ROM through the VIC view) to $2000, and all sprite data
  (20KB region) moved from $2000 to $3400 with new pointer constants
  ($D0/$D4/$E0/$E1).  Key truth: the VIC charset base = LOW NIBBLE of
  $D018 × $400 within the bank, so $2000 is addressable (low nibble 8).
  Config precedence trap: the codegen reads the charset from
  `c64devk.yaml`'s `screen:` section (spec.screen.charset_addr), NOT
  `memory.charset`; `spec/game.yaml`'s screen block is dead config.
  Two fixes rode along: the ship pointer `adc #$80` → `#$D0`
  (invisible ship), and the charset copy now targets $2000 so the rock
  at $3800 is no longer overwritten at boot (garbage asteroids).
- **What else:** `vice_bridge.read_memory` now chunks large dumps
  (VICE's `m` command prints a fixed window per call).
- **Commits:** *(landed together — see git log)*

## 2026-08-25 · level-5 softening + survival reward

- **What:** The level-5 asteroid spawn interval softens from 20 to 24
  frames (`level_spawns` last row), and every level-up at level 5 or
  beyond grants +1 life (capped at 9 — the HUD life counter is one
  digit).  The L5 signature stays: 3 concurrent rocks, ±3 px/frame
  speeds, pulsing red octopus.
- **Why:** The L4→L5 step stacked three difficulty levers at once
  (count, speed cap, spawn rate) — a cliff rather than a slope, and
  at the ceiling there was nothing to practice toward.  The spawn
  softening trims the on-screen rock density ~15% without touching
  the L5 signature; the life reward makes climbing at the ceiling
  pay.  Lives were never refilled before, so ceiling runs kept
  getting shorter.
- **Commits:** *(landed together — see git log)*

## 2026-08-25 · vice_bridge: visual capture (model can see the game)

- **What:** The framework can now grab the VICE video window as a PNG:
  `capture_vice_window(path, pid)` / `ViceMonitor.screenshot()` use
  python-xlib to grab the innermost video window (PID-targeted via
  xdotool, correct with multiple VICE instances open), and a new
  `c64devk shot` command (build → launch → wait → capture) wraps it.
  No external screenshot tools needed.
- **Why:** All framework verification was numeric (memory/registers);
  nothing could look at the game.  A model (or CI) can now visually
  confirm splash text, sprite art, HUD and zone rendering.
- **Commits:** *(landed together — see git log)*

## 2026-08-25 · death boom: layered explosion + border flash

- **What:** Player death now plays a 60-frame layered boom
  (`death_boom`/`boom_tick` in the extended RAM area) instead of the
  small single-voice `sfx_explosion`: voice 3 noise sweeps $18 → $7E
  with a sustain fade over the last 24 frames, voice 2 pulse
  sub-drops $04 → $40 (~240 Hz → 60 Hz), and the border flashes
  red/white at 25 Hz for the first 40 frames.  Both death paths
  trigger it (enemy collision and asteroid hit — the second handler
  was still playing the old sound).  `engine_do` yields voice 2
  while `boom_tmr > 0`; `boom_tick` is a no-op when inactive so it
  never clobbers voice-3 presets.  Sweeps are computed from the
  countdown and stored with plain STA — never INC a SID register
  (read-modify-write on write-only registers reads bus garbage on
  real hardware; VICE exposed the bug while testing).
- **Why:** The death explosion was a brief single-voice rumble with
  no impact; the game's biggest failure moment deserved the biggest
  sound.
- **Commits:** *(landed together — see git log)*

## 2026-08-25 · vice_bridge: robust monitor response parsing

- **What:** `vice_bridge` parses VICE monitor output layout-aware:
  memory dumps use per-row address arithmetic (breakpoint-stop
  preambles, disassembly lines and ASCII columns can no longer leak
  into reads); `get_register` understands the current
  `.;PC AA XX YY SP` register format with a legacy token fallback;
  all launchers resolve the PRG path to absolute (VICE's cwd is the
  ROM dir).  Parsers extracted to module-level functions with a
  pytest suite (`tests/test_vice_bridge.py`, real captured
  responses).
- **Why:** The first memory read after a breakpoint stop returned
  garbage (the `AD` opcode parsed out of the disassembly line) — it
  cost an hour of phantom bug-hunting; register reads always
  returned 0; relative PRG paths failed autostart silently.  These
  were the concrete blockers making `c64devk test` live mode
  unusable.
- **Commits:** *(landed together — see git log)*

## 2026-08-25 · level-3 asteroid colour

- **What:** Slot-0 rocks are level-coloured at spawn time: level 2
  yellow (7), level 3+ white (1).  Slots 1/2 keep their fixed
  orange/light-red so the tier progression (new colour per level) is
  preserved.  Written in `ast_spawn` so it survives the `do_init`
  re-run after each transition.
- **Why:** Level 3 played identically to level 2 (one yellow rock) —
  no sense of escalation.
- **Commits:** *(landed together — see git log)*

## 2026-08-25 · code-region headroom: splash relocation

- **What:** The splash block (do_splash / splash_wait / splash_bars /
  draw_splash, ~171 lines) relocated from the main $0801–$2000 code
  region to the extended RAM area at $2A00.  The `!if * > $2000`
  build guard now sits at the true end of the main region with
  ~243 bytes of headroom.
- **Why:** The L3 colour block pushed the code region past $2000 and
  the guard (added after the splash-text overwrite) correctly failed
  the build — proof the silent-corruption guard works.  Relocating
  once-per-boot code frees permanent headroom instead of shaving
  bytes.
- **Commits:** *(landed together — see git log)*

## 2026-08-25 · ship engine rumble + new-level coin chime

- **What:** Ship engine on SID voice 2 — noise-waveform "spaceship
  thrust" rumble whose base frequency is direction-tuned
  (`engine_freqs[player_dir]`: right mid, left deeper, up hissier,
  down deepest) and churned every frame by the framework LFSR.  Gates
  on while moving in PLAYING, off when idle/dying/transitioning.
  Level-up sound swapped from `sfx_ping` to `sfx_coin` (E-5 → A-5
  triangle chime) in both the score-threshold path and the SPACE
  cheat (`chk_sid` jmp-forward trick).  Routine lives in the extended
  RAM area ($2940).
- **Why:** The game was nearly silent and the ship made no sound at
  all; a fixed-frequency pulse read as a musical tone rather than
  thrust.
- **Commits:** `18a2760`

## 2026-08-24 · asteroid speed gate + splash text overwrite fix

- **What:** `ast_spawn` clamps both velocity components to |2|
  px/frame below level 5, reserving the ±3 speed variants for the max
  difficulty tier (covers both the random pick and the radar
  pre-rolled path).  Also fixed the splash title screen: the
  `ds_title`/`ds_press`/`ds_credit` strings had been pushed past
  $2000 by code growth and silently overwritten by `ship_r.spr`
  (the credit line rendered garbage).  Strings relocated to $2900 and
  a build-time guard added: `!if * > $2000 → !error`.
- **Why:** Level 4 spawned two fast rocks at once — a brutal
  difficulty spike; and the title screen broke after the variable
  block grew.  The guard turns a silent corruption class of bug into
  a build failure.
- **Commits:** `b135b4b`

## 2026-08-24 · movement-gated ship trail

- **What:** Ship frame 0 is the clean no-trail hull, frame 1 carries
  the exhaust trail.  `anim_update` flickers between them at 25 Hz
  only while `state == PLAYING` and `player_moving` — a flag set by
  position-delta detection (`prev_x`/`prev_y` vs $D000/$D001) at the
  end of `keyboard_read`.  Stationary (or outside PLAYING) freezes
  the sprite on frame 0 and the trail is completely hidden.
- **Why:** The trail flickered even while parked, which looked wrong;
  it should read as translucent exhaust only while flying.
- **Commits:** `3566cb0`

## 2026-08-23 · hand-drawn sprite animation

- **What:** Ship gets 4 hand-drawn frame-1 sprites (blocks $85–$88,
  2-frame cycle) and the enemy becomes an 8-block octopus with a
  hand-drawn 7-frame tentacle cycle (blocks $89–$8E, historical
  `skull*` filenames).  Rock/radar relocate to blocks $90/$91.
  `tools/sprtool.py` added: byte-perfect `.spr` ↔ animated GIF round
  trip for LibreSprite at native 24×21 resolution, plus an ASCII
  `render` preview.
- **Why:** The ship and enemy were static; the framework needed an
  artist-friendly edit loop for sprite frames.
- **Commits:** `96e09c7`

## 2026-08-18 · uncap level counter

- **What:** HUD and transition screens display levels 6+ as 2-digit
  numbers; the difficulty tier itself still caps at 5.
- **Why:** Leveling past 5 showed garbage in the HUD.
- **Commits:** `58f8cc9`

## 2026-08-18 · fire-triggered invincibility powerup

- **What:** At level 3+ the player gains a fire-triggered
  invincibility charge (2 seconds of flashing immunity, LEFT SHIFT
  also works); unified invincibility flash handling; level clamped
  at 5 for difficulty.
- **Why:** High levels needed a defensive tool beyond dodging.
- **Commits:** `f52c519`

## 2026-08-17 · SPRITE_SPECS.md

- **What:** Pixel-art specs for the alternate animation frames —
  design direction, block map, export workflow.
- **Why:** The animation plan needed to be written down before art
  was made (spec-first workflow).
- **Commits:** `f13c581`

## 2026-08-08 · sprite animation cycling

- **What:** 2-frame ship + 4-frame enemy animation cycling in
  `anim_update` (reusing the same art as placeholders);
  `ROADMAP.md` with alt-frame TODOs; rock sprite moved to block C,
  radar to block D.
- **Why:** Establish the animation plumbing so artists only need to
  drop in frame files later.
- **Commits:** `6fce297`

## 2026-08-08 · joystick fire restart + D64 generation

- **What:** Joystick fire restarts from game over; build auto-generates
  a `.d64`; transition score/colour fix.
- **Why:** Restart required the keyboard; floppy-image builds ease
  real-hardware testing.
- **Commits:** `a399e92`

## 2026-08-07 · level transition screen + game over simplification

- **What:** Dedicated 90-frame level-transition screen (countdown,
  position reset, asteroid clear); game-over flow simplified.
- **Why:** Level-ups were invisible; the game-over state machine was
  convoluted.
- **Commits:** `1facce4` (cleanup of stray backups: `9399b0f`)

## 2026-08-06 · ASSEMBLY.md

- **What:** 6502 technique reference and architecture walkthrough of
  the dodge codebase; AGENTS.md notes it must be maintained alongside
  routine changes.
- **Why:** Knowledge transfer — the assembly patterns were only in
  the code.
- **Commits:** `e07fbd2`, `43f18ce`

## 2026-08-05 · enemy colour pulse at level 5+

- **What:** Enemy sprite colour pulsates red ↔ light red every 8
  frames at level 5+; Y bounds raised to 58 to clear the HUD.
- **Why:** Max difficulty needed a visual threat indicator.
- **Commits:** `260185a`

## 2026-08-05 · Atari-style sound presets

- **What:** Sound preset library (zap, explode, drone, ping, plus
  coin/alarm/laser/powerup); `sfx_explosion` for death; `sfx_ping`
  fix so both notes play; radar boop; `sfx_tick_all` in the main
  loop; master volume fixes.
- **Why:** The game had no audio at all; presets give Atari-2600
  character with raw SID gating.
- **Commits:** `af4dc9e`

## 2026-08-05 · sprite art refresh

- **What:** New ship design (all 4 directions from Spritemate) and
  skull redesign; radar top-edge Y fix; score zone recoloured blue;
  HUD row black.
- **Why:** Placeholder blocks didn't read as a ship/skull.
- **Commits:** `3f6b0d5`, `d9cd3d9`

## 2026-08-05 · framework check + constraints

- **What:** `c64devk check` validation command; per-project
  `constraints.max_game_logic_lines`; sound-demo fixes.
- **Why:** Enforce spec consistency and code-size discipline before
  committing.
- **Commits:** `d6e038c`, `0bf6f29`

## 2026-08-05 · joystick port 2 + fractional speed

- **What:** Joystick port 2 support, fractional-speed enemy movement,
  zone scoring tick improvements.
- **Why:** Keyboard-only control and integer pixel steps limited feel
  and tuning.
- **Commits:** `18ca7b7`

## 2026-08-04 · framework DSL: sprite control actions

- **What:** `enable_sprite`/`disable_sprite` actions, `on_timer`
  trigger, collision cooldown, `NEXT_FREE_SPRITE` constant, zero-page
  map documentation.
- **Why:** Routine code was needed for things the DSL should express.
- **Commits:** `906e81d`

## 2026-08-04 · framework DSL: RNG + variable positioning

- **What:** Independent `random` LFSR variable; branch-distance tips
  on ACME "target out of range" errors; `set_sprite_pos` variable
  support.
- **Why:** RNG shared with other systems caused visual coupling;
  variable references made radar positioning possible.
- **Commits:** `72702f1`

## 2026-08-04 · radar warning indicator

- **What:** Sprite-based radar indicator at screen edges previewing
  the next asteroid spawn; right-edge despawn bug fix; right-edge
  radar at X=230 outside the DMZ.
- **Why:** Off-screen asteroid spawns felt unfair with no warning.
- **Commits:** `32c0d7b`, `e75fb04`

## 2026-08-03 · splash shimmer bars + own frame loop

- **What:** Splash screen runs its own frame loop (bypassing
  `behaviors_update` — no HUD flicker, no DMZ fight); DMZ-style
  shimmer side bars with black centre.
- **Why:** The splash fought the main loop and the DMZ system for
  the frame and the screen.
- **Commits:** `4ec9f06`, `fa23c24`

## 2026-08-03 · test runner crash detection

- **What:** Automatic crash detection after each frame advance in the
  live test runner.
- **Why:** Hangs hid crashes in live VICE tests.
- **Commits:** `e5ea310`

## 2026-08-03 · IRQ handler + memory corruption fixes

- **What:** Correct IRQ handler chaining into the KERNAL; splash,
  asteroid, and memory-corruption fixes (a custom handler replaced
  `JMP $EA31`, which had been corrupting KERNAL zero-page).
- **Why:** Random crashes and corruption traced to the IRQ path.
- **Commits:** `76738e8`, `a08caa7`, `4781fb4`

## 2026-08-01 · splash screen

- **What:** "LAST STAR SYSTEM" splash with SPACE-to-start; spec and
  design updated.
- **Why:** The game dropped straight into play with no title state.
- **Commits:** `751150f`

## 2026-08-01 · asteroid systems backup

- **What:** Asteroids + levels + DMZ protection + cheat keys landed
  as a consolidated state; directional sprites, VICE fixes, and the
  DMZ safe zone backed up.
- **Why:** Fast-moving multi-system work needed checkpoints.
- **Commits:** `e3a499e`, `6dfa1d3`

## 2026-08-01 · DESIGN.md rewrite + edge-spawning asteroids

- **What:** DESIGN.md rewritten as the full mechanics document;
  LFSR seeded from the raster line; asteroids spawn from all four
  edges.
- **Why:** The design doc had drifted from the game; fixed-seed RNG
  made runs repetitive.
- **Commits:** `587b475`

## 2026-08-01 · crash fixes: c_saved + LFSR + collision state

- **What:** Clear `c_saved` each frame, LFSR anti-stick guard,
  `ast_collision` state check.
- **Why:** Intermittent crashes from stale collision state and stuck
  RNG.
- **Commits:** `119a2b3`

## 2026-08-01 · SESSION.md + spec comment updates

- **What:** SESSION.md (full project state for the next session);
  spec comments corrected (charset copy by framework, HUD via DSL,
  test notes).
- **Why:** Handoff across sessions kept losing context.
- **Commits:** `a7a830f`, `42a6198`

## 2026-08-01 · HUD via behaviour DSL

- **What:** Manual HUD replaced with `display_text` +
  `display_number` DSL actions; crash fixes for `!scr` data executed
  as code (BRK $00) and a charset-copy branch offset; HUD spacing
  and lowercase PETSCII fixes.
- **Why:** Hand-rolled screen text was fragile (three separate
  crash classes) and the DSL should own text rendering.
- **Commits:** `d29a7cb`, `dbe3b73`, `69052ca`, `f4bf370`, `e179e0b`,
  `dcadda0`, `34b4826`

## 2026-08-01 · c64devk setup command

- **What:** `c64devk setup` — one-command dependency installer
  (ACME, VICE ROMs, PATH).
- **Why:** Manual toolchain setup was error-prone across machines.
- **Commits:** `5257f25`, `bd668b0`

## 2026-08-01 · roadmap + repo hygiene

- **What:** ROADMAP.md deduplicated with done items marked; an
  accidentally committed test project removed.
- **Why:** The roadmap had rotted; repo should not ship scratch.
- **Commits:** `0620295`, `3ac99d0`

## 2026-07-31 · spec tutorial + workflow docs

- **What:** Spec writing tutorial and spec-driven workflow docs.
- **Why:** The framework's central idea needed teaching material.
- **Commits:** `17e34f2`

## 2026-07-31 · shaped sprites + pointer fixes

- **What:** Diamond (player) and skull (enemy) sprite data, assets
  copied to the build; per-sprite data blocks; enemy MSB cleared so
  it cannot enter the safe zone.
- **Why:** Placeholder squares were unreadable; shared data blocks
  made sprites show each other's art.
- **Commits:** `b22517b`, `0cc18d9`, `18e1e7e`, `b19dfe1`

## 2026-07-31 · DESIGN.md + MIT license

- **What:** DESIGN.md as the single source of truth for mechanics;
  MIT license.
- **Why:** Mechanics lived only in code comments.
- **Commits:** `f3f3f64`, `d1c38b8`

## 2026-07-31 · three-zone scoring system

- **What:** Green score zone (+2), black neutral (0), blue safe/DMZ
  zone (score immunity, −5 entry penalty, floor 0); 9-bit X zone
  checks, solid-block zone colours, restart fix.
- **Why:** Risk/reward scoring: camping the safe zone should cost
  points, dodging in the green should pay.
- **Commits:** `1432b84`, `282a63d`, `2679b43`, `7fd0f07`, `bcdc838`,
  `337753b`, `77971b0`, `0a57426`, `764223a`

## 2026-07-31 · 9-bit X positioning + bounds

- **What:** X positioning past 255 via $D010 MSB, visible border,
  right bound raised to 255, bounded direct movement preventing wrap;
  longer invincibility with smart enemy respawn on collision.
- **Why:** The playfield should use the full sprite X range; edge
  wrap and unfair respawns felt broken.
- **Commits:** `1165065`, `0d43b6f`, `64e1bc5`, `c8c3272`

## 2026-07-31 · Survival Dodge gameplay

- **What:** Lives, on-screen text, game over, restart; restart resets
  position + invincibility; SPACE bar matrix fix; enemy visibility
  and reposition fixes.
- **Why:** The demo had no fail state — a game needs one.
- **Commits:** `74d8df9`, `ec3d421`, `a9d0a60`, `1984f03`

## 2026-07-31 · screen + keyboard fixes

- **What:** ROM charset copied to RAM at $3800 with bank 0; A/D
  keyboard matrix offsets corrected (were reading R and 6).
- **Why:** Text showed garbage and WASD was half-broken.
- **Commits:** `44ddb1b`, `d3d0c28`

## 2026-07-31 · WASD controls + game_logic structure

- **What:** WASD keyboard controls; all game logic consolidated in
  `routines/game_logic.acme`; crash fix for inline data executed as
  code; C64 code-pattern recipes added to SKILL.md.
- **Why:** Joystick-only input and scattered logic; data-as-code was
  crashing the 6502.
- **Commits:** `b2a597e`, `cc81a9a`, `a1a0f8d`, `44a85eb`

## 2026-07-31 · VICE autostart reliability

- **What:** Autostart saga: mode 1 RAM injection, then .d64 images,
  `-autostart-warp`, virtual-device modes, and finally mode 1 +
  `keybuf SYS<addr>` with `\r` (CR) return key, init address computed
  from the PRG.
- **Why:** Programs loaded but didn't RUN under VICE; each approach
  fixed one layer (drive emulation, key injection, line endings).
- **Commits:** `2aa6ed2`, `769e7fe`, `95eacce`, `5e4287b`, `1ce5279`,
  `1ac0bb4`, `5164b47`, `48ce6c3`

## 2026-07-31 · C64DevKit v0.1.0

- **What:** Initial framework: YAML specs → ACME assembly → `.prg`;
  VICE launch with ROM setup; the Sprite Dodge example game.
- **Why:** Spec-driven C64 development — the founding idea.
- **Commits:** `e6574a7`, `e088771`
