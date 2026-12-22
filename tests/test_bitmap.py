"""Tests for bitmap image conversion (c64devk image / bitmap module)."""

import re
import subprocess
from pathlib import Path

import pytest

np = pytest.importorskip("numpy")
PIL = pytest.importorskip("PIL")
from PIL import Image

from c64devk import bitmap

CLI = [str(Path(__file__).resolve().parent.parent / "bin" / "c64devk")]


def _run_cli(*argv: str, cwd: Path | None = None) -> subprocess.CompletedProcess:
    return subprocess.run(CLI + list(argv), capture_output=True, text=True,
                          cwd=str(cwd) if cwd else None)


def _make_image(path: Path, width: int = 320, height: int = 200) -> Path:
    x = np.linspace(0, 1, width, dtype=np.float32)[None, :]
    y = np.linspace(0, 1, height, dtype=np.float32)[:, None]
    arr = np.zeros((height, width, 3), dtype=np.uint8)
    arr[:, :, 0] = np.clip(40 + 200 * x, 0, 255).astype(np.uint8)
    arr[:, :, 1] = np.clip(30 + 180 * y, 0, 255).astype(np.uint8)
    arr[:, :, 2] = np.clip(220 - 160 * x * y, 0, 255).astype(np.uint8)
    arr[40:110, 80:200] = (220, 40, 30)
    arr[130:180, 40:180] = (30, 200, 230)
    Image.fromarray(arr, "RGB").save(path)
    return path


def _decode_multicolor(result: bitmap.BitmapResult) -> np.ndarray:
    bg = result.background
    idx = np.zeros((200, 160), dtype=np.int32)
    for cr in range(25):
        for cc in range(40):
            cell = cr * 40 + cc
            screen = result.screen[cell]
            color = result.color[cell]
            mapping = [bg, screen >> 4, screen & 0x0F, color & 0x0F]
            for ly in range(8):
                byte = result.bitmap[cell * 8 + ly]
                for lx in range(4):
                    code = (byte >> (6 - 2 * lx)) & 0x03
                    idx[cr * 8 + ly, cc * 4 + lx] = mapping[code]
    return idx


def _decode_hires(result: bitmap.BitmapResult) -> np.ndarray:
    idx = np.zeros((200, 320), dtype=np.int32)
    for cr in range(25):
        for cc in range(40):
            cell = cr * 40 + cc
            screen = result.screen[cell]
            fg, bgc = screen >> 4, screen & 0x0F
            for ly in range(8):
                byte = result.bitmap[cell * 8 + ly]
                for lx in range(8):
                    bit = (byte >> (7 - lx)) & 1
                    idx[cr * 8 + ly, cc * 8 + lx] = fg if bit else bgc
    return idx


def test_multicolor_sizes_constraints_and_roundtrip(tmp_path: Path):
    src = _make_image(tmp_path / "art.png")
    result = bitmap.convert_image(src, mode="multicolor", background=0,
                                  dither="ordered")
    assert result.mode == "multicolor"
    assert (result.width, result.height) == (160, 200)
    assert result.physical_width == 320
    assert len(result.bitmap) == bitmap.BITMAP_BYTES
    assert len(result.screen) == bitmap.SCREEN_BYTES
    assert result.color is not None
    assert len(result.color) == bitmap.COLOR_BYTES
    assert result.max_colors_per_cell <= 4
    assert set(result.colors_used) <= set(range(16))
    assert result.preview.size == (320, 200)

    # Encoded bitmap/screen/colour tables must decode to the preview.
    idx = _decode_multicolor(result)
    palette = np.array(bitmap.C64_PALETTE, dtype=np.uint8)
    decoded_rgb = np.repeat(palette[idx], 2, axis=1)
    assert np.array_equal(decoded_rgb, np.asarray(result.preview))


