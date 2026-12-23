"""Playtest / QA automation: scripted input, golden frames, snapshots.

Runs VICE inside an isolated Xvfb display and drives it through the
remote monitor.  Input is injected with XTEST into the isolated display
only — the user's desktop, keyboard focus and X server are never
touched.  Screen state is stepped one frame at a time at a breakpoint
(frame label), so input timing, screenshots and memory snapshots are
deterministic and independent of host load.
"""

from __future__ import annotations

import os
import random
import shutil
import signal
import subprocess
import sys
import tempfile
import time
from dataclasses import dataclass, field
from pathlib import Path

import yaml

from .spec_parser import SCREEN_SPRITE_ORIGIN_X, SCREEN_SPRITE_ORIGIN_Y
from .test_runner import Assertion, _parse_addr
from .vice_bridge import (
    ViceMonitor, launch_qa, parse_symbols, _read_init_from_prg,
)

PAL_FRAME_CYCLES = 63 * 312
NTSC_FRAME_CYCLES = 65 * 263

JOYSTICK_KEYMAP = {
    "up":    ("w", "KeySet1North", 119),
    "down":  ("s", "KeySet1South", 115),
    "left":  ("a", "KeySet1West",  97),
    "right": ("d", "KeySet1East",  100),
    "fire":  ("z", "KeySet1Fire",  122),
}
JOYSTICK_KEYS = {name: spec[0] for name, spec in JOYSTICK_KEYMAP.items()}

KEY_ALIASES = {
    "enter": "Return",
    "return": "Return",
    "space": "space",
    "esc": "Escape",
    "escape": "Escape",
    "del": "Delete",
    "tab": "Tab",
    "runstop": "Escape",
    "shift": "Shift_L",
    "ctrl": "Control_L",
}


class QAHarnessError(RuntimeError):
    """Raised when the QA harness cannot run a step."""


# ---------------------------------------------------------------------------
# Isolated X display + XTEST input
# ---------------------------------------------------------------------------

class IsolatedDisplay:
    """Start a private Xvfb display so QA input never reaches the desktop."""

    def __init__(self):
        self.name: str | None = None
        self.proc: subprocess.Popen | None = None

    def __enter__(self) -> str:
        if shutil.which("Xvfb") is None:
            raise QAHarnessError(
                "Xvfb not found — QA runs need an isolated X display "
                "(install xvfb; never inject input into the live desktop)")
        for num in range(90, 130):
            if Path(f"/tmp/.X11-unix/X{num}").exists() or Path(f"/tmp/.X{num}-lock").exists():
                continue
            proc = subprocess.Popen(
                ["Xvfb", f":{num}", "-screen", "0", "1024x768x24", "-nolisten", "tcp"],
                stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
                start_new_session=True)
            deadline = time.time() + 3.0
            while time.time() < deadline:
                if Path(f"/tmp/.X11-unix/X{num}").exists():
                    self.name = f":{num}"
                    self.proc = proc
                    return self.name
                if proc.poll() is not None:
                    break
                time.sleep(0.05)
            try:
                proc.kill()
                proc.wait(timeout=1)
            except Exception:
                pass
        raise QAHarnessError("could not start a private Xvfb display")

    def __exit__(self, *exc) -> None:
        if self.proc and self.proc.poll() is None:
            try:
                os.killpg(os.getpgid(self.proc.pid), signal.SIGTERM)
                self.proc.wait(timeout=3)
            except Exception:
                try:
                    self.proc.kill()
                except Exception:
                    pass
        self.proc = None
        self.name = None


