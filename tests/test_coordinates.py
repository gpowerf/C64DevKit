"""Tests for sprite coordinate-space handling (screen vs raw VIC)."""

from c64devk.codegen import generate_assembly
from c64devk.spec_parser import (
    Action,
    BehaviorDef,
    ProjectSpec,
    ScreenConfig,
    SpriteDef,
    SCREEN_SPRITE_ORIGIN_X,
    SCREEN_SPRITE_ORIGIN_Y,
)
from c64devk.cli import _validate_spec
from c64devk.test_runner import _exec_check, TestResult


def _spec_with_sprites(coordinate_space="screen", sprites=None):
    spec = ProjectSpec(name="test")
    spec.screen = ScreenConfig(coordinate_space=coordinate_space)
    spec.sprites = sprites or [SpriteDef(name="player", index=0, x=160, y=120)]
    return spec


def test_screen_config_default_and_parse():
    assert ScreenConfig().coordinate_space == "screen"
    assert ScreenConfig.from_dict({"coordinate_space": "vic"}).coordinate_space == "vic"
    assert ScreenConfig.from_dict({"coordinate_space": "SCREEN"}).coordinate_space == "screen"


def test_validation_uses_coordinate_space_bounds():
    spec = _spec_with_sprites(
        "screen",
        [SpriteDef(name="edge", index=0, x=319, y=199, color=7)],
    )
    assert _validate_spec(spec) == []

    spec.sprites[0].x = 320
    spec.sprites[0].y = 200
    errors = _validate_spec(spec)
    assert any("x=320" in e and "0-319" in e for e in errors)
    assert any("y=200" in e and "0-199" in e for e in errors)

    spec.screen.coordinate_space = "vic"
    spec.sprites[0].x = 511
    spec.sprites[0].y = 255
    assert _validate_spec(spec) == []

    spec.sprites[0].x = 512
    spec.sprites[0].y = 256
    errors = _validate_spec(spec)
    assert any("x=512" in e and "0-511" in e for e in errors)
    assert any("y=256" in e and "0-255" in e for e in errors)

    spec.screen.coordinate_space = "screen-ish"
    errors = _validate_spec(spec)
    assert any("coordinate_space" in e for e in errors)


def test_screen_init_literals_add_origin_and_msb():
    spec = _spec_with_sprites(
        "screen",
        [
            SpriteDef(name="player", index=0, x=160, y=120, color=7),
            SpriteDef(name="far", index=1, x=300, y=199, color=2),
        ],
    )
    asm = generate_assembly(spec)
    init = asm.split("init_sprites:", 1)[1].split("\t+c64_sprite_enable_all", 1)[0]
    assert "lda #<184" in init          # 160 + 24
    assert "sta $D000" in init
    assert "lda #<170" in init          # 120 + 50
    assert "sta $D001" in init
    assert "and #$FE" in init           # sprite 0 MSB cleared
    assert "lda #<68" in init           # (300 + 24) & 0xFF
    assert "sta $D002" in init
    assert "lda #<249" in init          # 199 + 50
    assert "sta $D003" in init
    assert "ora #$02" in init           # sprite 1 MSB set


def test_vic_init_literals_stay_raw():
    spec = _spec_with_sprites(
        "vic",
        [
            SpriteDef(name="player", index=0, x=160, y=120, color=7),
            SpriteDef(name="far", index=1, x=300, y=200, color=2),
        ],
    )
    asm = generate_assembly(spec)
    init = asm.split("init_sprites:", 1)[1].split("\t+c64_sprite_enable_all", 1)[0]
    assert "lda #<160" in init
    assert "lda #<120" in init
    assert "lda #<44" in init           # 300 low byte
    assert "lda #<200" in init
    assert "ora #$02" in init


def test_set_sprite_pos_screen_literals():
    spec = _spec_with_sprites()
    spec.behaviors = [BehaviorDef(
        name="reset", type="on_frame",
        actions=[Action("set_sprite_pos", {"sprite": "player", "x": 300, "y": 100})],
    )]
    asm = generate_assembly(spec)
    handler = asm.split("Behavior: reset", 1)[1].split("behaviors_update", 1)[0]
    assert "lda #<68" in handler
    assert "sta $D000" in handler
    assert "ora #$01" in handler
    assert "lda #<150" in handler
    assert "sta $D001" in handler


def test_set_sprite_pos_variable_screen_adds_origin():
    spec = _spec_with_sprites()
    spec.behaviors = [BehaviorDef(
        name="reset", type="on_frame",
        actions=[Action("set_sprite_pos", {"sprite": "player", "x": "px", "y": "py"})],
    )]
    asm = generate_assembly(spec)
    handler = asm.split("Behavior: reset", 1)[1].split("behaviors_update", 1)[0]
    assert "lda px" in handler
    assert f"adc #${SCREEN_SPRITE_ORIGIN_X:02X}" in handler
    assert "lda py" in handler
    assert f"adc #${SCREEN_SPRITE_ORIGIN_Y:02X}" in handler
    assert "ora #$01" in handler
    assert "and #$FE" in handler


def test_update_sprite_uses_screen_bounds_and_msb():
    spec = _spec_with_sprites()
    spec.behaviors = [BehaviorDef(
        name="move", type="on_frame",
        actions=[Action("update_sprite", {"sprite": "player"})],
    )]
    asm = generate_assembly(spec)
    move = asm.split("Behavior: move", 1)[1].split("behaviors_update", 1)[0]
    assert f"cmp #${SCREEN_SPRITE_ORIGIN_Y:02X}" in move      # min Y raw 50
    assert "cmp #$F9" in move                                  # max Y raw 249
    assert f"cmp #${SCREEN_SPRITE_ORIGIN_X:02X}" in move      # min X raw 24
    assert "cmp #$57" in move                                  # max X raw 343 low byte
    assert "sta $d010" in move                                 # MSB updates
    assert "dec $D000" in move
    assert "inc $D000" in move


def test_sprite_x_y_assertions_report_screen_space():
    class FakeMonitor:
        def __init__(self):
            self.mem = {
                0xD000: 0xB8,   # player raw low X = 184 -> screen 160
                0xD001: 0xAA,   # player raw Y = 170 -> screen 120
            }

        def peek(self, addr, size=1):
            if addr == 0xD010:
                return 0
            return self.mem.get(addr, 0)

    spec = _spec_with_sprites("screen")
    result = TestResult(test_name="coords")
    _exec_check(FakeMonitor(), {}, {"what": "sprite_x", "index": 0, "eq": 160}, result, spec)
    _exec_check(FakeMonitor(), {}, {"what": "sprite_y", "index": 0, "eq": 120}, result, spec)
    assert result.passed, result.failures

    spec.screen.coordinate_space = "vic"
    result = TestResult(test_name="raw")
    _exec_check(FakeMonitor(), {}, {"what": "sprite_x", "index": 0, "eq": 184}, result, spec)
    _exec_check(FakeMonitor(), {}, {"what": "sprite_y", "index": 0, "eq": 170}, result, spec)
    assert result.passed, result.failures