def test_multicolor_custom_background_and_determinism(tmp_path: Path):
    src = _make_image(tmp_path / "art.png")
    first = bitmap.convert_image(src, mode="multicolor", background=7,
                                 dither="ordered")
    second = bitmap.convert_image(src, mode="multicolor", background=7,
                                  dither="ordered")
    assert first.background == 7
    assert first.bitmap == second.bitmap
    assert first.screen == second.screen
    assert first.color == second.color
    idx = _decode_multicolor(first)
    palette = np.array(bitmap.C64_PALETTE, dtype=np.uint8)
    assert np.array_equal(np.repeat(palette[idx], 2, axis=1),
                          np.asarray(first.preview))


def test_hires_sizes_constraints_and_roundtrip(tmp_path: Path):
    src = _make_image(tmp_path / "art.png")
    result = bitmap.convert_image(src, mode="hires", dither="ordered")
    assert result.mode == "hires"
    assert (result.width, result.height) == (320, 200)
    assert result.physical_width == 320
    assert len(result.bitmap) == bitmap.BITMAP_BYTES
    assert len(result.screen) == bitmap.SCREEN_BYTES
    assert result.color is None
    assert result.max_colors_per_cell <= 2
    assert set(result.colors_used) <= set(range(16))
    assert result.preview.size == (320, 200)

    idx = _decode_hires(result)
    palette = np.array(bitmap.C64_PALETTE, dtype=np.uint8)
    assert np.array_equal(palette[idx], np.asarray(result.preview))


def test_dither_changes_gradient_and_zero_strength_matches_none(tmp_path: Path):
    src = _make_image(tmp_path / "art.png")
    ordered = bitmap.convert_image(src, dither="ordered", dither_strength=70.0)
    none = bitmap.convert_image(src, dither="none")
    zero = bitmap.convert_image(src, dither="ordered", dither_strength=0.0)
    assert ordered.bitmap != none.bitmap
    assert zero.bitmap == none.bitmap
    assert zero.screen == none.screen
    assert zero.color == none.color


def test_detail_mask_affects_dither(tmp_path: Path):
    src = _make_image(tmp_path / "art.png")
    masked = bitmap.convert_image(src, dither="ordered", detail_mask=True)
    unmasked = bitmap.convert_image(src, dither="ordered", detail_mask=False)
    assert masked.bitmap != unmasked.bitmap


def test_crop_is_validated_and_changes_image(tmp_path: Path):
    src = _make_image(tmp_path / "art.png", 400, 200)
    full = bitmap.convert_image(src)
    cropped = bitmap.convert_image(src, crop=(0, 0, 200, 200))
    assert full.preview.tobytes() != cropped.preview.tobytes()

    assert bitmap.parse_crop("10,20,300,180") == (10, 20, 300, 180)
    assert bitmap.parse_crop(["10", "20", "300", "180"]) == (10, 20, 300, 180)
    assert bitmap.parse_crop("10, 20, 300, 180") == (10, 20, 300, 180)
    with pytest.raises(bitmap.BitmapError):
        bitmap.parse_crop("1,2,3")
    with pytest.raises(bitmap.BitmapError):
        bitmap.convert_image(src, crop=(0, 0, 500, 200))
    with pytest.raises(bitmap.BitmapError):
        bitmap.convert_image(src, crop=(200, 0, 200, 100))


@pytest.mark.parametrize("kwargs", [
    {"mode": "bogus"},
    {"background": 16},
    {"background": -1},
    {"dither": "bogus"},
    {"dither_strength": -1},
    {"saturation": 0},
    {"contrast": -1},
])
def test_invalid_options_raise(tmp_path: Path, kwargs):
    src = _make_image(tmp_path / "art.png")
    with pytest.raises(bitmap.BitmapError):
        bitmap.convert_image(src, **kwargs)


def test_missing_input_raises(tmp_path: Path):
    with pytest.raises(bitmap.BitmapError, match="not found"):
        bitmap.convert_image(tmp_path / "missing.png")