class InputInjector:
    """Focus the isolated VICE window and send XTEST input via xdotool.

    xdotool runs with DISPLAY pointed at the private Xvfb server, so it
    never touches the user's desktop or keyboard focus.  xdotool is used
    rather than raw Xlib XTEST because it resolves keysym shift levels
    (e.g. KP_4 needs NumLock, which is what VICE's numpad joystick
    layout listens for).
    """

    def __init__(self, display_name: str, pid: int):
        if shutil.which("xdotool") is None:
            raise QAHarnessError(
                "xdotool is required for playtest input injection")
        try:
            from Xlib import X, XK, display as xdisplay
            from Xlib.ext import xtest
        except ImportError as exc:
            raise QAHarnessError(
                "python-xlib is required for playtest input injection "
                "(pip install python-xlib)") from exc
        self._X, self._XK, self._xtest = X, XK, xtest
        self.disp = xdisplay.Display(display_name)
        self.env = dict(os.environ, DISPLAY=display_name)
        self.down: list[str] = []
        self._codes: dict[str, int | None] = {}
        self.wid = self._find_vice_window(pid)
        self._run(["windowfocus", "--sync", self.wid])
        time.sleep(0.15)

    def _run(self, args: list[str], check: bool = False) -> subprocess.CompletedProcess:
        proc = subprocess.run(["xdotool", *args], env=self.env,
                              capture_output=True, text=True, timeout=5)
        if check and proc.returncode != 0:
            raise QAHarnessError(
                f"xdotool {' '.join(args)} failed: {proc.stderr.strip()}")
        return proc

    def _find_vice_window(self, pid: int) -> str:
        out = self._run(["search", "--onlyvisible", "--pid", str(pid), "--class", "x64sc"])
        ids = [x for x in out.stdout.split() if x.strip().isdigit()]
        if not ids:
            out = self._run(["search", "--onlyvisible", "--class", "x64sc"])
            ids = [x for x in out.stdout.split() if x.strip().isdigit()]
        if not ids:
            raise QAHarnessError("could not find the VICE window on the isolated display")
        best, best_area = None, -1
        for wid in ids:
            geo = self._run(["getwindowgeometry", "--shell", wid]).stdout
            values = dict(line.split("=", 1) for line in geo.splitlines() if "=" in line)
            area = int(values.get("WIDTH", 0)) * int(values.get("HEIGHT", 0))
            if area > best_area:
                best, best_area = wid, area
        return best

    def _keysym(self, name: str) -> str:
        return KEY_ALIASES.get(name.lower(), name)

    def _simple_keycode(self, name: str) -> int | None:
        if name in self._codes:
            return self._codes[name]
        keysym = self._XK.string_to_keysym(self._keysym(name))
        code = self.disp.keysym_to_keycode(keysym) if keysym else 0
        simple = code if (code and self.disp.keycode_to_keysym(code, 0) == keysym) else None
        self._codes[name] = simple
        return simple

    def press(self, names: list[str]) -> None:
        changed = False
        for name in names:
            if name in self.down:
                continue
            code = self._simple_keycode(name)
            if code:
                self._xtest.fake_input(self.disp, self._X.KeyPress, code)
                self.disp.sync()
            else:
                self._run(["keydown", self._keysym(name)], check=True)
            self.down.append(name)
            changed = True
            time.sleep(0.03)
        if changed:
            time.sleep(0.05)

    def release(self, names: list[str]) -> None:
        for name in reversed(list(names)):
            if name not in self.down:
                continue
            code = self._simple_keycode(name)
            if code:
                self._xtest.fake_input(self.disp, self._X.KeyRelease, code)
                self.disp.sync()
            else:
                self._run(["keyup", self._keysym(name)])
            self.down.remove(name)
            time.sleep(0.03)
        time.sleep(0.03)

    def release_all(self) -> None:
        if self.down:
            self.release(list(self.down))

    def close(self) -> None:
        try:
            self.release_all()
        except Exception:
            pass
        try:
            self.disp.close()
        except Exception:
            pass

def joystick_keys(buttons) -> list[str]:
    if isinstance(buttons, str):
        buttons = [buttons]
    if not isinstance(buttons, (list, tuple)):
        raise QAHarnessError("joystick buttons must be a name or a list")
    keys = []
    for b in buttons:
        name = str(b).lower()
        if name not in JOYSTICK_KEYS:
            raise QAHarnessError(
                f"unknown joystick button '{b}' "
                f"(expected {', '.join(JOYSTICK_KEYS)})")
        key = JOYSTICK_KEYS[name]
        if key not in keys:
            keys.append(key)
    return keys


# ---------------------------------------------------------------------------
# Script parsing
# ---------------------------------------------------------------------------

@dataclass
class QAScript:
    path: Path
    config: dict
    scenarios: list[dict]


def load_script(path: Path) -> QAScript:
    try:
        data = yaml.safe_load(path.read_text()) or {}
    except yaml.YAMLError as exc:
        raise QAHarnessError(f"invalid YAML in {path}: {exc}") from exc
    if not isinstance(data, dict):
        raise QAHarnessError(f"{path}: top level must be a mapping")
    if "scenarios" in data:
        scenarios = data.get("scenarios") or []
        config = {k: v for k, v in data.items() if k != "scenarios"}
    elif "steps" in data:
        scenarios = [data]
        config = {}
    else:
        raise QAHarnessError(f"{path}: expected 'scenarios' or 'steps'")
    if not isinstance(scenarios, list):
        raise QAHarnessError(f"{path}: 'scenarios' must be a list")
    for i, sc in enumerate(scenarios):
        if not isinstance(sc, dict):
            raise QAHarnessError(f"{path}: scenario {i + 1} must be a mapping")
    return QAScript(path=path, config=config, scenarios=scenarios)


def discover_scripts(project: Path) -> list[Path]:
    found: list[Path] = []
    qa_dir = project / "qa"
    if qa_dir.is_dir():
        found.extend(sorted(list(qa_dir.glob("*.yaml")) + list(qa_dir.glob("*.yml"))))
    for name in ("spec/playtest.yaml", "spec/playtests.yaml", "spec/qa.yaml"):
        p = project / name
        if p.exists():
            found.append(p)
    return found


