---
name: qa-playtest
description: Automated playtesting and QA for C64DevKit games in VICE. Use when asked to write or run scripted playthroughs, regression-test screenshots or memory snapshots, smoke-test a build, soak/fuzz a game for crashes or hangs, profile frame/cycle budgets, or add QA scenarios to a project before release. Covers the c64devk playtest, profile, and soak commands and isolated Xvfb input injection.
---

# Playtest & QA Automation

Drive a real VICE instance deterministically from the C64DevKit CLI,
verify behavior with assertions/screenshots/snapshots, and keep golden
files as regression tests. All input goes to a private Xvfb display —
this workflow never touches the user's desktop, keyboard focus or X
server.

## Ground rules

- **Never rebuild frozen binaries.** `playtest`, `profile` and `soak`
  use the existing PRG and never build implicitly. If the project has
  `RELEASE.sha256`, verify it with the project's release check first
  and pass `--prg`/`--symbols` to point at the blessed build. Only pass
  `--build` when the change is explicitly meant to replace the binary.
- **Golden updates are deliberate.** Run without `--update-golden` in
  CI/review. When a visual or state change is intended, regenerate the
  goldens, inspect the diff images, and commit golden files alongside
  the code/spec change.
- **Preferred workflow order:** spec → build → `playtest` golden →
  `profile` → `soak` → `audio`/`shot` visual spot checks → release
  freeze. Use the `game-balance` skill for fairness audits on top of
  these tools.
- **Keep fresh goldens out of scratch paths.** Defaults:
  `qa/golden/<scenario>/<name>.png|.mem` are committed;
  `qa/artifacts/<scenario>/...` and `.diff.png` are throwaway output.
  In `qa/*.yaml`, place scripts at `qa/<name>.yaml` (auto-discovered)
  or `spec/playtest.yaml`.
- **One VICE at a time.** The monitor port `6510` is single-instance.
  If a run is interrupted, `pgrep x64sc` and kill stray emulators
  before the next run; the commands clean up their own processes in
  `finally`, but `kill -9`/crash can leak one.

## Commands

```bash
# Run all qa/*.yaml scripts against the existing build
c64devk playtest -p games/mygame

# Run one script, or create/refresh golden screenshots + snapshots
c64devk playtest -p games/mygame qa/smoke.yaml
c64devk playtest -p games/mygame qa/smoke.yaml --update-golden

# Forked standalone / frozen projects: explicit PRG + symbols
c64devk playtest -p games/starsystemrescue build/starsystemrescue.prg \
  --symbols build/starsystemrescue.lbl qa/intro.yaml

# Tolerance: allow up to 0.1% of pixels to differ (0.001)
c64devk playtest -p games/mygame --threshold 0.001

# Cycle/frame profiler
c64devk profile -p games/dodge --script qa/dodge.yaml --frames 60
c64devk profile -p games/dodge --script qa/dodge.yaml --frames 60 \
  --from game_logic --to main_loop

# Soak / random-input fuzzing for hangs, crashes and state corruption
c64devk soak -p games/dodge --script qa/dodge.yaml --seconds 30 --seed 7
c64devk soak -p games/dodge --script qa/dodge.yaml --seconds 30 --idle

# Single screenshot with golden diffing
c64devk shot -p games/mygame --out /tmp/shot.png --golden qa/golden/play.png
c64devk shot -p games/mygame --out qa/golden/play.png --golden qa/golden/play.png --update-golden
```

`playtest` requires `Xvfb`, `xdotool`, `python-xlib`, Pillow and numpy
(see `c64devk doctor`). `profile` needs `Xvfb`/`xdotool` only.
`--build` is opt-in on all three QA commands.

## Script format (`qa/*.yaml`)

Top-level keys configure the session and apply to every scenario;
scenario keys override them.

```yaml
# qa/smoke.yaml — spec-driven project (symbols auto-loaded from output/build/*.sym)
frame_label: game_logic       # breakpoint stepped once per frame
splash_label: splash_wait     # parked here before entering play
state_label: state            # poked to play_value to leave the splash
play_value: 0
state_max: 4                  # soak / check: {what: crash} rejects > this or 255
# coordinate_space: screen    # sprite_x/sprite_y report screen coords (default)

scenarios:
  - name: moves_left_and_shoots
    steps:
      - advance: 5
      - check: {symbol: state, eq: 0}
      - hold: {left: 20}
      - check: {what: sprite_x, index: 0, lt: 136}
      - hold: {buttons: [left, fire], frames: 4}
      - key: {keys: [space], frames: 2}
      - poke: {symbol: level, value: 3}
      - advance: 10
      - screenshot: after_move
      - snapshot: {name: vars, addr: 0x0E20, size: 0x0060}
```

