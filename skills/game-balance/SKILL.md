---
name: game-balance
description: Review a C64DevKit game's rules, specs, and assembly for gameplay fairness and balance. Use when asked to audit gameplay balance, find farming or point-farming loopholes, detect impossible or unfair levels, evaluate difficulty curves and spikes, check scoring/lives/fuel/resource economies, identify dominant strategies, or look for softlocks and cheese. Works with spec-driven YAML projects (spec/*.yaml + routines/*.acme) and standalone games (spec.md + src/*.asm).
---

# Game Balance & Fairness Review

Audit a game as a player would experience it, then prove each issue
from the spec, the implementation, or a live VICE measurement. The
deliverable is a prioritized findings report — not a code rewrite.

## Ground rules

- **Evidence over vibes.** Every finding cites `file:line`, a spec
  section, a formula/constant, or a measured value. If you infer a
  problem without measuring or reading the code, label it
  **unverified** and say what test would confirm it.
- **Spec vs implementation.** `spec/*.yaml`, `spec.md` and
  `behaviors.yaml` describe intent; `routines/*.acme` and `src/*.asm`
  describe reality. A balance rule that exists only in the spec is a
  bug; a rule that exists only in code is undocumented design.
- **Do not rebuild frozen binaries.** If the project has
  `RELEASE.sha256`, do not run `c64devk build` or `make` on it unless
  the user asked for a fix. Inspect sources/specs statically; for live
  checks use the blessed PRG and verify with the project's
  release-check tool.
- **C64 constraints matter.** 8-bit counter wraparound, 16-bit score/
  BCD carry, 8.8 fixed-point speed caps, 50 Hz PAL frame math, sprite
  limits (8 hardware sprites), raster/frame budget, and collision
  boxes all affect fairness. Check them explicitly.
- **Review, don't redesign.** Recommend fixes with expected tuning
  values or a test to add; only change code/spec when the user asks
  after the review.

## 1. Locate the sources of truth

For a C64DevKit project (`<project>/`):

| Source | What to extract |
|---|---|
| `spec/game.yaml` or `c64devk.yaml` | screen mode, memory, constraints |
| `spec/sprites.yaml` | object count, positions, colors, sizes |
| `spec/behaviors.yaml` | DSL actions, timers, collisions, **full design doc comments** |
| `spec/tests.yaml` | asserted invariants and currently untested rules |
| `spec/requirements.yaml` | stated requirements/scenarios (if present) |
| `routines/game_logic.acme` | actual state machine, AI, scoring, cooldowns, RNG |
| `README.md`, `spec.md`, `FEATURES/*` | claimed rules and edge cases |

For standalone games (e.g. `games/starsystemrescue`), read `spec.md`,
`README.md`, `TESTING.md`, and all files in `src/`. Use
`build/*.lbl` for symbol addresses when doing live VICE checks.

State at the top of the report which files you inspected and which
you could not verify dynamically.

## 2. Build the game model before judging it

Write these down explicitly (a table in the report):

- **Goal and fail state:** how a level/run is completed, lost, and
  restarted; whether levels loop, cap, or wrap.
- **Core loop:** verb → risk → reward → progression.
- **Resources:** lives, fuel/oxygen/time, cargo, score, extra lives,
  fire cooldown, invulnerability, cargo capacity, caps for each.
- **Progression formula:** every quantity that changes with `level`
  (speed, spawn rate, enemy count, points, timers, caps). Record the
  formula, its cap level, and whether it uses 8-bit truncation or
  wraps.
- **State graph:** title/intro → play → landing/death/level-complete
  → play/game-over, plus any resets that may be skipped.
- **Scoring curve:** points per action/enemy/pod/landing, bonuses,
  extra-life thresholds, maximum score and clamp/overflow behavior.
- **Player capability:** movement speed, shooting rate, reach,
  response latency, invulnerability windows, safe zones.

If any of these cannot be determined, that is itself a finding
(underspecified rule).

## 3. Farming, cheese, and loophole audit

Look for any loop that yields reward without proportional risk or
progress. For each candidate, test or trace whether the game actually
permits it:

- **Repeatable reward without advancing:** same level or state can be
  re-entered for points/lives/fuel; partial/zero-cargo landings;
  missed-approach handling; respawn after death; returning to title
  preserves resources; pause/state transitions skip costs.
- **Refill exploits:** fuel/ammo/lives/invulnerability refilled
  faster than they can be spent; free refill on a landing that does
  not advance difficulty; cargo kept/dropped inconsistently; bonus
  awarded before/after level increment where the number is higher.
