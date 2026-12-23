"""CLI entry point for c64devk."""

import argparse
import os
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

from . import VERSION
from .config import (
    get_framework_dir,
    get_macros_dir,
    get_project_template_dir,
    get_output_src_dir,
    get_output_build_dir,
)
from .spec_parser import ProjectSpec, COORDINATE_SPACES
from .codegen import run_build
from . import changes, requirements, thec64


def main() -> None:
    parser = argparse.ArgumentParser(
        prog="c64devk",
        description="Spec-driven C64 development framework",
    )
    parser.add_argument("--version", action="version", version=f"c64devk v{VERSION}")
    sub = parser.add_subparsers(dest="command")

    sub.add_parser("doctor", help="Check tool dependencies")
    p_new = sub.add_parser("new", help="Scaffold a new C64 project")
    p_new.add_argument("name", help="Project name")
    p_new.add_argument("--dir", "-d", default=".", help="Parent directory")
    p_build = sub.add_parser("build", help="Build .prg from specs")
    p_build.add_argument("--project", "-p", default=".", help="Project directory")
    p_run = sub.add_parser("run", help="Build and launch in VICE")
    p_run.add_argument("--project", "-p", default=".", help="Project directory")
    p_run.add_argument("--headless", action="store_true", help="Run without GUI")
    p_test = sub.add_parser("test", help="Run test assertions")
    p_test.add_argument("--project", "-p", default=".", help="Project directory")
    p_test.add_argument("--static", "-s", action="store_true", help="Skip live VICE tests")
    p_check = sub.add_parser("check", help="Validate spec completeness and consistency")
    p_check.add_argument("--project", "-p", default=".", help="Project directory")
    p_change = sub.add_parser(
        "change", help="Manage change folders (new, list, show, archive)")
    change_sub = p_change.add_subparsers(dest="change_command")

    p_ch_new = change_sub.add_parser("new", help="Scaffold a change folder")
    p_ch_new.add_argument("slug", help="Change slug (e.g. add-dark-mode)")
    p_ch_new.add_argument("--project", "-p", default=".", help="Project directory")

    p_ch_list = change_sub.add_parser("list", help="List active changes")
    p_ch_list.add_argument("--project", "-p", default=".", help="Project directory")

    p_ch_show = change_sub.add_parser("show", help="Show a change's proposal and tasks")
    p_ch_show.add_argument("slug", help="Change slug")
    p_ch_show.add_argument("--project", "-p", default=".", help="Project directory")

    p_ch_archive = change_sub.add_parser(
        "archive", help="Archive a change and prepend its CHANGELOG entry")
    p_ch_archive.add_argument("slug", help="Change slug")
    p_ch_archive.add_argument("--project", "-p", default=".", help="Project directory")
    p_ch_archive.add_argument("--force", action="store_true",
                              help="Archive even with incomplete tasks")
    p_clean = sub.add_parser("clean", help="Remove output/ directory")
    p_clean.add_argument("--project", "-p", default=".", help="Project directory")
    p_shot = sub.add_parser("shot", help="Capture a screenshot of the running game in VICE")
    p_shot.add_argument("--project", "-p", default=".", help="Project directory")
    p_shot.add_argument("--out", "-o", default="shot.png", help="Output PNG path")
    p_shot.add_argument("--wait", "-w", type=float, default=3.0,
                        help="Seconds to let the game run before capturing")
    p_shot.add_argument("--golden", metavar="PNG",
                        help="Compare the capture against a golden PNG")
    p_shot.add_argument("--update-golden", action="store_true",
                        help="Write the capture to --golden instead of comparing")
    p_shot.add_argument("--threshold", type=float, default=0.0,
                        help="Allowed fraction of differing pixels (default 0)")
    p_shot.add_argument("--diff", metavar="PNG",
                        help="Write a pixel-diff image when comparing")
    p_playtest = sub.add_parser(
        "playtest",
        help="Run scripted QA playtests (input, checks, golden screenshots/snapshots)")
    p_playtest.add_argument("scripts", nargs="*", metavar="SCRIPT",
                            help="QA script YAML files (default: qa/*.yaml, spec/playtest*.yaml)")
    p_playtest.add_argument("--project", "-p", default=".", help="Project directory")
    p_playtest.add_argument("--prg", help="Override PRG path (default: build output)")
    p_playtest.add_argument("--symbols", help="Override symbol file (.sym/.lbl)")
    p_playtest.add_argument("--build", action="store_true",
                            help="Build the project before running (never implicit)")
    p_playtest.add_argument("--update-golden", action="store_true",
                            help="Write captured screenshots/snapshots as golden files")
    p_playtest.add_argument("--threshold", type=float, default=0.0,
                            help="Allowed fraction of differing screenshot pixels (default 0)")
    p_playtest.add_argument("--golden-dir", help="Override golden directory (default: qa/golden)")
    p_playtest.add_argument("--artifacts-dir",
                            help="Override artifacts directory (default: qa/artifacts)")
    p_playtest.add_argument("--frame-timeout", type=float, default=8.0,
                            help="Seconds to wait for each frame breakpoint (default 8)")
    p_profile = sub.add_parser(
        "profile",
        help="Measure CPU cycles per frame / between labels in VICE")
    p_profile.add_argument("--project", "-p", default=".", help="Project directory")
    p_profile.add_argument("--prg", help="Override PRG path")
    p_profile.add_argument("--symbols", help="Override symbol file")
    p_profile.add_argument("--build", action="store_true",
                           help="Build before profiling")
    p_profile.add_argument("--frames", type=int, default=60,
                           help="Number of frames/samples to measure (default 60)")
    p_profile.add_argument("--label", help="Frame label to sample (default: game_logic/main_loop)")
    p_profile.add_argument("--from", dest="from_label",
                           help="Measure cycles from LABEL to --to")
    p_profile.add_argument("--to", dest="to_label",
                           help="Measure cycles from --from to LABEL")
    p_profile.add_argument("--script", help="Read session config from a QA script")
    p_profile.add_argument("--start", choices=["play", "splash"],
                           help="Override startup state (play escapes splash)")
    p_profile.add_argument("--frame-label", help="Override frame breakpoint label")
    p_profile.add_argument("--splash-label", help="Override splash label")
    p_profile.add_argument("--state-label", help="Override game state symbol")
    p_profile.add_argument("--play-value", type=int, help="Override playing state value")
    p_profile.add_argument("--state-max", type=int, help="Override valid state maximum")
    p_soak = sub.add_parser(
        "soak",
        help="Run a game for N seconds with scripted/random input, checking for hangs")
    p_soak.add_argument("--project", "-p", default=".", help="Project directory")
    p_soak.add_argument("--prg", help="Override PRG path")
    p_soak.add_argument("--symbols", help="Override symbol file")
    p_soak.add_argument("--build", action="store_true",
                        help="Build before soaking")
    p_soak.add_argument("--seconds", type=float, default=10.0,
                        help="Wall-clock seconds to soak (default 10)")
    p_soak.add_argument("--seed", type=int, default=1,
                        help="Random seed for fuzz input (default 1)")
    p_soak.add_argument("--idle", action="store_true",
                        help="No random input — just run frames")
    p_soak.add_argument("--script", help="Read session config from a QA script")
    p_soak.add_argument("--start", choices=["play", "splash"],
                        help="Override startup state (play escapes splash)")
    p_soak.add_argument("--frame-label", help="Override frame breakpoint label")
    p_soak.add_argument("--splash-label", help="Override splash label")
    p_soak.add_argument("--state-label", help="Override game state symbol")
    p_soak.add_argument("--play-value", type=int, help="Override playing state value")
    p_soak.add_argument("--state-max", type=int, help="Override valid state maximum")
    p_audio = sub.add_parser("audio", help="Capture + fingerprint game audio (VICE sound via ALSA)")
    p_audio.add_argument("--project", "-p", default=".", help="Project directory")
    p_audio.add_argument("--scene", "-s", choices=["still", "moving", "levelup"],
                         default="still", help="Scripted scenario to drive")
    p_audio.add_argument("--out", "-o", default="audio.wav", help="Output WAV path")
    p_audio.add_argument("--duration", "-d", type=float, default=8.0,
                         help="Record length in seconds")
    p_audio.add_argument("--no-analyze", action="store_true",
                         help="Skip the spectrogram fingerprint")

    p_image = sub.add_parser(
        "image",
        help="Convert PNG/JPG artwork to C64 multicolor/hires bitmap data")
    p_image.add_argument("input", help="Input image (PNG/JPG)")
    p_image.add_argument("--out", "-o", default=".",
                         help="Output directory (default: current directory)")
    p_image.add_argument("--name",
                         help="Output basename (default: input filename stem)")
    p_image.add_argument("--mode", choices=["multicolor", "hires"],
                         default="multicolor",
                         help="Bitmap mode (default: multicolor)")
    p_image.add_argument("--crop", nargs="+", metavar="X0,Y0,X1,Y1",
                         help="Crop box in source pixels, e.g. 72,71,2232,1657")
    p_image.add_argument("--bg", type=int, default=0,
                         help="Global background colour 0-15 for multicolor "
                              "(default: 0/black)")
    p_image.add_argument("--dither", choices=["ordered", "none"],
                         default="ordered",
                         help="Dither mode (default: ordered Bayer)")
    p_image.add_argument("--dither-strength", type=float, default=70.0,
                         help="Ordered-dither strength (default: 70)")
    p_image.add_argument("--no-detail-mask", action="store_true",
                         help="Dither edges/text too (disable detail mask)")
    p_image.add_argument("--saturation", type=float, default=1.0,
                         help="Saturation multiplier before quantising")
    p_image.add_argument("--contrast", type=float, default=1.0,
                         help="Contrast multiplier before quantising")
    p_image.add_argument("--format", choices=["bin", "inc", "both"],
                         default="bin",
                         help="Data output format (default: bin)")
    p_image.add_argument("--preview-scale", type=int, default=3,
                         help="Nearest-neighbour preview scale (default: 3)")

    p_flags = sub.add_parser(
        "flags",
        help="Manage TheC64 filename flags on media files "
             "(preview only unless --rename/--copy)")
    p_flags.add_argument("files", nargs="+", metavar="FILE",
                         help="Media file(s): .d64 .g64 .prg .tap .crt")
    g_model = p_flags.add_mutually_exclusive_group()
    g_model.add_argument("--c64", action="store_true",
                         help="M6 — C64 model (THEC64 only)")
    g_model.add_argument("--vic20", action="store_true",
                         help="MV — VIC 20 model (THEC64 only)")
    g_video = p_flags.add_mutually_exclusive_group()
    g_video.add_argument("--ntsc", action="store_true", help="TN — NTSC video")
    g_video.add_argument("--pal", action="store_true", help="TP — PAL video")
    g_port = p_flags.add_mutually_exclusive_group()
    g_port.add_argument("--j1", action="store_true",
                        help="J1 — primary joystick port #1")
    g_port.add_argument("--j2", action="store_true",
                        help="J2 — primary joystick port #2")
    g_mouse = p_flags.add_mutually_exclusive_group()
    g_mouse.add_argument("--mouse1", action="store_true",
                         help="P1 — 1351 mouse in port #1 (GEOS & co.)")
    g_mouse.add_argument("--mouse2", action="store_true",
                         help="P2 — 1351 mouse in port #2")
    p_flags.add_argument("--extra-joysticks", action="store_true",
                         help="JA — enable user-port joysticks #3/#4 (C64)")
    p_flags.add_argument("--accurate-disk", action="store_true",
                         help="AD — accurate disk mode (d64/g64)")
    p_flags.add_argument("--read-only", action="store_true",
                         help="RO — write-protect the disk (d64/g64)")
    p_flags.add_argument("--continuation", action="store_true",
                         help="CD — multi-disk continuation disk (not first)")
    p_flags.add_argument("--full-height", action="store_true",
                         help="FH — full-height display")
    p_flags.add_argument("--no-icon", action="store_true",
                         help="NI — hide the drive icon")
    p_flags.add_argument("--no-audio-scale", action="store_true",
                         help="NS — disable audio scaling")
    p_flags.add_argument("--bank", type=int, choices=[0, 1, 2, 3, 5],
                         action="append", metavar="N",
                         help="B0-B5 — VIC 20 memory bank (repeatable)")
    p_flags.add_argument("--reu", choices=["512", "2048", "16m"],
                         help="R5/R2/RM — C64 REU size (fw >= 1.5.1)")
    p_flags.add_argument("--set", metavar="FLAGS",
                         help="Replace all flags with a raw string (e.g. M6TPR5P1)")
    p_flags.add_argument("--strip", action="store_true",
                         help="Remove the flag suffix entirely")
    p_flags.add_argument("--explain", action="store_true",
                         help="Decode the current flags and exit")
    p_flags.add_argument("--rename", action="store_true",
                         help="Rename the file(s) in place")
    p_flags.add_argument("--copy", metavar="DIR",
                         help="Copy the file(s) under the new name into DIR")

    p_cjm = sub.add_parser(
        "cjm",
        help="Generate a TheC64 CJM configuration file "
             "(virtual machine + joystick mapping)")
    p_cjm.add_argument("--preset", choices=sorted(thec64.PRESETS),
                       help="Start from a ready-made configuration")
    g_cmodel = p_cjm.add_mutually_exclusive_group()
    g_cmodel.add_argument("--c64", action="store_true", help="X:64")
    g_cmodel.add_argument("--vic20", action="store_true", help="X:vic")
    p_cjm.add_argument("--video", choices=["pal", "ntsc"], help="X:pal/ntsc")
    p_cjm.add_argument("--reu", choices=["512", "2048", "16m"],
                       help="REU size: reu512/reu2048/reu16384 (fw >= 1.5.1)")
    p_cjm.add_argument("--option", action="append", metavar="OPT",
                       help="Extra X: option (repeatable), e.g. accuratedisk")
    p_cjm.add_argument("--vertical-shift", type=int, metavar="N",
                       help="V: display shift (C64 -15..+17, VIC PAL "
                            "-16..+16, VIC NTSC -13..0)")
    p_cjm.add_argument("--port", type=int, choices=[1, 2, 3, 4],
                       help="Joystick port for --buttons (default 1)")
    p_cjm.add_argument("--buttons", metavar="JU,JD,...",
                       help="15 comma-separated key IDs in manual order "
                            "(up,down,left,right,fireL,fireR,TL,TR,"
                            "lsh,rsh,A,B,C,lstick,rstick)")
    p_cjm.add_argument("--mouse", type=int, choices=[1, 2],
                       help="J:<n>M: — 1351 mouse in port 1 or 2")
    p_cjm.add_argument("--name", metavar="BASE",
                       help="Media basename -> BASE.cjm (must match the "
                            "media filename)")
    p_cjm.add_argument("--default", action="store_true",
                       help="Write thec64-default.cjm (folder-wide settings)")
    p_cjm.add_argument("--out", default=".", metavar="DIR",
                       help="Output directory (default: current directory)")

    p_geos = sub.add_parser(
        "geos",
        help="Prepare a folder of GEOS disks for TheC64 (uniform flags "
             "or folder CJM)")
    p_geos.add_argument("dir", nargs="?", default=".",
                        help="Folder containing the GEOS disk images "
                             "(default: current directory)")
    p_geos.add_argument("--reu", choices=["512", "2048", "16m", "none"],
                        default="512",
                        help="REU size for the whole set (default 512 kB; "
                             "stock GEOS 2.0 exploits up to 2 MB)")
    p_geos.add_argument("--video", choices=["pal", "ntsc"], default="pal",
                        help="Video standard of the GEOS images (default pal)")
    p_geos.add_argument("--no-mouse", action="store_true",
                        help="Joystick route (fw < 1.6.1): J1 primary "
                             "instead of 1351 mouse")
    p_geos.add_argument("--cjm", action="store_true",
                        help="Write thec64-default.cjm instead of renaming "
                             "disks with flags (multi-disk swap: prefer flags)")
    p_geos.add_argument("--rename", action="store_true",
                        help="Apply the uniform flag suffixes in place")
    p_geos.add_argument("--copy", metavar="DIR",
                        help="Stage uniformly-flagged copies into DIR")
    p_geos.add_argument("--vice", action="store_true",
                        help="Sanity-boot the GEOS disk in VICE with REU "
                             "attached before copying to USB")
    p_geos.add_argument("--disk", metavar="FILE",
                        help="Disk to boot with --vice (default: the first "
                             "name matching 'geos', else the first disk)")

    sub.add_parser("setup", help="Install/configure all dependencies (ACME, VICE ROMs, PATH)")

    args = parser.parse_args()
    if not args.command:
        parser.print_help()
        sys.exit(0)

    match args.command:
        case "doctor":
            cmd_doctor()
        case "new":
            cmd_new(args.name, args.dir)
        case "build":
            cmd_build(args.project)
        case "run":
            cmd_run(args.project, args.headless)
        case "test":
            cmd_test(args.project, args.static)
        case "check":
            cmd_check(args.project)
        case "change":
            cmd_change(args)
        case "clean":
            cmd_clean(args.project)
        case "shot":
            cmd_shot(args.project, args.out, args.wait, args.golden,
                     args.update_golden, args.threshold, args.diff)
        case "playtest":
            cmd_playtest(args)
        case "profile":
            cmd_profile(args)
        case "soak":
            cmd_soak(args)
        case "audio":
            cmd_audio(args.project, args.scene, args.out, args.duration,
                      not args.no_analyze)
        case "image":
            cmd_image(args)
        case "flags":
            cmd_flags(args)
        case "cjm":
            cmd_cjm(args)
        case "geos":
            cmd_geos(args)
        case "setup":
            cmd_setup()
        case _:
            parser.print_help()


