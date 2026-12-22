"""Generate a C64 multicolor-bitmap mockup from the reference image.

Constraints modelled:
  * 160x200 double-wide pixels (320x200 physical pixels)
  * 40x25 attribute cells of 8x8 physical pixels = 4x8 double-wide pixels
  * sky gradient replaced with solid black (stars/moon preserved)
  * global background colour fixed to black (0)
  * at most 3 additional colours per cell from the 16-colour C64 palette

Output:
  reference/avila_lab_multicolor_preview.png  (960x600, 3x nearest preview)
  reference/avila_lab_multicolor_native.png   (320x200 physical pixels)
"""
from itertools import combinations
from pathlib import Path

import numpy as np
from PIL import Image

ROOT = Path(__file__).resolve().parent.parent
REF = ROOT / "reference" / "avila_lab_reference.png"
OUT_PREVIEW = ROOT / "reference" / "avila_lab_multicolor_preview.png"
OUT_NATIVE = ROOT / "reference" / "avila_lab_multicolor_native.png"
OUT_BAND_PREVIEW = ROOT / "reference" / "avila_lab_multicolor_band_preview.png"

# C64 palette (Pepto-like RGB approximations), indices 0..15.
PALETTE = np.array([
    [0, 0, 0], [255, 255, 255], [136, 57, 50], [103, 182, 189],
    [139, 63, 150], [85, 160, 73], [64, 49, 141], [191, 206, 114],
    [139, 84, 41], [87, 66, 0], [184, 111, 100], [111, 111, 111],
    [154, 154, 154], [149, 233, 128], [120, 105, 197], [149, 149, 149],
], dtype=np.float32)

# Reference content bounding box (black bars top/bottom are discarded).
CROP_BOX = (0, 35, 1152, 830)


COMBOS = np.array([(0, a, b, c) for a, b, c in combinations(range(1, 16), 3)],
                  dtype=np.int32)


def blacken_sky(img):
    """Replace the reference's blue/purple sky gradient with pure black.

    Flood-fills from the top over dark/blue sky pixels (but not moon,
    bright stars, or green-grey terrain), then clears the mask to black.
    """
    from collections import deque

    arr = np.asarray(img, dtype=np.int16).copy()
    h, w, _ = arr.shape

    def sky_like(y, x):
        r, g, b = arr[y, x]
        if r + g + b < 30:
            return True
        return (b > g * 2.0 and b > r * 2.0 and 45 <= b < 160
                and r < 90 and g < 90)

    seen = np.zeros((h, w), dtype=bool)
    q = deque()
    for x in range(w):
        if sky_like(0, x):
            seen[0, x] = True
            q.append((0, x))
    while q:
        y, x = q.popleft()
        for ny, nx in ((y - 1, x), (y + 1, x), (y, x - 1), (y, x + 1)):
            if 0 <= ny < h and 0 <= nx < w and not seen[ny, nx]:
                if sky_like(ny, nx):
                    seen[ny, nx] = True
                    q.append((ny, nx))
    arr[seen] = (0, 0, 0)
    return Image.fromarray(arr.astype(np.uint8), "RGB")


def quantize(scene, cell_rows):
    """scene: PIL RGB 160x(8*cell_rows); returns 320x(8*cell_rows) RGB."""
    arr = np.asarray(scene, dtype=np.float32)
    out = np.zeros((cell_rows * 8, 160), dtype=np.int32)
    for cr in range(cell_rows):
        for cc in range(40):
            block = arr[cr * 8:(cr + 1) * 8, cc * 4:(cc + 1) * 4].reshape(-1, 3)
            d = ((block[:, None, :] - PALETTE[None, :, :]) ** 2).sum(axis=2)
            costs = d[:, COMBOS].min(axis=2).sum(axis=0)
            chosen = COMBOS[int(np.argmin(costs))]
            pick = d[:, chosen].argmin(axis=1)
            out[cr * 8:(cr + 1) * 8, cc * 4:(cc + 1) * 4] = chosen[pick].reshape(8, 4)
    rgb = PALETTE[out].astype(np.uint8)
    return Image.fromarray(np.repeat(rgb, 2, axis=1), "RGB")


def main():
    src = blacken_sky(Image.open(REF).convert("RGB"))
    OUT_NATIVE.parent.mkdir(parents=True, exist_ok=True)

    # Full-screen 160x200 multicolor mockup.
    full = quantize(src.crop(CROP_BOX).resize((160, 200), Image.Resampling.LANCZOS), 25)
    full.save(OUT_NATIVE)
    full.resize((320 * 3, 200 * 3), Image.Resampling.NEAREST).save(OUT_PREVIEW)

    # Practical in-game band: rows 18-24 (7 cells = 56 lines) taken from the
    # mountains/lab/ocean portion of the reference.
    band = quantize(src.crop((0, 470, 1152, 830)).resize((160, 56), Image.Resampling.LANCZOS), 7)
    band.resize((320 * 3, 56 * 3), Image.Resampling.NEAREST).save(OUT_BAND_PREVIEW)
    print("wrote", OUT_PREVIEW, OUT_NATIVE, OUT_BAND_PREVIEW)


if __name__ == "__main__":
    main()