- **Safe zones and dominant strategies:** positions where no enemy
  can hit/aim (e.g. corners, under/above platform, off-sprite area),
  camping a spawn edge, holding fire at a chokepoint, using an
  invulnerability window to farm collisions, exploiting collision
  cooldown or sprite-sprite bitmask false positives, farming
  despawn/wrap boundaries or off-screen objects.
- **Score/extra-life economy:** fast low-risk point farming vs
  intended loop; 25,000-point extra lives farmed infinitely; score
  BCD carry/wrap at 999,999; points scaling faster than level caps;
  lives capped but extra-life counter keeps paying; duplicate reward
  on multi-box/multi-hit objects.
- **RNG and timing exploits:** deterministic LFSR seed allowing
  rerolls; spawn side/depth manipulable; enemy fire cooldown held at
  zero; spawn timers reset by state changes; frame-rate or PAL/NTSC
  dependence; input edge latched during state transition.
- **Softlocks and escape hatches:** cargo/enemies/projectiles stuck
  or unpurgeable; fuel reaching zero in an unreachable state; landing
  latch stuck; impossible-to-leave state; death/respawn state missing
  a reset (enemies, shots, pods, timers, HUD, sprite enables).

State the exact sequence a player would use to exploit each one, and
whether it is trivial, tedious, or theoretical.

## 4. Impossible and unfair level audit

Evaluate whether every level is winnable and fair with the player's
actual tools. Tabulate the progression and inspect:

- **Speed vs player reaction:** enemy/projectile speed (px/frame or
  px/s), time on screen, distance to player, and frames to react.
  Compare against player speed and fire cooldown. Flag objects that
  cross the player's reachable area faster than they can be
  avoided or shot, and enemy speeds that exceed the player's move
  speed in a chase.
- **Enemy density and aim:** active enemy count vs kill rate and
  sprite/slot limits; aimed-shot tolerance vs player width; enemies
  firing from positions with no escape; multiple simultaneous
  shots sharing one slot collision/fairness effects; spawn directly
  on/above the player; off-screen or edge-spawn collisions.
- **Resource budget:** fuel/oxygen/time needed to complete one full
  level vs time to earn/refill it; forced waiting or unavoidable
  damage; lives lost per level vs extra-life cadence; penalty on
  zero-cargo or partial landings that can make progress impossible.
- **Formula edge cases:** integer division/truncation, fixed-point
  overflow, sign errors, cap values, off-by-one level thresholds
  (e.g. `level == N` instead of `>= N`), 8-bit level wrapping at 255
  to 0, counters that decrement below zero, timers compared after
  decrement, spawn probability masks becoming always/never true.
- **Unavoidable combinations:** formation/enemy + patrol +
  projectile overlaps; overlapping hitboxes with no invulnerability;
  enemies that bounce at edges while firing; patterns where the only
  safe lane is blocked at higher levels; level transitions that
  spawn enemies before control returns.
- **Fairness/readability:** hitbox size vs visible sprite, visual
  telegraph before aimed shots or spawns, invulnerability blink
  timing, screen-edge clamping without wrapping, spawn protection,
  collision cooldown clarity, difficulty changes matching player-
  visible cues.

## 5. Difficulty curve and progression

