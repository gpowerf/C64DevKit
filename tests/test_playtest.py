"""Tests for the playtest / QA automation helpers."""

from pathlib import Path

import pytest

from c64devk.playtest import (
    QAHarnessError, QAOptions, QAScript, _parse_hold_spec, _parse_key_spec,
    compare_memory, compare_png, discover_scripts, joystick_keys, load_script,
)


def test_load_script_scenarios_and_config(tmp_path):
    path = tmp_path / "qa.yaml"
    path.write_text(
        "frame_label: game_logic\n"
        "state_label: state\n"
        "play_value: 0\n"
        "scenarios:\n"
        "  - name: moves_left\n"
        "    steps:\n"
        "      - hold: {left: 5}\n"
        "      - check: {symbol: state, eq: 0}\n")
    script = load_script(path)
    assert isinstance(script, QAScript)
    assert script.config["frame_label"] == "game_logic"
    assert len(script.scenarios) == 1
    assert script.scenarios[0]["name"] == "moves_left"
    assert len(script.scenarios[0]["steps"]) == 2


def test_load_script_single_scenario(tmp_path):
    path = tmp_path / "single.yaml"
    path.write_text(
        "name: smoke\n"
        "steps:\n"
        "  - advance: 3\n")
    script = load_script(path)
    assert script.config == {}
    assert len(script.scenarios) == 1
    assert script.scenarios[0]["name"] == "smoke"


def test_load_script_errors(tmp_path):
    bad = tmp_path / "bad.yaml"
    bad.write_text("scenarios: nope\n")
    with pytest.raises(QAHarnessError):
        load_script(bad)
    empty = tmp_path / "empty.yaml"
    empty.write_text("foo: bar\n")
    with pytest.raises(QAHarnessError):
        load_script(empty)


def test_joystick_keys_mapping_and_validation():
    assert joystick_keys("left") == ["a"]
    assert joystick_keys(["up", "fire"]) == ["w", "z"]
    with pytest.raises(QAHarnessError):
        joystick_keys("jump")


def test_parse_hold_spec():
    assert _parse_hold_spec({"buttons": ["left", "fire"], "frames": 8}) == (
        ["left", "fire"], 8)
    assert _parse_hold_spec({"left": 12}) == (["left"], 12)
    assert _parse_hold_spec({"left": 4, "right": 4, "frames": 4}) == (
        ["left", "right"], 4)
    with pytest.raises(QAHarnessError):
        _parse_hold_spec({"left": 4, "right": 8})
    with pytest.raises(QAHarnessError):
        _parse_hold_spec({})


def test_parse_key_spec():
    assert _parse_key_spec("key", "space") == (["space"], 1)
    assert _parse_key_spec("keys", {"keys": ["p", "return"], "frames": 4}) == (
        ["p", "return"], 4)
    assert _parse_key_spec("key", {"key": "space"}) == (["space"], 1)
    with pytest.raises(QAHarnessError):
        _parse_key_spec("key", {"frames": 2})


def test_discover_scripts_qa_and_spec(tmp_path):
    qa = tmp_path / "qa"
    qa.mkdir()
    (qa / "b.yaml").write_text("steps: []\n")
    (qa / "a.yml").write_text("steps: []\n")
    spec = tmp_path / "spec"
    spec.mkdir()
    (spec / "playtest.yaml").write_text("steps: []\n")
    found = [p.relative_to(tmp_path).as_posix() for p in discover_scripts(tmp_path)]
    assert found == ["qa/a.yml", "qa/b.yaml", "spec/playtest.yaml"]


def test_compare_memory_masks_color_ram_high_nibble():
    actual = bytes([0x01, 0xAB, 0x03])
    golden = bytes([0x01, 0x0B, 0x03])
    start = 0xD801
    ok, lines = compare_memory(actual, golden, start)
    assert ok and lines == []


def test_compare_memory_reports_diffs():
    actual = bytes([0x00, 0x22, 0x33])
    golden = bytes([0x00, 0x11, 0x33])
    ok, lines = compare_memory(actual, golden, 0x0C00)
    assert not ok
    assert any("$0C01" in line and "golden $11" in line and "got $22" in line
               for line in lines)
    ok, lines = compare_memory(b"\x00", b"\x00\x01", 0x0C00)
    assert not ok and "size mismatch" in lines[0]


def _png(path: Path, color):
    from PIL import Image
    Image.new("RGB", (4, 4), color).save(path)


def test_compare_png_identical_and_threshold(tmp_path):
    a = tmp_path / "a.png"
    b = tmp_path / "b.png"
    c = tmp_path / "c.png"
    _png(a, (10, 20, 30))
    _png(b, (10, 20, 30))
    _png(c, (10, 20, 31))
    ok, detail = compare_png(a, b)
    assert ok and "0/16" in detail
    ok, detail = compare_png(a, c)
    assert not ok and "16/16" in detail
    diff = tmp_path / "diff.png"
    ok, _ = compare_png(a, c, threshold=1.0, diff_path=diff)
    assert ok and diff.exists()
    ok, detail = compare_png(a, c, threshold=0.5)
    assert not ok
