"""Argparse entry point for the ``motionforge`` CLI."""

from __future__ import annotations

import argparse
import logging
import sys
from collections.abc import Sequence

from rich.console import Console

from motionforge import __version__
from motionforge.cli.commands import (
    cmd_benchmark,
    cmd_doctor,
    cmd_list,
    cmd_new,
    cmd_preview,
    cmd_render,
    cmd_validate,
)
from motionforge.core.exceptions import MotionForgeError

_err_console = Console(stderr=True)


def _add_common_scene_args(parser: argparse.ArgumentParser) -> None:
    parser.add_argument("scene", help="Scene .py file path, built-in example name, or module path.")
    parser.add_argument("--config", "-c", help="Path to YAML scene configuration file.")
    parser.add_argument(
        "--preset", "-p", help="Preset name (shorts, landscape, square, draft) or YAML path."
    )
    parser.add_argument("--width", type=int, help="Override video width in pixels.")
    parser.add_argument("--height", type=int, help="Override video height in pixels.")
    parser.add_argument("--fps", type=int, help="Override video frame rate.")
    parser.add_argument("--duration", type=float, help="Override video duration in seconds.")
    parser.add_argument("--seed", type=int, help="Override deterministic RNG seed.")
    parser.add_argument(
        "--tick-rate", dest="tick_rate", type=int, help="Override physics tick rate (Hz)."
    )
    parser.add_argument("--backend", help="Override physics backend (custom, pymunk).")


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="motionforge",
        description="MotionForge — Extensible 2D physics animation and video generation framework.",
    )
    parser.add_argument("--version", action="version", version=f"motionforge {__version__}")

    sub = parser.add_subparsers(dest="command", required=True)

    # list
    p_list = sub.add_parser("list", help="List built-in example and registered scenes.")
    p_list.set_defaults(func=cmd_list)

    # preview
    p_prev = sub.add_parser(
        "preview", help="Preview a scene interactively with synchronized sound."
    )
    _add_common_scene_args(p_prev)
    p_prev.add_argument("--no-audio", action="store_true", help="Disable preview audio.")
    p_prev.set_defaults(func=cmd_preview)

    # render
    p_ren = sub.add_parser("render", help="Render a scene headlessly to MP4 (H.264 + AAC).")
    _add_common_scene_args(p_ren)
    p_ren.add_argument("--output", "-o", help="Output MP4 file path.")
    p_ren.add_argument("--mode", choices=["streaming", "frames"], help="Export strategy.")
    p_ren.add_argument(
        "--resume", action="store_true", help="Resume an interrupted frame-sequence render."
    )
    p_ren.add_argument(
        "--temp-dir", dest="temp_dir", help="Temporary directory for frame-sequence exports."
    )
    p_ren.add_argument(
        "--codec", help="Video encoder (auto, libx264, h264_nvenc, h264_videotoolbox, ...)."
    )
    p_ren.add_argument("--quality", type=int, help="Encoder quality/CRF (0..51, lower is sharper).")
    p_ren.add_argument(
        "--no-hw", action="store_true", help="Disable hardware encoding and use CPU libx264."
    )
    p_ren.add_argument(
        "--save-wav", action="store_true", help="Keep standalone 48 kHz WAV alongside MP4."
    )
    p_ren.add_argument("--no-audio", action="store_true", help="Render video without audio track.")
    p_ren.add_argument(
        "--transparent", action="store_true", help="Enable transparent background (PNG frames)."
    )
    p_ren.add_argument("-q", "--quiet", action="store_true", help="Suppress progress display.")
    p_ren.add_argument("--debug", action="store_true", help="Enable debug logging.")
    p_ren.set_defaults(func=cmd_render)

    # new
    p_new = sub.add_parser("new", help="Create a new single-file scene template and config.")
    p_new.add_argument("name", help="Name of the new scene directory and class.")
    p_new.add_argument("--dir", help="Parent directory where the scene folder will be created.")
    p_new.add_argument("--force", action="store_true", help="Overwrite existing scene.py.")
    p_new.set_defaults(func=cmd_new)

    # validate
    p_val = sub.add_parser(
        "validate", help="Validate scene loading, configuration, and initial ticks."
    )
    _add_common_scene_args(p_val)
    p_val.set_defaults(func=cmd_validate)

    # doctor
    p_doc = sub.add_parser("doctor", help="Inspect Python, Pygame, FFmpeg, encoders, and backends.")
    p_doc.set_defaults(func=cmd_doctor)

    # benchmark
    p_bench = sub.add_parser(
        "benchmark", help="Measure headless physics, draw, audio, and encode throughput."
    )
    p_bench.add_argument("scene", nargs="?", default="bouncing_ball", help="Scene to benchmark.")
    p_bench.add_argument("--width", type=int, default=1080)
    p_bench.add_argument("--height", type=int, default=1920)
    p_bench.add_argument("--fps", type=int, default=60)
    p_bench.add_argument("--duration", type=float, default=5.0)
    p_bench.set_defaults(func=cmd_benchmark)

    return parser


def main(argv: Sequence[str] | None = None) -> int:
    parser = build_parser()
    args = parser.parse_args(argv)

    level = logging.DEBUG if getattr(args, "debug", False) else logging.WARNING
    logging.basicConfig(level=level, format="%(levelname)s %(name)s: %(message)s")

    try:
        return int(args.func(args))
    except MotionForgeError as exc:
        _err_console.print(f"[bold red]Error:[/bold red] {exc}")
        return 1
    except KeyboardInterrupt:
        _err_console.print("\n[yellow]Interrupted by user.[/yellow]")
        return 130


if __name__ == "__main__":
    sys.exit(main())