def cmd_doctor() -> None:
    checks = {
        "Python": sys.version.split()[0],
        "ACME": _check_binary("acme", "--version"),
        "VICE (x64sc)": _check_binary("x64sc", "-help"),
        "VICE (x64)": _check_binary("x64", "-help"),
        "c1541": _check_binary("c1541", "-help"),
    }
    optional = {
        "Pillow (image)": (_check_module("PIL"), "pip install pillow"),
        "numpy (image)": (_check_module("numpy"), "pip install numpy"),
        "Xvfb (QA)": (_check_binary("Xvfb", "-help"), "install xvfb"),
        "xdotool (QA)": (_check_binary("xdotool", "--version"), "install xdotool"),
        "python-xlib (QA)": (_check_module("Xlib"), "pip install python-xlib"),
    }
    print("C64DevKit Doctor")
    print("=" * 40)
    all_ok = True
    for name, result in checks.items():
        status = "OK" if result else "MISSING"
        version = result.split("\n")[0][:60] if result else ""
        print(f"  {name:.<20} {status:.<8} {version}")
        if not result:
            all_ok = False
    for name, (result, hint) in optional.items():
        status = "OK" if result else "MISSING"
        version = "optional" if result else hint
        print(f"  {name:.<20} {status:.<8} {version}")
        if not result:
            all_ok = False
    print()
    if all_ok:
        print("All dependencies found.")
    else:
        print("Some dependencies are missing (required ones must be installed; "
              "QA/image extras are optional).")
    print(f"Framework dir: {get_framework_dir()}")