def scenario_setting(global_config: dict, scenario: dict, key: str, default=None):
    if key in scenario:
        return scenario[key]
    return global_config.get(key, default)


# ---------------------------------------------------------------------------
# Build resolution
# ---------------------------------------------------------------------------

def resolve_prg(project: Path, prg_override: str | None = None,
                symbols_override: str | None = None) -> tuple[Path, dict[str, int]]:
    project = project.resolve()
    if prg_override:
        prg = Path(prg_override)
        if not prg.is_absolute():
            prg = project / prg
    elif (project / "c64devk.yaml").exists():
        from .spec_parser import ProjectSpec
        from .config import get_output_build_dir
        spec = ProjectSpec.from_dir(project)
        prg = get_output_build_dir(project) / spec.output
    else:
        candidates = []
        for d in ("build", "output/build"):
            if (project / d).is_dir():
                candidates.extend(sorted((project / d).glob("*.prg")))
        if not candidates:
            raise QAHarnessError(f"no PRG found under '{project}' — build first or pass --prg")
        if len(candidates) > 1:
            named = [p for p in candidates if p.stem == project.name]
            if len(named) == 1:
                candidates = named
            else:
                raise QAHarnessError(
                    "multiple PRGs found; pass --prg: "
                    + ", ".join(str(p) for p in candidates))
        prg = candidates[0]

    if not prg.exists():
        raise QAHarnessError(
            f"PRG not found at '{prg}' — build it first (QA never rebuilds "
            "frozen binaries implicitly) or pass --build")

    sym_path: Path | None = None
    if symbols_override:
        sym_path = Path(symbols_override)
        if not sym_path.is_absolute():
            sym_path = project / sym_path
        if not sym_path.exists():
            raise QAHarnessError(f"symbols file not found: '{sym_path}'")
    else:
        for ext in (".sym", ".lbl"):
            cand = prg.with_suffix(ext)
            if cand.exists():
                sym_path = cand
                break
    return prg, parse_symbols(sym_path) if sym_path else {}


# ---------------------------------------------------------------------------
# Golden image / memory comparison
# ---------------------------------------------------------------------------