Build a table for levels `1, 2, 3, 4, 5, 8, 10, 15, 19, 20, 21, 22,
25, 50, 99, 254, 255` (or the project's equivalent thresholds):

| Level | Enemy speed | Spawn/count | Enemy fire | Points | Rescue/other | Notes |
|---|---|---|---|---|---|---|

Check for:

- **Monotonicity:** any stat that drops or jumps unexpectedly.
- **Spikes:** a threshold that introduces a new mechanic at the same
  time as a speed/count jump (e.g. formations + firing + faster
  spawns on one level).
- **Plateaus:** all difficulty capped while points/levels keep
  rising; or vice versa.
- **Cliffs/inversions:** level counter displayed vs internal level
  (off-by-one), caps applied one level late/early, level 255 wrap,
  probability thresholds that skip levels, patrol/formation booleans
  that alternate in non-obvious ways.
- **Reward scaling:** points at level N vs time/risk; whether the
  optimal strategy is to blast forward or farm a safe early level.
- **Duration:** expected time per level vs fuel/time budget and
  player attention; forced slow phases; wait-to-win patterns.

Quantify with numbers from the implementation, not just labels from
comments.

## 6. Live verification with VICE (when needed)

Use existing `c64devk` tooling; do not invent new build flows:

```bash
c64devk check                 # spec/consistency validation
c64devk build                 # only if not frozen
c64devk test --static         # static assertions
c64devk test                  # live VICE assertions (if available)
```

For custom measurements, use the VICE remote monitor through
`c64devk.vice_bridge` (`launch_headless`, `ViceMonitor`) and symbol
addresses from `build/*.lbl` / `build/*.sym`:

- Read RAM variables with `ViceMonitor.read_memory`/`peek` while
  stopped at a label (e.g. `state_update`, `main_loop`) to measure
  spawn intervals, cooldown values, score deltas, lives/fuel/cargo,
  level transitions, and state resets.
- Measure per-frame work against the PAL 19,656-cycle budget when a
  balance feature depends on timing; check for flicker/dropped frames.
- Use `c64devk shot` (vision model required) to inspect hitbox vs
  visible art, spawn safety, HUD readability, and platform/landing
  alignment; use `c64devk audio` for audio cue timing if required.
- Remember VICE remote-monitor quirks: the monitor port is
  single-instance, commands may leave emulation paused until resumed
  (`x`), reads of colour RAM need the open-bus high nibble masked,
  and autostart can race — retry a fresh launch rather than assuming
  the game crashed.

Never claim a runtime measurement you did not take; mark untested
findings clearly.

## 7. Severity rubric

| Severity | Meaning |
|---|---|
| **Critical** | Breaks the game loop: softlock, unwinnable level, infinite farming that trivializes score/progression, crash/overflow, corrupt state, guaranteed unavoidable death on entry. |
| **High** | Major fairness/balance break: dominant low-risk strategy, severe difficulty cliff, enemy/level impossible for a normal player, economy exploit rewarding large gains, missing reset causing repeated reward. |
| **Medium** | Noticeable tuning issue: harsh spike, dead mechanic, misleading HUD/spec rule, reward much better/worse than intended, edge-case cheese that is tedious rather than trivial. |
| **Low** | Polish/tuning nit: small numerical outliers, unclear feedback, minor spec/implementation mismatch with low gameplay impact. |

## 8. Required report format

1. **Scope & assumptions** — project, files inspected, spec
   vs implementation sources, whether dynamic verification was done,
   frozen-binary status.
2. **Game model** — compact loop/resources/formulas/state table from
   §2.
3. **Findings** — ordered by severity, each with:
   - `ID` and short title
   - **Severity** + **Category** (Farming / Impossible level / Curve /
     Economy / Fairness / Spec mismatch / Softlock)
   - **Evidence** (`file:line`, constant/formula, or measured values)
   - **Player impact / repro** (how a player triggers it, or exact
     level/scenario)
   - **Confidence** (proven in code/measured vs suspected)
   - **Recommended fix** (specific constant/formula/guard/test, not a
     vague "tune it")
4. **Difficulty table** — the level progression table with caps and
   anomalies called out.
5. **What works / intentional difficulty** — distinguish deliberate
   challenge from unfairness; do not flag intended risk/reward.
6. **Suggested tests** — concrete `spec/tests.yaml` assertions or
   VICE monitor checks that would catch each High/Critical finding.
7. **Priority summary** — top 3–5 actions.

If no findings exist in a category, say so explicitly after checking
it; absence of evidence is a result, not an omission.

## 9. Quick checklist (C64-specific traps)

- 8-bit `level`: `inc` at 255 wraps to 0; `cmp #cap` / `bcc`
  off-by-one; difficulty tables indexed by `level` overrun or clamp.
- 16-bit score: BCD carry across bytes, binary→decimal display,
  clamp at max, negative/borrow when subtracting, extra-life
  threshold loop (multiple thresholds crossed by one award).
- Lives/cargo/fuel/ammo: underflow after `dec` at 0; caps only on
  display not internal; refill on death or landing before penalty.
- Timers: decrement-then-test vs test-then-decrement; cooldown reset
  only on fire; zero timer retried every frame; timers frozen in
  states that still allow input.
- Collision: player hitbox smaller than sprite (forgiving) vs enemy
  hitbox larger (unfair); hitbox not tracking bounce/offset; off-screen
  objects colliding; multi-box objects awarding duplicate scores;
  sprite-sprite `$D01E` used without manual AABB.
- Movement: 8.8 fixed-point accumulator overflow/sign; horizontal
  wrap vs clamp; MSB `$D010` not updated; enemy bounce flipping sign
  on odd coordinates.
- Spawns: spawn on top of player; spawn during transition/invuln;
  RNG seed deterministic at title; LFSR stuck at zero; spawn timer
  reset on state changes.
- State: reset misses active projectiles/enemies/pods/timers/HUD/
  sprite enables; landing latch never clears; missed-approach path
  does not reset latch; death and game-over share stale variables.
- Hardware: >8 sprites active (multiplexing needed), sprite pointer
  overwrite, raster split desync from long redraw, frame overrun
  causing effective slowdowns that alter difficulty.