def cmd_new(name: str, parent: str) -> None:
    project_dir = Path(parent).resolve() / name
    if project_dir.exists():
        print(f"Error: '{project_dir}' already exists", file=sys.stderr)
        sys.exit(1)

    _copy_tree(get_project_template_dir(), project_dir)

    config_file = project_dir / "c64devk.yaml"
    content = config_file.read_text()
    content = content.replace("{{name}}", project_dir.name)
    config_file.write_text(content)

    print(f"Created project '{project_dir.name}' at {project_dir}")
    print(f"  c64devk.yaml        — project config")
    print(f"  spec/               — YAML spec files")
    print(f"  routines/           — custom assembly code")
    print(f"  assets/             — sprite, charset, music files")
    print(f"  changes/            — change folders (c64devk change new)")
    print(f"  CHANGELOG.md        — change history (filled by change archive)")
    print()
    print(f"Next: cd {name} && c64devk build")


def cmd_build(project_path: str) -> None:
    project_dir = Path(project_path).resolve()
    if not project_dir.is_dir():
        print(f"Error: '{project_dir}' is not a directory", file=sys.stderr)
        sys.exit(1)

    config = project_dir / "c64devk.yaml"
    if not config.exists():
        print(f"Error: no c64devk.yaml found in '{project_dir}'", file=sys.stderr)
        sys.exit(1)

    print(f"Building project: {project_dir.name}")
    try:
        spec = ProjectSpec.from_dir(project_dir)
    except Exception as e:
        print(f"Error: {e}", file=sys.stderr)
        sys.exit(1)

    errors = _validate_spec(spec)
    if errors:
        for e in errors:
            print(f"  Error: {e}", file=sys.stderr)
        sys.exit(1)

    main_asm = run_build(spec)
    src_dir = get_output_src_dir(project_dir)
    build_dir = get_output_build_dir(project_dir)

    macros_src = src_dir / "macros" / "c64devk.acme"
    macros_src.parent.mkdir(parents=True, exist_ok=True)
    _copy_tree(get_macros_dir(), macros_src.parent)

    prg_path = build_dir / spec.output
    sym_path = build_dir / (spec.output.replace(".prg", ".sym"))
    lbl_path = build_dir / (spec.output.replace(".prg", ".lbl"))
    args = [
        "acme", "-f", "cbm",
        "-o", str(prg_path),
        "--symbollist", str(sym_path),
        "--vicelabels", str(lbl_path),
        str(main_asm),
    ]
    result = subprocess.run(args, capture_output=True, text=True, cwd=str(src_dir))

    if result.returncode == 0:
        size = prg_path.stat().st_size if prg_path.exists() else 0
        print(f"Build successful: {prg_path} ({size} bytes)")

        # Build D64 disk image for portable use (Anbernic, etc.)
        d64_name = spec.output.replace(".prg", ".d64")
        d64_path = build_dir / d64_name
        prg_basename = spec.output.replace(".prg", "").upper()[:16]
        disk_label = d64_name.replace(".d64", "")[:16]
        d64_args = [
            "c1541",
            "-format", f"{disk_label},01", "d64", str(d64_path),
            "-write", str(prg_path), prg_basename,
        ]
        d64_result = subprocess.run(d64_args, capture_output=True)
        if d64_result.returncode == 0:
            print(f"  D64 image: {d64_path}")
        else:
            print(f"  Warning: c1541 failed — D64 not created")
    else:
        print(f"Build failed:")
        print(result.stderr or result.stdout)
        if "Target out of range" in (result.stderr or result.stdout):
            print("")
            print("Tip: 6502 branches can only reach -128/+127 bytes.")
            print('Replace "bxx .far_label" with:')
            print('    b!xx .skip    ; inverted condition')
            print('    jmp .far_label')
            print('    .skip:')
        sys.exit(1)


def cmd_run(project_path: str, headless: bool) -> None:
    cmd_build(project_path)
    project_dir = Path(project_path).resolve()
    spec = ProjectSpec.from_dir(project_dir)
    build_dir = get_output_build_dir(project_dir)
    prg_path = build_dir / spec.output

    from .vice_bridge import launch_vice
    launch_vice(prg_path, headless=headless)


def cmd_test(project_path: str, static_only: bool = False) -> None:
    project_dir = Path(project_path).resolve()
    if not (project_dir / "c64devk.yaml").exists():
        print(f"Error: no c64devk.yaml found in '{project_dir}'", file=sys.stderr)
        sys.exit(1)

    cmd_build(project_path)

    from .config import get_output_build_dir

    spec = ProjectSpec.from_dir(project_dir)
    build_dir = get_output_build_dir(project_dir)
    prg_path = build_dir / spec.output
    sym_path = build_dir / (spec.output.replace(".prg", ".sym"))

    if not prg_path.exists():
        print(f"Error: PRG not found at {prg_path}", file=sys.stderr)
        sys.exit(1)

    test_path = project_dir / "spec" / "tests.yaml"

    from .test_runner import get_static_results, run_static_tests, print_results

    print(f"\n{'=' * 40}")
    print(f"Testing: {spec.name}")

    if static_only:
        results = run_static_tests(prg_path, sym_path, test_path, spec)
        mode = "static"
    else:
        results = get_static_results(prg_path, sym_path, test_path, spec)
        mode = "static"
        if any(r.test_name.startswith("live:") for r in results):
            mode = "live"
        elif any(r.test_name == "init_state" for r in results):
            mode = "live"

    print_results(results, mode)

    failed = sum(1 for r in results if not r.passed)
    if failed:
        sys.exit(1)


