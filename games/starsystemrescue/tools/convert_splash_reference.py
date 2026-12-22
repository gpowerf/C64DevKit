#!/usr/bin/env python3
"""Generate the STAR SYSTEM RESCUE splash concept mockup from CoverArt.

Thin game-specific wrapper around the framework's c64devk.bitmap module:
crops the cream border from CoverArt.jpeg, scales to 160x200 fat pixels,
applies a mild saturation/contrast boost, and quantises to C64 multicolor
bitmap constraints (black global background, up to 3 extra colours per
8x8 cell) with detail-masked ordered dithering.

Outputs:
  reference/splash_concept_native.png   (320x200 physical pixels)
  reference/splash_concept_preview.png  (960x600, 3x nearest preview)
"""
from __future__ import annotations

import argparse
import sys
from pathlib import Path

from PIL import Image

ROOT = Path(__file__).resolve().parent.parent
REPO_ROOT = ROOT.parent.parent
if str(REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(REPO_ROOT))

from c64devk import bitmap  # noqa: E402

SRC = ROOT / "reference" / "CoverArt.jpeg"
OUT_NATIVE = ROOT / "reference" / "splash_concept_native.png"
OUT_PREVIEW = ROOT / "reference" / "splash_concept_preview.png"

# Artwork bounds inside the 2304x1728 CoverArt.jpeg (cream frame removed).
CROP_BOX = (72, 71, 2232, 1657)
SATURATION = 1.25
CONTRAST = 1.10


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--src", type=Path, default=SRC)
    parser.add_argument("--crop", nargs=4, type=int, default=CROP_BOX,
                        metavar=("X0", "Y0", "X1", "Y1"))
    parser.add_argument("--native-out", type=Path, default=OUT_NATIVE)
    parser.add_argument("--preview-out", type=Path, default=OUT_PREVIEW)
    parser.add_argument("--no-dither", action="store_true")
    args = parser.parse_args()

    scene = bitmap.load_scene(
        args.src,
        bitmap.MULTICOLOR_SIZE,
        crop=tuple(args.crop),
        saturation=SATURATION,
        contrast=CONTRAST,
    )
    result = bitmap.convert_multicolor(
        scene,
        background=0,
        dither="none" if args.no_dither else "ordered",
    )
    args.native_out.parent.mkdir(parents=True, exist_ok=True)
    result.preview.save(args.native_out)
    result.preview.resize(
        (result.preview.width * 3, result.preview.height * 3),
        Image.Resampling.NEAREST,
    ).save(args.preview_out)
    print("wrote", args.native_out)
    print("wrote", args.preview_out)


if __name__ == "__main__":
    main()