def test_save_outputs_bin_and_inc(tmp_path: Path):
    src = _make_image(tmp_path / "art.png")
    result = bitmap.convert_image(src, mode="multicolor")
    written = bitmap.save_outputs(result, tmp_path / "out", "my-splash",
                                  formats="both", preview_scale=2)
    assert written["bitmap"].read_bytes() == result.bitmap
    assert written["screen"].read_bytes() == result.screen
    assert written["color"].read_bytes() == result.color
    inc = written["inc"].read_text()
    assert "my_splash_bitmap:" in inc
    assert "my_splash_screen:" in inc
    assert "my_splash_color:" in inc
    byte_lines = "\n".join(
        line for line in inc.splitlines() if line.strip().startswith("!byte"))
    values = re.findall(r"\$([0-9A-F]{2})", byte_lines)
    assert len(values) == 8000 + 1000 + 1000
    with Image.open(written["preview"]) as img:
        assert img.size == (640, 400)


def test_save_outputs_hires_inc_has_no_color(tmp_path: Path):
    src = _make_image(tmp_path / "art.png")
    result = bitmap.convert_image(src, mode="hires")
    written = bitmap.save_outputs(result, tmp_path / "out", "art",
                                  formats="inc")
    inc = written["inc"].read_text()
    assert "art_bitmap:" in inc
    assert "art_screen:" in inc
    assert "art_color:" not in inc
    assert "color" not in written
    byte_lines = "\n".join(
        line for line in inc.splitlines() if line.strip().startswith("!byte"))
    assert len(re.findall(r"\$([0-9A-F]{2})", byte_lines)) == 8000 + 1000


def test_cli_image_multicolor_and_hires(tmp_path: Path):
    src = _make_image(tmp_path / "source.png")
    out_dir = tmp_path / "out"
    proc = _run_cli("image", str(src), "--out", str(out_dir),
                    "--name", "splash", "--mode", "multicolor",
                    "--crop", "0,0,200,200", "--format", "both",
                    cwd=tmp_path)
    assert proc.returncode == 0, proc.stderr
    assert "Converted" in proc.stdout
    assert "multicolor" in proc.stdout
    assert "max colours/cell" in proc.stdout
    assert (out_dir / "splash_bitmap.bin").stat().st_size == 8000
    assert (out_dir / "splash_screen.bin").stat().st_size == 1000
    assert (out_dir / "splash_color.bin").stat().st_size == 1000
    assert (out_dir / "splash.inc").exists()
    assert (out_dir / "splash_preview.png").exists()

    hires_dir = tmp_path / "hires"
    proc = _run_cli("image", str(src), "--out", str(hires_dir),
                    "--name", "art", "--mode", "hires", "--dither", "none",
                    "--preview-scale", "1", cwd=tmp_path)
    assert proc.returncode == 0, proc.stderr
    assert "hires" in proc.stdout
    assert (hires_dir / "art_bitmap.bin").stat().st_size == 8000
    assert (hires_dir / "art_screen.bin").stat().st_size == 1000
    assert not (hires_dir / "art_color.bin").exists()
    assert (hires_dir / "art_preview.png").exists()


def test_cli_image_invalid_input_reports_error(tmp_path: Path):
    src = _make_image(tmp_path / "source.png")
    proc = _run_cli("image", str(src), "--out", str(tmp_path / "out"),
                    "--bg", "99", cwd=tmp_path)
    assert proc.returncode != 0
    assert "Error:" in proc.stderr

    proc = _run_cli("image", str(tmp_path / "missing.png"),
                    "--out", str(tmp_path / "out"), cwd=tmp_path)
    assert proc.returncode != 0
    assert "Error:" in proc.stderr


def test_doctor_reports_image_dependencies():
    proc = _run_cli("doctor")
    assert proc.returncode == 0
    assert "Pillow (image)" in proc.stdout
    assert "numpy (image)" in proc.stdout