def cmd_check(project_path: str) -> None:
    """Validate spec files for completeness and consistency."""
    project_dir = Path(project_path).resolve()
    if not project_dir.is_dir():
        print(f"Error: '{project_dir}' is not a directory", file=sys.stderr)
        sys.exit(1)

    config = project_dir / "c64devk.yaml"
    if not config.exists():
        print(f"Error: no c64devk.yaml found in '{project_dir}'", file=sys.stderr)
        sys.exit(1)

    errors: list[str] = []
    warnings: list[str] = []
    info: list[str] = []

    # Load spec
    try:
        spec = ProjectSpec.from_dir(project_dir)
    except Exception as e:
        errors.append(f"Failed to parse specs: {e}")
        _print_check_result(len(errors), 0, 0, errors, warnings, info)
        sys.exit(1)

    # Standard validation
    spec_errors = _validate_spec(spec)
    errors.extend(spec_errors)


    # Check data files exist
    for s in spec.sprites:
        if s.data_file and s.data_file != _default_sprite_path(s.index):
            fpath = project_dir / s.data_file
            if not fpath.exists():
                warnings.append(f"sprites.yaml: '{s.name}' data_file '{s.data_file}' not found on disk")
        if s.data_files:
            for direction, fpath_str in s.data_files.items():
                fpath = project_dir / fpath_str
                if not fpath.exists():
                    warnings.append(
                        f"sprites.yaml: '{s.name}' data_files.{direction} '{fpath_str}' not found on disk"
                    )

    # Check routines referenced in c64devk.yaml exist
    for rname in spec.routines:
        rpath = project_dir / "routines" / f"{rname}.acme"
        if not rpath.exists():
            warnings.append(f"c64devk.yaml: routines entry '{rname}' — file '{rpath}' not found")

    # Check game_logic.acme exists (it's the standard hook point)
    gl_path = project_dir / "routines" / "game_logic.acme"
    if gl_path.exists():
        size = gl_path.stat().st_size
        lines = len(gl_path.read_text().splitlines())
        info.append(f"routines/game_logic.acme: {lines} lines ({size} bytes)")
        max_lines = 500
        if spec.constraints:
            if isinstance(spec.constraints, list) and spec.constraints:
                max_lines = spec.constraints[0].get("max_game_logic_lines", 500)
            elif isinstance(spec.constraints, dict):
                max_lines = spec.constraints.get("max_game_logic_lines", 500)
        if lines > max_lines:
            warnings.append(
                f"routines/game_logic.acme is {lines} lines — "
                "consider whether some logic could move to the behaviour DSL"
            )
    else:
        info.append("No routines/game_logic.acme (all logic in DSL, or stub only)")

    # Check that display_number variables exist in the spec comments or assembly
    display_vars: set[str] = set()
    for b in spec.behaviors:
        for a in b.actions:
            if a.type == "display_number" and "variable" in a.params:
                val = a.params["variable"]
                if isinstance(val, str) and val[0].isalpha():
                    display_vars.add(val)

    if display_vars:
        # Check behaviours.yaml comments mention these vars to confirm they're declared somewhere
        if gl_path.exists():
            gl_text = gl_path.read_text()
            for var in display_vars:
                if var not in gl_text:
                    # Check if declared in yaml comments
                    yaml_text = (project_dir / "spec" / "behaviors.yaml").read_text()
                    if var not in yaml_text:
                        warnings.append(
                            f"Variable '{var}' used in display_number but not found "
                            "in game_logic.acme or documented in behaviors.yaml"
                        )

    # Count behavior coverage
    total_bh = len(spec.behaviors)
    total_actions = sum(len(b.actions) for b in spec.behaviors)
    info.append(f"Behaviors: {total_bh} defined, {total_actions} total actions")
    info.append(f"Sprites: {len(spec.sprites)} defined")

    if total_bh == 0:
        warnings.append(
            "No behaviours defined — all game logic must be in routines "
            "(add behaviors.yaml actions for standard patterns)"
        )

    if gl_path.exists() and total_actions == 0 and gl_path.stat().st_size < 50:
        warnings.append("No behaviours AND no significant game logic — project is likely non-functional")

    # Check tests exist
    test_path = project_dir / "spec" / "tests.yaml"
    if test_path.exists():
        try:
            import yaml
            with open(test_path) as f:
                test_data = yaml.safe_load(f)
            test_count = len(test_data.get("tests", [])) if test_data else 0
            info.append(f"Tests: {test_count} defined in spec/tests.yaml")
            if test_count == 0:
                warnings.append("No tests defined in spec/tests.yaml")
        except Exception:
            warnings.append("Failed to parse spec/tests.yaml")
    else:
        warnings.append("No spec/tests.yaml — add tests to validate behaviour")

    # Requirement/scenario registry and test traceability when present.
    req_path = project_dir / "spec" / "requirements.yaml"
    try:
        req_defs = requirements.load_requirements(req_path)
    except requirements.RequirementError as e:
        errors.extend(str(e).splitlines())
        req_defs = None
    if req_defs is not None:
        if req_defs:
            n_scenarios = sum(len(r.scenarios) for r in req_defs)
            info.append(
                f"Requirements: {len(req_defs)} defined, "
                f"{n_scenarios} scenario(s)"
            )
        req_errors, req_warnings = requirements.validate_links(
            req_defs, test_path)
        errors.extend(req_errors)
        warnings.extend(req_warnings)

    _print_check_result(len(errors), len(warnings), len(info), errors, warnings, info)
    if errors:
        sys.exit(1)


def _print_check_result(
    n_errs: int, n_warn: int, n_info: int,
    errors: list[str], warnings: list[str], info: list[str]
) -> None:
    total = n_errs + n_warn + n_info
    print(f"\n{'=' * 50}")
    print(f"Spec Check: {n_errs} error(s), {n_warn} warning(s), {n_info} info")
    print(f"{'=' * 50}")
    if total == 0:
        print("No issues found.")
        return
    for e in errors:
        print(f"  ERROR: {e}")
    for w in warnings:
        print(f"  WARN:  {w}")
    for i in info:
        print(f"  INFO:  {i}")
    print(f"{'=' * 50}")
    if errors:
        print("  Result: FAIL")
        print("  Fix errors before committing.")
    elif warnings:
        print("  Result: PASS with warnings")
        print("  Review warnings before committing.")
    else:
        print("  Result: PASS — specs are consistent.")
    print()


def _default_sprite_path(idx: int) -> str:
    return f"assets/sprites/sprite{idx}.spr"


def cmd_change(args: argparse.Namespace) -> None:
    action = getattr(args, "change_command", None)
    if action == "new":
        cmd_change_new(args.project, args.slug)
    elif action == "show":
        cmd_change_show(args.project, args.slug)
    elif action == "archive":
        cmd_change_archive(args.project, args.slug, args.force)
    else:
        cmd_change_list(args.project)


def _change_project_dir(project_path: str) -> Path:
    project_dir = Path(project_path).resolve()
    if not project_dir.is_dir():
        print(f"Error: '{project_dir}' is not a directory", file=sys.stderr)
        sys.exit(1)
    return project_dir


def cmd_change_new(project_path: str, slug: str) -> None:
    project_dir = _change_project_dir(project_path)
    try:
        dest = changes.create_change(project_dir, slug)
    except changes.ChangeError as e:
        print(f"Error: {e}", file=sys.stderr)
        sys.exit(1)
    rel = dest.relative_to(project_dir)
    print(f"Created change '{slug}' at {rel}")
    print(f"  {rel / changes.PROPOSAL_FILENAME} — what, why, verification")
    print(f"  {rel / changes.TASKS_FILENAME} — implementation checklist")
    print(f"  {rel / changes.DELTA_FILENAME} — optional spec delta (added/modified/removed)")
    print()
    print(f"Next: fill in the change, then `c64devk change archive {slug}`")