def compare_png(actual_path: Path, golden_path: Path, threshold: float = 0.0,
                diff_path: Path | None = None) -> tuple[bool, str]:
    try:
        from PIL import Image
        import numpy as np
    except ImportError as exc:
        raise QAHarnessError(
            "screenshot comparison needs Pillow and numpy "
            "(pip install pillow numpy)") from exc

    a_img = Image.open(actual_path).convert("RGB")
    g_img = Image.open(golden_path).convert("RGB")
    if a_img.size != g_img.size:
        return False, f"size mismatch: got {a_img.size}, golden {g_img.size}"
    a = np.asarray(a_img)
    g = np.asarray(g_img)
    changed_mask = np.any(a != g, axis=2)
    changed = int(changed_mask.sum())
    total = int(changed_mask.size)
    fraction = changed / total if total else 0.0
    max_channel = int(np.abs(a.astype(int) - g.astype(int)).max()) if total else 0
    if diff_path is not None:
        diff_path.parent.mkdir(parents=True, exist_ok=True)
        canvas = (g.astype(int) // 4).astype(np.uint8)
        canvas[changed_mask] = (255, 0, 0)
        Image.fromarray(canvas).save(diff_path)
    passed = fraction <= threshold
    detail = (f"{changed}/{total} pixels differ ({fraction * 100:.3f}%), "
              f"max channel delta {max_channel}")
    return passed, detail


def compare_memory(actual: bytes, golden: bytes, start: int,
                   max_diffs: int = 12) -> tuple[bool, list[str]]:
    if len(actual) != len(golden):
        return False, [f"size mismatch: got {len(actual)} bytes, golden {len(golden)}"]
    diffs: list[str] = []
    count = 0
    for offset, (a, g) in enumerate(zip(actual, golden)):
        addr = start + offset
        if 0xD800 <= addr <= 0xDBFF:
            a &= 0x0F
            g &= 0x0F
        if a != g:
            count += 1
            if len(diffs) < max_diffs:
                diffs.append(
                    f"${addr:04X}: golden ${g:02X}, got ${a:02X}")
    if count == 0:
        return True, []
    lines = [f"{count} byte(s) differ"] + diffs
    if count > len(diffs):
        lines.append(f"... and {count - len(diffs)} more")
    return False, lines


# ---------------------------------------------------------------------------
# Session
# ---------------------------------------------------------------------------

@dataclass
class QAOptions:
    update_golden: bool = False
    threshold: float = 0.0
    golden_dir: Path | None = None
    artifacts_dir: Path | None = None
    frame_timeout: float = 8.0
    script_stem: str = ""


class QASession:
    """A live VICE instance on an isolated display with frame stepping."""

    def __init__(self, prg: Path, symbols: dict[str, int], config: dict,
                 options: QAOptions):
        self.prg = prg
        self.symbols = symbols
        self.config = config
        self.options = options
        self.proc: subprocess.Popen | None = None
        self.monitor: ViceMonitor | None = None
        self.injector: InputInjector | None = None
        self.display: IsolatedDisplay | None = None

        self.splash_label = config.get("splash_label")
        self.start_mode = str(config.get("start", "play"))
        if config.get("frame_label"):
            self.frame_label = config["frame_label"]
        elif self.start_mode == "splash" and self.splash_label in self.symbols:
            self.frame_label = self.splash_label
        else:
            self.frame_label = self._default_frame_label()
        self.state_label = config.get("state_label")
        self.play_value = config.get("play_value", 0)
        self.coordinate_space = config.get("coordinate_space", "screen")
        self.state_max = int(config.get("state_max", 15))
        self._validate_labels()

    def _default_frame_label(self) -> str:
        for name in ("game_logic", "main_loop"):
            if name in self.symbols:
                return name
        raise QAHarnessError(
            "no frame label found — set frame_label in the QA script "
            "(symbols need 'game_logic' or 'main_loop')")

    def _validate_labels(self) -> None:
        if self.frame_label not in self.symbols:
            raise QAHarnessError(f"frame_label '{self.frame_label}' not in symbols")
        if self.splash_label and self.splash_label not in self.symbols:
            raise QAHarnessError(f"splash_label '{self.splash_label}' not in symbols")
        if self.state_label and self.state_label not in self.symbols:
            raise QAHarnessError(f"state_label '{self.state_label}' not in symbols")
        if self.start_mode != "splash" and self.splash_label and not self.state_label:
            raise QAHarnessError(
                "splash_label is set but state_label is missing — "
                "cannot leave the splash deterministically")

    def addr(self, label: str) -> int:
        if label not in self.symbols:
            raise QAHarnessError(f"unknown symbol '{label}'")
        return self.symbols[label]

    def __enter__(self) -> "QASession":
        self.display = IsolatedDisplay()
        display_name = self.display.__enter__()
        try:
            entry = _read_init_from_prg(self.prg)
            for attempt in range(3):
                proc = launch_qa(self.prg, display=display_name)
                if proc is None:
                    raise QAHarnessError("VICE failed to start")
                mon = ViceMonitor()
                if not mon.connect(timeout=8.0):
                    mon.kill_vice(proc)
                    continue
                if not mon.run_until_break(entry, timeout=10.0):
                    mon.kill_vice(proc)
                    continue
                self._configure_joystick(mon)
                ready_label = self.splash_label if self.splash_label else self.frame_label
                ok = mon.run_until_break(self.symbols[ready_label], timeout=8.0)
                if ok:
                    self.proc = proc
                    self.monitor = mon
                    break
                mon.kill_vice(proc)
            if self.proc is None or self.monitor is None:
                raise QAHarnessError("VICE did not reach the startup breakpoint after 3 attempts")
            self._enter_start_state()
            self.injector = InputInjector(display_name, self.proc.pid)
            return self
        except Exception:
            self._teardown()
            raise

    @staticmethod
    def _configure_joystick(mon: ViceMonitor) -> None:
        for key, resource, keysym in JOYSTICK_KEYMAP.values():
            mon.send(f'resourceset "{resource}" "{keysym}"')

    def _enter_start_state(self) -> None:
        mon = self.monitor
        if self.start_mode == "splash":
            return
        if self.state_label and self.play_value is not None:
            state_addr = self.addr(self.state_label)
            if self.splash_label:
                mon.poke(state_addr, int(self.play_value))
                mon.run_until_break(self.addr(self.frame_label), timeout=8.0)
            else:
                if mon.peek(state_addr) != int(self.play_value):
                    mon.poke(state_addr, int(self.play_value))
                mon.run_until_break(self.addr(self.frame_label), timeout=8.0)

    def _teardown(self) -> None:
        if self.injector:
            self.injector.close()
            self.injector = None
        if self.monitor:
            self.monitor.kill_vice(self.proc)
            self.monitor = None
        self.proc = None
        if self.display:
            self.display.__exit__(None, None, None)
            self.display = None

    def __exit__(self, *exc) -> None:
        self._teardown()

    def step_frames(self, count: int) -> None:
        if count <= 0:
            return
        addr = self.addr(self.frame_label)
        if not self.monitor.run_until_break(
                addr, timeout=self.options.frame_timeout,
                ignore_hits=count - 1):
            raise QAHarnessError(
                f"frame breakpoint '{self.frame_label}' missed after "
                f"{count} frame(s) (game hung or crashed?)")

    def hold_keys(self, keys: list[str], frames: int) -> None:
        if frames <= 0:
            return
        self.injector.press(keys)
        try:
            self.step_frames(frames)
        finally:
            self.injector.release(keys)

    def hold_buttons(self, buttons: list[str], frames: int) -> None:
        self.hold_keys(joystick_keys(buttons), frames)

    def resolve_addr(self, params: dict) -> int:
        label = params.get("label", params.get("symbol", ""))
        if label:
            return self.addr(str(label))
        return _parse_addr(params.get("addr", params.get("address", 0)), self.symbols)

    def check_assertion(self, params: dict) -> tuple[bool, str]:
        what = str(params.get("what", "memory"))
        if what == "crash":
            label = self.state_label or "state"
            if label not in self.symbols:
                return False, f"crash check: no '{label}' symbol"
            val = self.monitor.peek(self.symbols[label], 1)
            if val > self.state_max or val == 0xFF:
                return False, f"CRASH: {label}={val} (max {self.state_max})"
            return True, f"{label}={val}"
        params = dict(params)
        if "symbol" in params and "label" not in params:
            params["label"] = params.pop("symbol")
        assertion = Assertion.from_dict(params, self.coordinate_space)
        if assertion.what == "sprite_x":
            idx = assertion.sprite_index
            low = self.monitor.peek(0xD000 + idx * 2)
            msb = (self.monitor.peek(0xD010) >> idx) & 1
            raw = low | (msb << 8)
            origin = SCREEN_SPRITE_ORIGIN_X if self.coordinate_space == "screen" else 0
            value = raw - origin
        elif assertion.what == "sprite_y":
            idx = assertion.sprite_index
            raw = self.monitor.peek(0xD001 + idx * 2)
            origin = SCREEN_SPRITE_ORIGIN_Y if self.coordinate_space == "screen" else 0
            value = raw - origin
        else:
            addr = self.resolve_addr(params) if (
                params.get("label") or params.get("symbol") or
                "addr" in params or "address" in params) else assertion.addr
            value = self.monitor.peek(addr, assertion.size)
        if assertion.check(value):
            return True, f"{assertion.describe()} (got {value})"
        return False, f"{assertion.describe()}: got {value}"


# ---------------------------------------------------------------------------
# Scenario runner
# ---------------------------------------------------------------------------

@dataclass
class StepResult:
    ok: bool
    label: str
    detail: str = ""


def _parse_hold_spec(spec) -> tuple[list[str], int]:
    if not isinstance(spec, dict):
        raise QAHarnessError("hold expects a mapping like {buttons: [left], frames: 10} or {left: 10}")
    if "buttons" in spec:
        buttons = spec["buttons"]
        frames = int(spec.get("frames", 1))
        return (buttons if isinstance(buttons, list) else [buttons]), frames
    items = [(k, v) for k, v in spec.items() if k not in ("frames",)]
    if not items:
        raise QAHarnessError("hold needs buttons")
    frames = spec.get("frames")
    if frames is None:
        vals = [int(v) for _, v in items]
        if len(set(vals)) != 1:
            raise QAHarnessError("hold buttons must use the same frame count (or add frames:)")
        frames = vals[0]
    return [k for k, _ in items], int(frames)


def _parse_key_spec(step_key: str, spec) -> tuple[list[str], int]:
    if isinstance(spec, str):
        return [spec], 1
    if not isinstance(spec, dict):
        raise QAHarnessError(f"{step_key} expects a key name or mapping")
    raw_keys = spec.get("keys", spec.get("key"))
    if raw_keys is None:
        raise QAHarnessError(f"{step_key} needs 'key' or 'keys'")
    keys = raw_keys if isinstance(raw_keys, list) else [raw_keys]
    return [str(k) for k in keys], int(spec.get("frames", 1))


def _golden_path(session: QASession, scenario_name: str, name: str, ext: str) -> Path:
    if session.options.golden_dir:
        base = session.options.golden_dir
    else:
        project = _project_from_prg(session.prg)
        base = project / "qa" / "golden"
    return base / scenario_name / f"{name}{ext}"


def _artifact_path(session: QASession, scenario_name: str, name: str, ext: str) -> Path:
    if session.options.artifacts_dir:
        base = session.options.artifacts_dir
    else:
        project = _project_from_prg(session.prg)
        base = project / "qa" / "artifacts"
    return base / scenario_name / f"{name}{ext}"


def _project_from_prg(prg: Path) -> Path:
    p = prg.resolve()
    if p.parent.name == "build" and p.parent.parent.name == "output":
        return p.parent.parent.parent
    if p.parent.name == "build":
        return p.parent.parent
    return p.parent


def run_scenario(session: QASession, scenario: dict, index: int = 0,
                 script_stem: str = "") -> list[StepResult]:
    name = str(scenario.get("name") or f"scenario_{index + 1}")
    steps = scenario.get("steps") or []
    if not isinstance(steps, list):
        raise QAHarnessError(f"scenario '{name}': steps must be a list")
    results: list[StepResult] = []
    print(f"  scenario: {name}")
    for step_no, step in enumerate(steps, 1):
        if not isinstance(step, dict):
            raise QAHarnessError(f"{name} step {step_no}: step must be a mapping")
        for kind, value in step.items():
            try:
                label, detail, ok = _run_step(session, name, kind, value)
            except QAHarnessError as exc:
                ok, label, detail = False, f"{kind}", str(exc)
            results.append(StepResult(ok, f"{step_no}. {label}", detail))
            mark = "✓" if ok else "✗"
            print(f"    {mark} {label}" + (f" — {detail}" if detail else ""))
            if not ok:
                print(f"  FAIL {name} (stopped at step {step_no})")
                return results
    passed = all(r.ok for r in results)
    print(f"  {'PASS' if passed else 'FAIL'} {name}")
    return results


def _run_step(session: QASession, scenario_name: str, kind: str,
              value) -> tuple[str, str, bool]:
    if kind in ("advance", "wait"):
        frames = int(value)
        session.step_frames(frames)
        return f"wait {frames} frames", "", True

    if kind == "hold":
        buttons, frames = _parse_hold_spec(value)
        session.hold_buttons(buttons, frames)
        return f"hold {', '.join(str(b) for b in buttons)} for {frames} frames", "", True

    if kind == "joystick":
        if isinstance(value, dict):
            buttons = value.get("buttons", value.get("button"))
            frames = int(value.get("frames", 1))
        else:
            buttons, frames = value, 1
        if buttons is None:
            raise QAHarnessError("joystick needs 'buttons'")
        if isinstance(buttons, str):
            buttons = [buttons]
        session.hold_buttons(buttons, frames)
        return f"joystick {', '.join(str(b) for b in buttons)} for {frames} frames", "", True

    if kind in ("key", "keys"):
        keys, frames = _parse_key_spec(kind, value)
        session.hold_keys(keys, frames)
        return f"key {', '.join(keys)} for {frames} frames", "", True

    if kind == "poke":
        if not isinstance(value, dict):
            raise QAHarnessError("poke expects {label|addr, value}")
        addr = session.resolve_addr(value)
        val = int(value.get("value", 0))
        size = int(value.get("size", 1))
        if size == 2:
            session.monitor.poke16(addr, val)
        else:
            session.monitor.poke(addr, val & 0xFF)
        return f"poke ${addr:04X} = {val}", "", True

    if kind in ("check", "assert"):
        if not isinstance(value, dict):
            raise QAHarnessError(f"{kind} expects a mapping")
        ok, detail = session.check_assertion(value)
        return f"{kind} {value}", detail, ok

    if kind == "screenshot":
        if isinstance(value, str):
            name = value
            compare = True
        elif isinstance(value, dict):
            name = str(value.get("name") or f"screenshot_{len(session.symbols)}")
            compare = bool(value.get("golden", True))
        else:
            raise QAHarnessError("screenshot expects a name or {name: ...}")
        actual = _artifact_path(session, scenario_name, name, ".png")
        if not session.monitor.screenshot_to(actual):
            raise QAHarnessError("VICE monitor screenshot failed")
        if not compare:
            return f"screenshot {name}", f"saved {actual}", True
        golden = _golden_path(session, scenario_name, name, ".png")
        if session.options.update_golden:
            golden.parent.mkdir(parents=True, exist_ok=True)
            shutil.copyfile(actual, golden)
            return f"screenshot {name}", f"golden updated -> {golden}", True
        if not golden.exists():
            return f"screenshot {name}", f"golden missing: {golden} (run with --update-golden)", False
        diff = _artifact_path(session, scenario_name, name, ".diff.png")
        ok, detail = compare_png(actual, golden, session.options.threshold, diff)
        if ok:
            try:
                diff.unlink()
            except OSError:
                pass
            return f"screenshot {name}", detail, True
        return f"screenshot {name}", f"{detail}; diff: {diff}", False

    if kind == "snapshot":
        if isinstance(value, str):
            raise QAHarnessError("snapshot expects {name, addr, size}")
        if not isinstance(value, dict) or "name" not in value:
            raise QAHarnessError("snapshot expects {name, addr, size}")
        name = str(value["name"])
        start = _parse_addr(value.get("addr", value.get("address", 0)), session.symbols)
        size = _parse_addr(value.get("size", 0), session.symbols)
        end = _parse_addr(value.get("end", 0), session.symbols) if "end" in value else None
        if end is not None:
            if end < start:
                raise QAHarnessError("snapshot end < start")
            size = end - start + 1
        if size <= 0:
            raise QAHarnessError("snapshot needs addr+size (or addr+end)")
        actual_path = _artifact_path(session, scenario_name, name, ".mem")
        actual_path.parent.mkdir(parents=True, exist_ok=True)
        tmp_path = actual_path.with_suffix(".vice")
        data = session.monitor.save_memory(tmp_path, start, start + size - 1)
        if len(data) != size:
            raise QAHarnessError(f"snapshot read {len(data)} bytes, expected {size}")
        actual_path.write_bytes(data)
        try:
            tmp_path.unlink()
        except OSError:
            pass
        golden = _golden_path(session, scenario_name, name, ".mem")
        if session.options.update_golden:
            golden.parent.mkdir(parents=True, exist_ok=True)
            golden.write_bytes(data)
            return f"snapshot {name}", f"golden updated -> {golden}", True
        if not golden.exists():
            return f"snapshot {name}", f"golden missing: {golden} (run with --update-golden)", False
        golden_data = golden.read_bytes()
        ok, lines = compare_memory(data, golden_data, start)
        if ok:
            return f"snapshot {name}", f"{size} bytes match ${start:04X}-${start + size - 1:04X}", True
        return f"snapshot {name}", "; ".join(lines), False

    raise QAHarnessError(f"unknown step type '{kind}'")


def run_playtest(project: Path, scripts: list[Path] | None = None,
                 prg_override: str | None = None,
                 symbols_override: str | None = None,
                 options: QAOptions | None = None,
                 build: bool = False) -> bool:
    project = project.resolve()
    if build:
        from .cli import cmd_build
        cmd_build(str(project))
    prg, symbols = resolve_prg(project, prg_override, symbols_override)
    if not symbols:
        raise QAHarnessError(
            f"no symbols file found next to {prg.name} (.sym or .lbl)")
    options = options or QAOptions()
    if not scripts:
        scripts = discover_scripts(project)
    if not scripts:
        raise QAHarnessError(
            f"no QA scripts found (looked in {project / 'qa'} and spec/playtest*.yaml)")
    print(f"Playtest: {project.name} ({prg.name}, {len(symbols)} symbols)")
    all_ok = True
    for script_path in scripts:
        script_path = Path(script_path).resolve()
        script = load_script(script_path)
        print(f"\nScript: {script_path.name}")
        for i, scenario in enumerate(script.scenarios):
            merged = dict(script.config)
            merged.update({k: v for k, v in scenario.items()
                           if k not in ("name", "steps")})
            name = str(scenario.get("name") or f"scenario_{i + 1}")
            try:
                with QASession(prg, symbols, merged, options) as session:
                    results = run_scenario(session, scenario, i, script_path.stem)
            except QAHarnessError as exc:
                print(f"  FAIL {name}: {exc}")
                all_ok = False
                continue
            if not results or not all(r.ok for r in results):
                all_ok = False
    print("\nPlaytest result:", "PASS" if all_ok else "FAIL")
    return all_ok


# ---------------------------------------------------------------------------
# Soak / fuzz
# ---------------------------------------------------------------------------

def run_soak(project: Path, prg_override: str | None = None,
             symbols_override: str | None = None,
             config: dict | None = None, seconds: float = 10.0,
             seed: int = 1, fuzz: bool = True,
             options: QAOptions | None = None,
             build: bool = False) -> bool:
    project = project.resolve()
    if build:
        from .cli import cmd_build
        cmd_build(str(project))
    prg, symbols = resolve_prg(project, prg_override, symbols_override)
    if not symbols:
        raise QAHarnessError(f"no symbols file next to {prg.name}")
    options = options or QAOptions()
    config = dict(config or {})
    config.setdefault("start", "play")
    rng = random.Random(seed)
    button_pool = ["up", "down", "left", "right"]
    with QASession(prg, symbols, config, options) as session:
        print(f"Soak: {project.name} for {seconds:.1f}s "
              f"({'fuzz seed ' + str(seed) if fuzz else 'idle'})")
        t0 = time.monotonic()
        frames = 0
        chunks = 0
        failures: list[str] = []
        last_buttons: list[str] = []
        try:
            while time.monotonic() - t0 < seconds:
                if fuzz:
                    buttons = []
                    for b in button_pool:
                        if rng.random() < 0.22:
                            buttons.append(b)
                    if rng.random() < 0.35:
                        buttons.append("fire")
                    if not buttons and rng.random() < 0.5:
                        buttons.append(rng.choice(button_pool))
                    chunk = rng.randint(4, 12)
                    last_buttons = buttons
                    if buttons:
                        session.hold_buttons(buttons, chunk)
                    else:
                        session.step_frames(chunk)
                else:
                    chunk = 10
                    session.step_frames(chunk)
                frames += chunk
                chunks += 1
                if session.state_label and session.state_label in symbols:
                    val = session.monitor.peek(symbols[session.state_label], 1)
                    if val > session.state_max or val == 0xFF:
                        failures.append(
                            f"state {session.state_label}={val} after "
                            f"{frames} frames (last input {last_buttons})")
                        break
        except QAHarnessError as exc:
            failures.append(f"{exc} (after {frames} frames, last input {last_buttons})")
        elapsed = time.monotonic() - t0
        state_val = None
        if session.state_label and session.state_label in symbols:
            try:
                state_val = session.monitor.peek(symbols[session.state_label], 1)
            except Exception:
                pass
        print(f"  frames={frames} chunks={chunks} elapsed={elapsed:.2f}s"
              + (f" state={state_val}" if state_val is not None else ""))
        if failures:
            for f in failures:
                print(f"  FAIL: {f}")
            print("Soak result: FAIL")
            return False
        print("Soak result: PASS")
        return True


# ---------------------------------------------------------------------------
# Cycle / frame profile
# ---------------------------------------------------------------------------

def run_profile(project: Path, prg_override: str | None = None,
                symbols_override: str | None = None,
                config: dict | None = None, frames: int = 60,
                label: str | None = None,
                from_label: str | None = None, to_label: str | None = None,
                options: QAOptions | None = None,
                build: bool = False) -> bool:
    project = project.resolve()
    if build:
        from .cli import cmd_build
        cmd_build(str(project))
    prg, symbols = resolve_prg(project, prg_override, symbols_override)
    if not symbols:
        raise QAHarnessError(f"no symbols file next to {prg.name}")
    options = options or QAOptions()
    config = dict(config or {})
    config.setdefault("start", "play")
    if frames <= 0:
        raise QAHarnessError("--frames must be > 0")

    with QASession(prg, symbols, config, options) as session:
        mon = session.monitor
        cycles: list[int] = []
        if from_label or to_label:
            if not (from_label and to_label):
                raise QAHarnessError("--from and --to must be used together")
            from_addr = session.addr(from_label)
            to_addr = session.addr(to_label)
            if not mon.run_until_break(from_addr, timeout=options.frame_timeout):
                raise QAHarnessError(f"could not park at '{from_label}'")
            for _ in range(2):
                if not mon.run_until_break(to_addr, timeout=options.frame_timeout):
                    raise QAHarnessError(f"warm-up missed '{to_label}'")
                if not mon.run_until_break(from_addr, timeout=options.frame_timeout):
                    raise QAHarnessError(f"warm-up missed '{from_label}'")
            for i in range(frames):
                mon.stopwatch_reset()
                if not mon.run_until_break(to_addr, timeout=options.frame_timeout):
                    raise QAHarnessError(
                        f"'{to_label}' breakpoint missed at sample {i + 1}/{frames}")
                cycles.append(mon.get_stopwatch())
                if i + 1 < frames:
                    if not mon.run_until_break(from_addr, timeout=options.frame_timeout):
                        raise QAHarnessError(
                            f"'{from_label}' breakpoint missed at sample {i + 1}/{frames}")
            mode = f"{from_label} -> {to_label}"
        else:
            lbl = label or session.frame_label
            addr = session.addr(lbl)
            if not mon.run_until_break(addr, timeout=options.frame_timeout):
                raise QAHarnessError(f"could not park at '{lbl}'")
            for _ in range(2):
                if not mon.run_until_break(addr, timeout=options.frame_timeout):
                    raise QAHarnessError(f"warm-up missed frame label '{lbl}'")
            mon.stopwatch_reset()
            prev = 0
            for i in range(frames):
                if not mon.run_until_break(addr, timeout=options.frame_timeout):
                    raise QAHarnessError(
                        f"frame label '{lbl}' missed at sample {i + 1}/{frames}")
                now = mon.get_stopwatch()
                cycles.append(max(0, now - prev))
                prev = now
            mode = f"period @ {lbl}"

        avg = sum(cycles) / len(cycles) if cycles else 0.0
        mn = min(cycles) if cycles else 0
        mx = max(cycles) if cycles else 0
        print(f"Profile: {project.name} ({mode}, {frames} samples)")
        print(f"  cycles: min={mn} avg={avg:.1f} max={mx} total={sum(cycles)}")
        print(f"  PAL frame budget : {PAL_FRAME_CYCLES} cycles "
              f"({avg / PAL_FRAME_CYCLES * 100:.1f}% of frame)")
        print(f"  NTSC frame budget: {NTSC_FRAME_CYCLES} cycles "
              f"({avg / NTSC_FRAME_CYCLES * 100:.1f}% of frame)")
        headroom = PAL_FRAME_CYCLES - avg
        if headroom >= 0:
            print(f"  PAL headroom: {headroom:.0f} cycles ({headroom / PAL_FRAME_CYCLES * 100:.1f}%)")
        else:
            print(f"  WARNING: over PAL budget by {-headroom:.0f} cycles")
        return True