For a standalone / non-spec project (e.g. `starsystemrescue`):

```yaml
frame_label: main_loop
start: splash            # do not auto-poke state; inspect intro/title
state_label: game_state
state_max: 7
scenarios:
  - name: intro_is_stable
    steps:
      - advance: 5
      - check: {symbol: game_state, eq: 6}
      - screenshot: intro
      - snapshot: {name: zp, addr: 0x0002, size: 0x008E}
```

To enter play in a standalone game, set `play_value` to its playing
state number (e.g. `1` for `ST_PLAY` in starsystemrescue) and leave
`start: play`; verify with a `check` on the state symbol.

### Steps

| Step | Meaning |
|---|---|
| `advance: N` / `wait: N` | Run N frames with no input. |
| `hold: {left: 20}` | Hold a joystick button/direction for N frames (shorthand). |
| `hold: {buttons: [up, right], frames: 8}` | Hold multiple joystick buttons. |
| `joystick: {buttons: [fire], frames: 3}` | Explicit joystick form (directions: `up down left right fire`). |
| `key: {keys: [space], frames: 2}` | Hold C64 keyboard key(s) (X keysym names: `space`, `Return`, `p`, lowercase letters). |
| `poke: {symbol|label|addr: ..., value: N, size: 1|2}` | Write emulated memory (symbols resolved from the PRG labels). |
| `check: {...}` / `assert: {...}` | Assert memory/register state (same fields as `spec/tests.yaml`: `symbol`/`label`/`addr`, `eq/gt/lt/gte/lte`, `size`; `what: sprite_x|sprite_y` with `index`; `what: crash`). |
| `screenshot: name` | Capture VICE's deterministic 384×272 PNG to `qa/artifacts/<scenario>/<name>.png`; compare to `qa/golden/<scenario>/<name>.png` when present. Use `{name: x, golden: false}` to skip comparison. |
| `snapshot: {name: ..., addr: 0x0C00, size: 0x0400}` | Dump memory with the monitor `save` command and compare to the golden `.mem` (or use `end:` instead of `size:`). Color RAM `$D800-$DBFF` compares low nibbles only, matching real hardware. |

Use `--update-golden` to create/refresh `.png` and `.mem` goldens. A
failed screenshot comparison writes `<name>.diff.png` next to the
artifact (diff pixels highlighted in red) and prints the differing
pixel count; a failed snapshot prints the first differing addresses.

### Session/symbol details

- **Symbol files:** ACME `.sym` (`label = $0c0b`) and VICE `.lbl`
  (`al 000971 .main_loop`) are both supported. `--symbols` overrides
  the file next to the PRG.
- **Frame labels:** default is `game_logic` if present, else
  `main_loop`. Set `frame_label` explicitly for standalone games.
- **Splash escape:** if `splash_label` is set, startup parks there,
  pokes `state_label` to `play_value` (default `0`), then parks at
  `frame_label`. If the game has no splash loop, omit `splash_label`
  and the state (if configured) is poked once at `frame_label`. Use
  `start: splash` to skip the automatic escape (intro/title tests).
  With `start: splash`, `frame_label` defaults to `splash_label` when
  present.
- **Coordinate space:** `sprite_x`/`sprite_y` subtract VIC sprite
  origins (24, 50) when `coordinate_space: screen` (default); set
  `coordinate_space: vic` for raw `$D000` coordinates.
- **Golden layout:** override `qa/golden` and `qa/artifacts` with
  `--golden-dir` / `--artifacts-dir` for CI workspaces.

## Profiling

`c64devk profile` samples the VICE `stopwatch` cycle counter:

- **Per-frame period** (default): breaks at `frame_label` once per
  frame and samples the delta from frame to frame. On a vsync-limited
  game this should sit at the PAL budget (`19656` cycles) — use it to
  catch pacing regressions and verify PAL/NTSC assumptions.
- **Label-to-label (`--from A --to B`):** samples cycles executed from
  one symbol to another inside a frame. For dodge, `--from game_logic
  --to main_loop` measures the user logic (and shows the DMZ-refresh
  spikes every third frame); compare `avg`/`max` against the `19656`
  cycle PAL budget printed by the command.
- Use `--frames N` for sample count, `--script` to reuse a QA script's
  session config (frame/splash/state labels), or `--start splash` to
  profile the title/splash loop.