def cmd_change_list(project_path: str) -> None:
    project_dir = _change_project_dir(project_path)
    active = changes.active_changes(project_dir)
    if not active:
        archived = len(changes.archived_changes(project_dir))
        suffix = f" ({archived} archived)" if archived else ""
        print(f"No active changes{suffix}.")
        return
    print("Active changes:")
    for path in active:
        done, total = changes.count_tasks(path / changes.TASKS_FILENAME)
        progress = f"{done}/{total} tasks" if total else "no tasks"
        print(f"  {path.name:.<28} {progress}")


def cmd_change_show(project_path: str, slug: str) -> None:
    project_dir = _change_project_dir(project_path)
    err = changes.validate_slug(slug)
    if err:
        print(f"Error: {err}", file=sys.stderr)
        sys.exit(1)
    change_dir = changes.changes_dir(project_dir) / slug
    if not change_dir.is_dir():
        print(f"Error: change '{slug}' not found in {changes.changes_dir(project_dir)}",
              file=sys.stderr)
        sys.exit(1)
    for filename in (
        changes.PROPOSAL_FILENAME,
        changes.TASKS_FILENAME,
        changes.DELTA_FILENAME,
    ):
        path = change_dir / filename
        print(f"=== {filename} ===")
        if path.exists():
            print(path.read_text().rstrip())
        else:
            print("(missing)")
        print()


def cmd_change_archive(project_path: str, slug: str, force: bool) -> None:
    project_dir = _change_project_dir(project_path)
    try:
        dest, incomplete, promoted = changes.archive_change(
            project_dir, slug, force=force)
    except changes.ChangeError as e:
        print(f"Error: {e}", file=sys.stderr)
        sys.exit(1)
    rel = dest.relative_to(project_dir)
    print(f"Archived '{slug}' → {rel}")
    if promoted:
        print(f"  Promoted delta into: {', '.join(promoted)}")
    print(f"  Updated {changes.CHANGELOG_FILENAME}")
    if incomplete:
        print(f"  Warning: archived with {incomplete} incomplete task(s)")


def cmd_clean(project_path: str) -> None:
    project_dir = Path(project_path).resolve()
    output_dir = project_dir / "output"
    if not output_dir.exists():
        print("Nothing to clean.")
        return
    shutil.rmtree(output_dir)
    print(f"Removed {output_dir}")


def cmd_shot(project_path: str, out_path: str, wait: float,
             golden: str | None = None, update_golden: bool = False,
             threshold: float = 0.0, diff_path: str | None = None) -> None:
    """Launch the game in VICE and capture a screenshot of the video window.

    Lets a model visually verify the running game: the emulator's X11
    window is grabbed with Xlib (no external screenshot tools needed)
    and saved as a PNG the model can read.  Pair with a VISION-CAPABLE
    model so the screenshots can actually be seen (see the README note
    "Agent verification").
    """
    project_dir = Path(project_path).resolve()
    if not (project_dir / "c64devk.yaml").exists():
        print(f"Error: no c64devk.yaml found in '{project_dir}'", file=sys.stderr)
        sys.exit(1)

    cmd_build(project_path)

    from .config import get_output_build_dir
    from .vice_bridge import launch_headless, ViceMonitor, capture_vice_window

    spec = ProjectSpec.from_dir(project_dir)
    prg_path = get_output_build_dir(project_dir) / spec.output

    proc = launch_headless(prg_path)
    if not proc:
        print("Error: VICE failed to start", file=sys.stderr)
        sys.exit(1)

    import time
    mon = ViceMonitor()
    try:
        if not mon.connect(timeout=10.0):
            print("Error: could not connect to VICE monitor", file=sys.stderr)
            mon.kill_vice(proc)
            sys.exit(1)
        mon.send("g")
        time.sleep(max(0.0, wait))
        if capture_vice_window(out_path, pid=proc.pid):
            print(f"Screenshot saved: {out_path}")
        else:
            print("Error: could not capture the VICE window "
                  "(python-xlib/Pillow missing, or no X11 window)", file=sys.stderr)
            mon.kill_vice(proc)
            sys.exit(1)
    finally:
        mon.kill_vice(proc)

    if golden:
        from .playtest import compare_png
        gp = Path(golden)
        if update_golden:
            gp.parent.mkdir(parents=True, exist_ok=True)
            shutil.copyfile(out_path, gp)
            print(f"Golden updated: {gp}")
        elif not gp.exists():
            print(f"Error: golden image '{gp}' does not exist "
                  "(use --update-golden to create it)", file=sys.stderr)
            sys.exit(1)
        else:
            dp = Path(diff_path) if diff_path else None
            ok, detail = compare_png(Path(out_path), gp, threshold, dp)
            print(f"Golden compare: {detail}")
            if not ok:
                if dp:
                    print(f"Diff image: {dp}")
                sys.exit(1)


def _qa_session_config(args) -> dict:
    from .playtest import load_script, discover_scripts, QAHarnessError
    project = Path(args.project).resolve()
    config: dict = {}
    script = getattr(args, "script", None)
    if script:
        config.update(load_script(Path(script)).config)
    else:
        try:
            for p in discover_scripts(project):
                config.update(load_script(p).config)
                break
        except QAHarnessError:
            pass
    for attr, key in (("start", "start"), ("frame_label", "frame_label"),
                      ("splash_label", "splash_label"),
                      ("state_label", "state_label")):
        val = getattr(args, attr, None)
        if val is not None:
            config[key] = val
    if getattr(args, "play_value", None) is not None:
        config["play_value"] = args.play_value
    if getattr(args, "state_max", None) is not None:
        config["state_max"] = args.state_max
    return config


def cmd_playtest(args: argparse.Namespace) -> None:
    from .playtest import QAHarnessError, QAOptions, run_playtest
    project = Path(args.project).resolve()
    options = QAOptions(
        update_golden=args.update_golden,
        threshold=args.threshold,
        golden_dir=Path(args.golden_dir) if args.golden_dir else None,
        artifacts_dir=Path(args.artifacts_dir) if args.artifacts_dir else None,
        frame_timeout=args.frame_timeout,
    )
    scripts = [Path(s) for s in args.scripts] if args.scripts else None
    try:
        ok = run_playtest(project, scripts=scripts, prg_override=args.prg,
                          symbols_override=args.symbols, options=options,
                          build=args.build)
    except QAHarnessError as exc:
        print(f"Error: {exc}", file=sys.stderr)
        sys.exit(1)
    if not ok:
        sys.exit(1)


def cmd_profile(args: argparse.Namespace) -> None:
    from .playtest import QAHarnessError, QAOptions, run_profile
    project = Path(args.project).resolve()
    config = _qa_session_config(args)
    try:
        ok = run_profile(
            project, prg_override=args.prg, symbols_override=args.symbols,
            config=config, frames=args.frames, label=args.label,
            from_label=args.from_label, to_label=args.to_label,
            options=QAOptions(), build=args.build)
    except QAHarnessError as exc:
        print(f"Error: {exc}", file=sys.stderr)
        sys.exit(1)
    if not ok:
        sys.exit(1)


def cmd_soak(args: argparse.Namespace) -> None:
    from .playtest import QAHarnessError, QAOptions, run_soak
    project = Path(args.project).resolve()
    config = _qa_session_config(args)
    try:
        ok = run_soak(
            project, prg_override=args.prg, symbols_override=args.symbols,
            config=config, seconds=args.seconds, seed=args.seed,
            fuzz=not args.idle, options=QAOptions(), build=args.build)
    except QAHarnessError as exc:
        print(f"Error: {exc}", file=sys.stderr)
        sys.exit(1)
    if not ok:
        sys.exit(1)


def cmd_audio(project_path: str, scene: str, out_path: str,
              duration: float, analyze: bool) -> None:
    """Capture + fingerprint the game's audio from a VICE session.

    "Ears" for agent-driven sound work: records the real PCM output
    (VICE -sound via ALSA) while a scripted scenario (a monitor-driven
    still vs moving death) runs, then prints per-window RMS/peak/
    centroid/tonality so sound states can be compared objectively.
    Visualise with `c64devk shot` + a vision-capable model.
    """
    project_dir = Path(project_path).resolve()
    if not (project_dir / "c64devk.yaml").exists():
        print(f"Error: no c64devk.yaml found in '{project_dir}'", file=sys.stderr)
        sys.exit(1)

    cmd_build(project_path)

    from .audio_diag import run as run_audio

    try:
        run_audio(project_dir, scene, Path(out_path), duration, analyze)
    except SystemExit as e:
        print(str(e), file=sys.stderr)
        sys.exit(1)


def cmd_image(args: argparse.Namespace) -> None:
    """Convert a PNG/JPG image to C64 multicolor/hires bitmap data."""
    try:
        from . import bitmap
    except ImportError:
        print("Error: c64devk image needs Pillow and numpy: "
              "pip install pillow numpy", file=sys.stderr)
        sys.exit(1)

    try:
        crop = bitmap.parse_crop(args.crop) if args.crop else None
        result = bitmap.convert_image(
            args.input,
            mode=args.mode,
            crop=crop,
            background=args.bg,
            dither=args.dither,
            dither_strength=args.dither_strength,
            detail_mask=not args.no_detail_mask,
            saturation=args.saturation,
            contrast=args.contrast,
        )
        name = args.name or Path(args.input).stem
        written = bitmap.save_outputs(
            result, args.out, name, formats=args.format,
            preview_scale=args.preview_scale)
    except bitmap.BitmapError as exc:
        print(f"Error: {exc}", file=sys.stderr)
        sys.exit(1)

    print(f"Converted {args.input} -> {result.mode} "
          f"{result.width}x{result.height} "
          f"({result.physical_width}x{result.height} physical)")
    print(f"  cells: {bitmap.CELLS_W * bitmap.CELLS_H}, "
          f"max colours/cell: {result.max_colors_per_cell}, "
          f"full cells: {result.full_cells}")
    print(f"  palette used: {', '.join(str(c) for c in result.colors_used)}")
    for key in ("bitmap", "screen", "color", "inc", "preview"):
        if key in written:
            print(f"  {key}: {written[key]}")


def cmd_setup() -> None:
    """Install and configure all dependencies interactively."""
    from .config import get_framework_dir

    print("C64DevKit Setup\n")

    # 1. PyYAML
    print("--- Python dependencies ---")
    try:
        import yaml
        print("  PyYAML: installed")
    except ImportError:
        print("  PyYAML: installing...")
        subprocess.run([sys.executable, "-m", "pip", "install", "pyyaml"],
                       capture_output=True)
        try:
            import yaml
            print("  PyYAML: installed")
        except ImportError:
            print("  PyYAML: FAILED — run: pip install pyyaml")
    for display, module, package in (
            ("Pillow (image)", "PIL", "pillow"),
            ("numpy (image)", "numpy", "numpy")):
        try:
            __import__(module)
            print(f"  {display}: installed")
        except ImportError:
            print(f"  {display}: optional — pip install {package}")

    # 2. ACME
    print("\n--- ACME assembler ---")
    acme_path = shutil.which("acme")
    if acme_path:
        result = subprocess.run([acme_path, "--version"], capture_output=True, text=True)
        ver = result.stdout.strip().split("\n")[0] if result.stdout else "unknown"
        print(f"  ACME: found ({ver})")
    else:
        print("  ACME: not found — compiling from source...")
        success = _install_acme()
        if success:
            print("  ACME: compiled and installed to ~/.local/bin")
        else:
            print("  ACME: FAILED — install manually: sudo apt install acme")
            print("         or: pip install acme")

    # 3. VICE ROMs
    print("\n--- VICE ROM files ---")
    vice = shutil.which("x64sc") or shutil.which("x64")
    if vice:
        print(f"  VICE: found ({vice})")
        rom_dir = Path.home() / ".c64devk" / "roms"
        succeed = True
        mapping = {
            "kernal-901227-03.bin": "kernal",
            "basic-901226-01.bin": "basic",
            "chargen-901225-01.bin": "chargen",
        }
        rom_src = Path("/usr/share/vice/C64")
        if not rom_src.exists():
            alt_dirs = ["/usr/share/vice/", "/usr/local/share/vice/"]
            for ad in alt_dirs:
                p = Path(ad) / "C64"
                if p.exists():
                    rom_src = p
                    break

        if rom_src.exists():
            rom_dir.mkdir(parents=True, exist_ok=True)
            for src_name, dst_name in mapping.items():
                src = rom_src / src_name
                dst = rom_dir / dst_name
                if not src.exists():
                    print(f"  ROM: {src_name} not found at {rom_src}")
                    succeed = False
                elif not dst.exists():
                    os.symlink(str(src), str(dst))
                    print(f"  ROM: {dst_name} → {src_name}")
                else:
                    print(f"  ROM: {dst_name} already set up")
        else:
            print(f"  ROM: C64 ROM directory not found (looked in {rom_src})")
            print(f"       Install VICE ROMs: sudo apt install vice")
            succeed = False

        if succeed:
            print("  VICE ROMs: ready")
    else:
        print("  VICE: not found — install: sudo apt install vice")

    # 4. PATH
    print("\n--- PATH setup ---")
    framework_bin = str(get_framework_dir() / "bin")
    path_parts = os.environ.get("PATH", "").split(":")
    if framework_bin in path_parts:
        print(f"  PATH: already includes {framework_bin}")
    else:
        rc_files = [Path.home() / f for f in [".bashrc", ".profile", ".zshrc"]]
        added = False
        for rc in rc_files:
            if rc.exists():
                content = rc.read_text()
                if framework_bin not in content:
                    with open(rc, "a") as f:
                        f.write(f'\nexport PATH="$PATH:{framework_bin}"  # c64devk\n')
                    print(f"  PATH: added to {rc}")
                    added = True
        if not added:
            print(f"  PATH: add this manually:")
            print(f'    export PATH="$PATH:{framework_bin}"')

    # 5. Verify
    print("\n--- Verification ---")
    cmd_doctor()
    print("\nSetup complete. Run 'c64devk new mygame' to create your first project.")


def _install_acme() -> bool:
    """Compile and install ACME to ~/.local/bin. Returns True on success."""

    local_bin = Path.home() / ".local" / "bin"
    local_bin.mkdir(parents=True, exist_ok=True)
    target = local_bin / "acme"

    if target.exists():
        return True

    tmpdir = Path(tempfile.mkdtemp(prefix="acme_"))
    try:
        # Clone ACME
        subprocess.run(
            ["git", "clone", "--depth", "1", "--branch", "0.96.5",
             "https://github.com/jan0sch/acme-crossassembler.git", str(tmpdir)],
            capture_output=True, timeout=30
        )
        srcdir = tmpdir / "src"
        if not srcdir.exists():
            return False

        subprocess.run(
            ["make", "-j", str(os.cpu_count() or 2), "-C", str(srcdir)],
            capture_output=True, timeout=60
        )
        acme_bin = srcdir / "acme"
        if acme_bin.exists():
            shutil.copy2(acme_bin, target)
            target.chmod(0o755)
            return True
    except (subprocess.TimeoutExpired, OSError):
        pass
    finally:
        shutil.rmtree(tmpdir, ignore_errors=True)

    return False


def _check_module(name: str) -> bool:
    import importlib.util
    return importlib.util.find_spec(name) is not None


def _check_binary(name: str, version_arg: str) -> str | None:
    try:
        result = subprocess.run(
            [name, version_arg],
            capture_output=True, text=True, timeout=5
        )
        output = result.stdout or result.stderr
        return output.strip().split("\n")[0] if output.strip() else "(found, no version output)"
    except (FileNotFoundError, subprocess.TimeoutExpired):
        return None