- Output: min/avg/max/total cycles, PAL (`19656`) and NTSC (`17095`)
  frame budgets, percentage used, and PAL headroom/warning.

## Soak & fuzz

`c64devk soak --seconds N [--seed S]` runs the game with random
joystick input in frame chunks, stepping at `frame_label` so each
chunk is deterministic for a given seed. Use `--idle` for no input.
Enable `state_label`/`state_max` (via `--script` or flags) to flag
corrupt state values (and `0xFF`) in addition to breakpoint timeouts;
a hang or return to BASIC makes the frame label miss and fails the
run with the last input and frame count. Good for release smoke tests,
new enemy/level code, and before freezing a build.

## Recipes

1. **New feature regression** — add a scenario to `qa/*.yaml` that
   exercises the feature (input, `poke` setup, `check`), add a
   `screenshot` at the key visual moment and a `snapshot` of the
   variables it owns, run with `--update-golden`, review the diff,
   then rerun without `--update-golden` twice to confirm determinism.
2. **Balance/QA audit** — use `qa-playtest` to reproduce a suspected
   loophole deterministically (poke near the edge, run scripted input,
   assert score/lives/level), and `game-balance` to analyze the rules
   and write the findings report.
3. **Performance regression** — run `profile --from <logic_label>
   --to <loop_label> --frames 60` before and after a change; compare
   avg/max against the frame budget.
4. **Fuzz a release candidate** — `soak --seconds 60 --seed 1..3` on
   the blessed PRG (no `--build`); confirm `failed` count is zero and
   state stays valid.
5. **Visual spot check** — `c64devk shot --golden ...` or a
   `screenshot` step; always review with a vision-capable model when
   pixels matter.

## Mechanics / troubleshooting

- **Isolation:** each session starts a private `Xvfb` display and
  points VICE's `DISPLAY` at it. Never point QA at the live desktop
  display; XTEST input there can interfere with the user's keyboard.
- **Deterministic startup:** the harness connects to the monitor
  immediately, breaks at the PRG's BASIC entry address before the game
  runs, disables VICE's random autostart delay, and parks at the
  frame/splash label. That keeps boot timing from shifting frame
  counters or animations between runs.
- **Input:** joystick port 2 is VICE `Keyset 1`, mapped by the harness
  to `w/a/s/d/z` via monitor `resourceset` (up/down/left/right/fire);
  keys are injected with synchronous XTEST through python-xlib.
  `xdotool` focuses the isolated VICE window. Input takes 1–2 emulated
  frames to be sampled after a press/release — this latency is
  constant and deterministic for golden runs; assert movement/state
  after a few frames rather than exactly at frame 0.
- **Frame stepping:** `run_until_break` consumes the breakpoint
  definition reply and waits for the real stop notice + prompt;
  batched steps use VICE `ignore <checkpoint> <hex-count>` so long
  waits stay fast. VICE's monitor radix is hex for `ignore`.
- **Snapshots:** use the monitor `save` memory dump, not full VICE
  `dump` snapshots (full snapshots include timing state and are not
  byte-stable across runs). Dump only the game variables you mean to
  compare (e.g. `$0E20-$0E7F` for dodge, `$0002-$008F` for
  starsystemrescue); uninitialized RAM and VICE's high color-RAM
  nibble otherwise create false diffs.
- **Screenshots:** use `screenshot` steps (monitor renderer, 384×272
  PAL) rather than desktop window grabs; they are pixel-stable when
  the game state is deterministic. `c64devk shot` still captures the
  window for quick visual inspection.
- **If a scenario fails to start:** check `pgrep x64sc` for a leaked
  emulator holding port 6510; verify the PRG exists and the symbols
  match it (`.sym`/`.lbl`); ensure `frame_label` exists in the symbol
  file; and confirm `--prg/--symbols` point at the intended build.
- **Frozen projects:** check `RELEASE.sha256` tools before/after QA;
  the commands never write PRG outputs, but `--prg` must reference the
  blessed binary, and `--build` must be avoided unless changing the
  game is the task.

## Final QA report format

When reporting a QA run, include:

- command(s) run, project/PRG (and sha256 if frozen), script path;
- scenario pass/fail per step, screenshot/snapshot comparison results
  (pixel/byte counts), profile min/avg/max vs budget, soak frames/
  chunks/state;
- any golden files created/updated and why;
- any environment caveats (leaked VICE, missing optional deps, timing
  notes) and exact reproduction command for any failure.