def _validate_spec(spec: ProjectSpec) -> list[str]:
    errors: list[str] = []
    if not spec.name:
        errors.append("c64devk.yaml: project.name is required")

    mem = spec.memory
    if mem.code_start >= mem.code_end:
        errors.append(f"c64devk.yaml: memory.code_start (${mem.code_start:04X}) "
                       f"must be < memory.code_end (${mem.code_end:04X})")
    if mem.code_end > 0xCFFF:
        errors.append(f"c64devk.yaml: memory.code_end (${mem.code_end:04X}) "
                       "must be < $D000 to avoid I/O region")
    if mem.sprite_data & 0x3F:
        errors.append(f"c64devk.yaml: memory.sprite_data (${mem.sprite_data:04X}) "
                       "must be 64-byte aligned (divisible by $40)")

    space = getattr(spec.screen, "coordinate_space", "screen")
    if space not in COORDINATE_SPACES:
        errors.append(
            f"c64devk.yaml: screen.coordinate_space '{space}' must be one of "
            + ", ".join(COORDINATE_SPACES)
        )
        space = "screen"
    max_x, max_y = (319, 199) if space == "screen" else (511, 255)

    seen: set[int] = set()
    for s in spec.sprites:
        if s.index < 0 or s.index > 7:
            errors.append(f"sprites.yaml: '{s.name}': index {s.index} must be 0-7")
        if s.index in seen:
            errors.append(f"sprites.yaml: '{s.name}': duplicate index {s.index}")
        seen.add(s.index)
        if s.x < 0 or s.x > max_x:
            errors.append(
                f"sprites.yaml: '{s.name}': x={s.x} must be 0-{max_x} "
                f"({space} coordinates)")
        if s.y < 0 or s.y > max_y:
            errors.append(
                f"sprites.yaml: '{s.name}': y={s.y} must be 0-{max_y} "
                f"({space} coordinates)")

    sprite_names = {s.name for s in spec.sprites}
    for b in spec.behaviors:
        for a in b.actions:
            for key in ("sprite", "sprites"):
                if key in a.params:
                    refs = a.params[key]
                    if isinstance(refs, str):
                        refs = [refs]
                    for ref in refs:
                        ref = ref.strip()
                        if ref and ref not in sprite_names and ref not in ("0", "1", "2", "3", "4", "5", "6", "7"):
                            errors.append(f"behaviors.yaml: '{b.name}' "
                                          f"references sprite '{ref}' which is not defined in sprites.yaml")
        for cs in b.collision_sprites:
            if cs not in sprite_names:
                errors.append(f"behaviors.yaml: '{b.name}' collision sprite "
                              f"'{cs}' is not defined in sprites.yaml")

    return errors


def _copy_tree(src: Path, dst: Path) -> None:
    if not dst.exists():
        dst.mkdir(parents=True)
    for item in src.iterdir():
        target = dst / item.name
        if item.is_dir():
            _copy_tree(item, target)
        else:
            shutil.copy2(item, target)


def _flags_from_options(args: argparse.Namespace) -> list[str]:
    """Translate the long CLI options into flag codes."""
    codes: list[str] = []
    attr_to_code = {opt.lstrip("-").replace("-", "_"): code
                    for opt, code in thec64.FLAG_LONG_OPTIONS}
    for attr, code in attr_to_code.items():
        if getattr(args, attr, False):
            codes.append(code)
    for bank in (args.bank or []):
        codes.append(thec64.VIC_BANK_FLAGS[bank])
    if args.reu:
        codes.append(thec64.REU_FLAG_CHOICES[args.reu])
    return codes


def cmd_flags(args: argparse.Namespace) -> None:
    """Create/inspect TheC64 filename flags on media files.

    Without --rename or --copy the command is a preview: it only prints
    what the flagged filename would be.
    """
    if args.explain and (args.rename or args.copy or args.set or args.strip):
        print("Error: --explain cannot be combined with --rename, --copy, "
              "--set or --strip", file=sys.stderr)
        sys.exit(1)

    adding = bool(_flags_from_options(args))
    if args.strip and (adding or args.set):
        print("Error: --strip cannot be combined with flag options or --set",
              file=sys.stderr)
        sys.exit(1)
    if args.rename and args.copy:
        print("Error: choose --rename or --copy, not both", file=sys.stderr)
        sys.exit(1)

    had_errors = False
    for file_arg in args.files:
        path = Path(file_arg)
        if not path.exists():
            print(f"Error: '{path}' does not exist", file=sys.stderr)
            had_errors = True
            continue

        stem, flags, ext = thec64.split_flags(path.name)

        if args.explain:
            print(f"{path.name}:")
            if not flags:
                print("  (no filename flags)")
            else:
                for code in flags:
                    print(f"  {code}  {thec64.FLAG_DESCRIPTIONS[code]}")
            continue

        if args.strip:
            new_flags: list[str] = []
        elif args.set:
            try:
                new_flags = thec64.parse_flag_string(args.set)
            except ValueError as exc:
                print(f"Error: {exc}", file=sys.stderr)
                had_errors = True
                continue
        else:
            existing = flags
            if args.reu:
                # REU sizes are mutually exclusive — the new choice
                # replaces whatever size was flagged before.
                existing = [f for f in existing
                            if f not in ("R5", "R2", "RM")]
            new_flags = thec64.dedupe_flags(existing + _flags_from_options(args))

        new_name = thec64.build_flag_name(stem, new_flags, ext)
        errors = thec64.validate_flags(new_flags, ext)

        print(f"{path.name} -> {new_name}")
        if not new_flags and not args.strip:
            print("  (no flags specified — add options like --c64 --pal, "
                  "see --help)")

        sidecar = path.parent / f"{new_name.rsplit('.', 1)[0]}.cjm"
        if sidecar.exists():
            print(f"  note: {sidecar.name} exists — a CJM trumps filename "
                  "flags on this file")

        if errors:
            for err in errors:
                print(f"  Error: {err}", file=sys.stderr)
            had_errors = True
            continue

        target = path.parent / new_name
        if new_name == path.name:
            print("  (unchanged)")
            continue
        if args.rename:
            if target.exists():
                print(f"  Error: '{target}' already exists", file=sys.stderr)
                had_errors = True
                continue
            path.rename(target)
            print(f"  renamed -> {target}")
        elif args.copy:
            copy_dir = Path(args.copy)
            copy_dir.mkdir(parents=True, exist_ok=True)
            dest = copy_dir / new_name
            if dest.exists():
                print(f"  Error: '{dest}' already exists", file=sys.stderr)
                had_errors = True
                continue
            shutil.copy2(path, dest)
            print(f"  copied -> {dest}")
        else:
            print("  (preview only — add --rename or --copy to apply)")

    if had_errors:
        sys.exit(1)


def cmd_cjm(args: argparse.Namespace) -> None:
    """Generate a TheC64 CJM configuration file."""
    if args.preset:
        config = thec64.CjmConfig(
            computer=thec64.PRESETS[args.preset].computer,
            video=thec64.PRESETS[args.preset].video,
            options=list(thec64.PRESETS[args.preset].options),
            vertical_shift=thec64.PRESETS[args.preset].vertical_shift,
            joysticks=[
                thec64.Joystick(port=j.port, primary=j.primary,
                                buttons=list(j.buttons))
                for j in thec64.PRESETS[args.preset].joysticks
            ],
            mouse=thec64.PRESETS[args.preset].mouse,
        )
    else:
        config = thec64.CjmConfig()

    if args.c64:
        config.computer = "c64"
    elif args.vic20:
        config.computer = "vic20"
    if args.video:
        config.video = args.video
    if args.reu:
        config.computer = "c64"
        config.options = [o for o in config.options
                          if o not in thec64.CJM_X_C64]
        config.options.append(thec64.REU_CHOICES[args.reu])
    if args.option:
        config.options.extend(args.option)
    if args.vertical_shift is not None:
        config.vertical_shift = args.vertical_shift
    if args.mouse is not None:
        config.mouse = args.mouse
    if args.buttons:
        entries = [b.strip().upper() for b in args.buttons.split(",")]
        if len(entries) > 15:
            print(f"Error: --buttons needs at most 15 entries (got "
                  f"{len(entries)}) — order: "
                  f"{', '.join(thec64.JOYSTICK_POSITIONS)}", file=sys.stderr)
            sys.exit(1)
        entries += [""] * (15 - len(entries))
        port = args.port or 1
        if config.joysticks:
            config.joysticks = [thec64.Joystick(port=port, primary=True,
                                                buttons=entries)]
        else:
            config.joysticks = [thec64.Joystick(port=port, primary=True,
                                                buttons=entries)]
    elif args.port and config.joysticks:
        config.joysticks[0].port = args.port

    errors = thec64.validate_cjm(config)
    if errors:
        for err in errors:
            print(f"Error: {err}", file=sys.stderr)
        sys.exit(1)

    if args.default:
        base = thec64.CJM_DEFAULT_FILENAME.removesuffix(".cjm")
    elif args.name:
        # The CJM basename must match the media filename exactly — keep
        # any filename flags, drop only the media extension.
        stem, flags, _ext = thec64.split_flags(args.name)
        base = thec64.build_flag_name(stem, flags, "")
    else:
        print("Error: provide --name BASE (or --default for a folder-wide "
              "thec64-default.cjm)", file=sys.stderr)
        sys.exit(1)

    content = config.generate()
    if not content:
        print("Error: nothing to write — give at least one option "
              "(--preset, --video, --buttons, ...)", file=sys.stderr)
        sys.exit(1)

    out_dir = Path(args.out)
    out_dir.mkdir(parents=True, exist_ok=True)
    out_path = out_dir / f"{base}.cjm"
    out_path.write_text(content)
    print(f"CJM written: {out_path}")
    print()
    print(content, end="")


GEOS_DISK_EXTS = (".d64", ".g64")


def _find_geos_disks(directory: Path) -> list[Path]:
    disks = [p for p in directory.iterdir()
             if p.is_file() and p.suffix.lower() in GEOS_DISK_EXTS]
    return sorted(disks, key=lambda p: p.name.lower())


def _print_geos_next_steps(mouse: bool, reu: str) -> None:
    print()
    print("Next steps (TheC64 Maxi/Mini):")
    print("  1. Copy the disks (and any .cjm) to a FAT32-formatted USB stick.")
    print("  2. Firmware requirements: REU needs >= 1.5.2; the 1351 mouse "
          "needs >= 1.6.1.")
    if not mouse:
        print("     No-mouse route: set GEOS's input driver to JOYSTICK "
          "(C= + I opens the selector).")
    if reu != "none":
        print("  3. Keep the suffix identical on EVERY disk of the set — "
              "swapping a differently-flagged disk reconfigures the "
              "machine mid-session and breaks GEOS's REU RAM disk.")
    print("  4. Use unkeyed GEOS images (Cenbe/Lyon Labs set); keyed "
          "originals can halt on a key mismatch.")
    print("  5. If boot still hangs, hold the third joystick button (C) "
          "while launching to disable the built-in fastloader.")


def cmd_geos(args: argparse.Namespace) -> None:
    """Prepare a folder of GEOS disks for TheC64.

    Applies one uniform flag suffix to every disk in the folder
    (recommended: flags re-apply on mid-session disk swap) or, with
    --cjm, writes a thec64-default.cjm instead.  Optionally sanity-boots
    the disk in VICE with REU attached.
    """
    if args.rename and args.copy:
        print("Error: choose --rename or --copy, not both", file=sys.stderr)
        sys.exit(1)
    if args.copy and args.cjm:
        print("Error: --cjm writes one file; --copy does not apply",
              file=sys.stderr)
        sys.exit(1)

    reu = None if args.reu == "none" else args.reu
    directory = Path(args.dir)
    if not directory.is_dir():
        print(f"Error: '{directory}' is not a directory", file=sys.stderr)
        sys.exit(1)

    if args.cjm:
        config = thec64.geos_cjm_config(video=args.video, reu=reu,
                                        mouse=not args.no_mouse)
        errors = thec64.validate_cjm(config)
        if errors:
            for err in errors:
                print(f"Error: {err}", file=sys.stderr)
            sys.exit(1)
        out_dir = directory
        out_path = out_dir / thec64.CJM_DEFAULT_FILENAME
        content = config.generate()
        out_path.write_text(content)
        print(f"CJM written: {out_path}")
        print()
        print(content, end="")
        _print_geos_next_steps(not args.no_mouse, args.reu)
        return

    disks = _find_geos_disks(directory)
    if not disks:
        print(f"Error: no .d64/.g64 images found in '{directory}'.",
              file=sys.stderr)
        print(file=sys.stderr)
        print("Get GEOS 64 v2.0 (boot + utility disks) from "
              "https://zimmers.net/anonftp/pub/cbm/geos/c64/", file=sys.stderr)
        print("(geos20_d64.zip). Prefer unkeyed images; place the .d64 "
              "files in the folder and re-run.", file=sys.stderr)
        sys.exit(1)

    codes = thec64.geos_flag_codes(video=args.video, reu=reu,
                                   mouse=not args.no_mouse)
    suffix = "".join(codes)
    errors = thec64.validate_flags(codes, ".d64")
    if errors:
        for err in errors:
            print(f"Error: {err}", file=sys.stderr)
        sys.exit(1)

    print(f"Uniform suffix for the set: _{suffix}  "
          f"(video={args.video}, reu={reu or 'none'}, "
          f"mouse={'yes' if not args.no_mouse else 'no (J1)'})")
    print()

    had_errors = False
    for disk in disks:
        stem, old_flags, ext = thec64.split_flags(disk.name)
        new_name = thec64.build_flag_name(stem, codes, ext)
        target = disk.parent / new_name
        replaced = "".join(old_flags) if old_flags else "(none)"
        print(f"{disk.name} -> {new_name}   [was: {replaced}]")
        if new_name == disk.name:
            print("  (already uniform)")
            continue
        if args.rename:
            if target.exists():
                print(f"  Error: '{target}' already exists", file=sys.stderr)
                had_errors = True
                continue
            disk.rename(target)
            print(f"  renamed -> {target}")
        elif args.copy:
            copy_dir = Path(args.copy)
            copy_dir.mkdir(parents=True, exist_ok=True)
            dest = copy_dir / new_name
            if dest.exists():
                print(f"  Error: '{dest}' already exists", file=sys.stderr)
                had_errors = True
                continue
            shutil.copy2(disk, dest)
            print(f"  copied -> {dest}")
        else:
            print("  (preview only — add --rename or --copy to apply)")

    if had_errors:
        sys.exit(1)

    if args.vice:
        _geos_vice_boot(directory, disks, args)
    else:
        _print_geos_next_steps(not args.no_mouse, args.reu)


def _geos_vice_boot(directory: Path, disks: list[Path],
                    args: argparse.Namespace) -> None:
    """Sanity-boot a GEOS disk in VICE with the REU attached."""
    from .vice_bridge import _setup_roms

    vice = shutil.which("x64") or shutil.which("x64sc")
    if not vice:
        print("Error: VICE (x64) not found — install: sudo apt install vice",
              file=sys.stderr)
        sys.exit(1)

    if args.disk:
        boot = Path(args.disk)
    else:
        boot = next((d for d in disks if "geos" in d.stem.lower()), disks[0])
    if not boot.exists():
        print(f"Error: boot disk '{boot}' not found", file=sys.stderr)
        sys.exit(1)

    # VICE looks for its ROMs in the current directory — run from the
    # framework's ROM dir like the rest of the toolchain (vice_bridge).
    rom_dir = Path.home() / ".c64devk" / "roms"
    if not (rom_dir / "kernal").exists():
        _setup_roms(rom_dir)

    cmd = [vice, "-autostart", str(boot.resolve())]
    reu_image = None
    if args.reu != "none":
        kib = {"512": 512, "2048": 2048, "16m": 16384}[args.reu]
        reu_image = directory / "geos.reu"
        if not reu_image.exists():
            reu_image.write_bytes(b"\x00" * (kib * 1024))
            print(f"REU image created: {reu_image} ({kib} kB)")
        cmd += ["-reu", "-reuimage", str(reu_image.resolve()),
                "-reusize", str(kib), "-reuimagerw"]
    cmd.append("-pal" if args.video == "pal" else "-ntsc")

    print(f"Launching VICE: {' '.join(cmd)}")
    proc = subprocess.Popen(cmd, cwd=str(rom_dir), start_new_session=True)
    print(f"VICE running as PID {proc.pid}.")
    print("GEOS should boot to the deskTop. Close VICE when satisfied; "
          "the REU image persists for future sessions.")
    _print_geos_next_steps(not args.no_mouse, args.reu)
