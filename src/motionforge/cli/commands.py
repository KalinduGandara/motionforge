"""CLI command implementations for MotionForge."""

from __future__ import annotations

import importlib.util
import os
import platform
import tempfile
import time
from argparse import Namespace
from pathlib import Path
from typing import Any

from rich.console import Console
from rich.table import Table

from motionforge import __version__
from motionforge.core.config import Config, load_config
from motionforge.export.ffmpeg import (
    detect_usable_encoders,
    find_ffmpeg,
    get_ffmpeg_version,
)
from motionforge.extensions.registry import registry
from motionforge.physics.pymunk_backend import is_pymunk_available
from motionforge.runtime.engine import SimulationEngine
from motionforge.runtime.offline import OfflineRunner
from motionforge.runtime.preview import PreviewRunner
from motionforge.scene.loader import LoadedScene, discover_example_scenes, load_scene

console = Console()


def _build_overrides(args: Namespace) -> dict[str, Any]:
    overrides: dict[str, Any] = {}
    mapping = {
        "width": "video.width",
        "height": "video.height",
        "fps": "video.fps",
        "duration": "video.duration",
        "seed": "simulation.seed",
        "tick_rate": "simulation.tick_rate",
        "backend": "physics.backend",
        "mode": "export.mode",
        "codec": "export.codec",
        "quality": "export.quality",
        "resume": "export.resume",
        "save_wav": "export.save_wav",
        "temp_dir": "export.temporary_dir",
    }
    for attr, dotted in mapping.items():
        val = getattr(args, attr, None)
        if val is not None:
            overrides[dotted] = val
    if getattr(args, "no_hw", False):
        overrides["export.hardware_encoding"] = False
    if getattr(args, "no_audio", False):
        overrides["audio.enabled"] = False
    if getattr(args, "transparent", False):
        overrides["video.transparent"] = True
    return overrides


def _resolve_scene_and_config(args: Namespace) -> tuple[LoadedScene, Config]:
    loaded = load_scene(args.scene)
    config_path = getattr(args, "config", None) or loaded.default_config_path
    preset = getattr(args, "preset", None)
    overrides = _build_overrides(args)
    cfg = load_config(preset=preset, config_path=config_path, overrides=overrides)
    return loaded, cfg


def cmd_list(_args: Namespace) -> int:
    examples = discover_example_scenes()
    registered = registry.list_scenes()

    table = Table(title="Available MotionForge Scenes")
    table.add_column("Name", style="bold cyan")
    table.add_column("Source", style="green")
    table.add_column("Path / Type")

    for name, path in examples.items():
        table.add_row(name, "example", str(path))
    for name in registered:
        table.add_row(name, "registered", registry.get_scene(name).__name__)

    if not examples and not registered:
        console.print("[yellow]No example or registered scenes found.[/yellow]")
    else:
        console.print(table)
    return 0


def cmd_preview(args: Namespace) -> int:
    loaded, cfg = _resolve_scene_and_config(args)
    runner = PreviewRunner(loaded, cfg)
    runner.run()
    return 0


def cmd_render(args: Namespace) -> int:
    loaded, cfg = _resolve_scene_and_config(args)
    verbosity = "quiet" if args.quiet else ("debug" if args.debug else "normal")
    runner = OfflineRunner(
        loaded,
        cfg,
        output_path=args.output,
        temp_dir=args.temp_dir,
        verbosity=verbosity,
    )
    result = runner.run()
    if not args.quiet:
        console.print(
            f"[bold green]Render complete:[/bold green] {result.output_path} "
            f"({result.frames_rendered} frames, encoder={result.encoder}, "
            f"{result.stats.elapsed:.2f}s, {result.stats.avg_fps:.1f} FPS)"
        )
    return 0


def cmd_validate(args: Namespace) -> int:
    loaded, cfg = _resolve_scene_and_config(args)
    scene_dir = loaded.source_path.parent if loaded.source_path else None
    engine = SimulationEngine(
        loaded.scene_cls, cfg, scene_dir=scene_dir, enable_preview_audio=False
    )
    try:
        engine.initialize()
        for _ in range(min(10, cfg.simulation.tick_rate)):
            engine.step_tick()
    finally:
        engine.teardown()

    console.print(
        f"[bold green]OK[/bold green] Scene [cyan]{loaded.identifier}[/cyan] validated "
        f"({cfg.video.width}x{cfg.video.height} @ {cfg.video.fps} FPS, "
        f"physics={cfg.physics.backend}, entities={len(engine.world)})."
    )
    return 0


def cmd_new(args: Namespace) -> int:
    name = args.name.strip()
    if not name.replace("_", "").replace("-", "").isalnum():
        console.print(f"[red]Invalid scene name: {name!r}[/red]")
        return 1

    class_name = "".join(part.capitalize() for part in name.replace("-", "_").split("_") if part)
    target_dir = Path(args.dir) / name if args.dir else Path(name)
    target_dir.mkdir(parents=True, exist_ok=True)

    scene_file = target_dir / "scene.py"
    cfg_file = target_dir / "config.yaml"

    if scene_file.exists() and not args.force:
        console.print(f"[red]Refusing to overwrite existing {scene_file} (pass --force).[/red]")
        return 1

    scene_template = f'''"""Custom MotionForge scene: {class_name}."""

from motionforge import (
    Circle,
    CollisionEvent,
    CollisionPhase,
    Color,
    Flash,
    Glow,
    Ring,
    Scene,
    Sound,
    Trail,
)


class {class_name}(Scene):
    name = "{class_name}"

    def setup(self) -> None:
        ring_radius = float(self.params.get("ring_radius", 420.0))
        ball_radius = float(self.params.get("ball_radius", 22.0))

        self.ring = self.world.add(
            Ring(
                radius=ring_radius,
                thickness=6.0,
                color=Color.WHITE,
                restitution=1.0,
            )
        )
        self.ring.add_effect(Glow(radius=14, intensity=0.4))

        self.ball = self.world.add(
            Circle(
                radius=ball_radius,
                position=(0.0, -80.0),
                velocity=(280.0, -120.0),
                color=Color.CYAN,
                restitution=1.0,
            )
        )
        self.ball.add_effect(Glow(radius=26, intensity=0.85))
        self.ball.add_effect(Trail(length=32, opacity=0.7))
        self.flash = Flash(duration=0.14)
        self.ball.add_effect(self.flash)

        self.events.subscribe(CollisionEvent, self.on_collision)

    def on_collision(self, event: CollisionEvent) -> None:
        if event.phase != CollisionPhase.BEGIN or not event.involves(self.ball):
            return
        self.flash.trigger()
        pan = self.audio.pan_from_x(event.position[0], self.config.video.width * 0.5)
        self.audio.play(
            Sound.pluck(frequency=440.0),
            at=event.time,
            volume=0.75,
            pan=pan,
            entity_id=self.ball.id,
        )
'''

    cfg_template = """video:
  width: 1080
  height: 1920
  fps: 60
  duration: 15.0
  background: "#080810"

simulation:
  tick_rate: 240
  seed: 42

physics:
  backend: custom
  gravity: [0, 980]
  restitution: 1.0

scene:
  ring_radius: 420
  ball_radius: 22
"""

    scene_file.write_text(scene_template, encoding="utf-8")
    cfg_file.write_text(cfg_template, encoding="utf-8")
    console.print(f"[bold green]Created scene template:[/bold green] {scene_file}")
    console.print(f"Preview with: [cyan]motionforge preview {scene_file}[/cyan]")
    console.print(f"Render with:  [cyan]motionforge render {scene_file}[/cyan]")
    return 0


def cmd_doctor(_args: Namespace) -> int:
    table = Table(title=f"MotionForge Doctor (v{__version__})")
    table.add_column("Component", style="bold cyan")
    table.add_column("Status")
    table.add_column("Details")

    table.add_row(
        "Python",
        "[green]OK[/green]",
        f"{platform.python_version()} ({platform.system()} {platform.machine()}, {os.cpu_count()} CPUs)",
    )

    try:
        import numpy

        table.add_row("NumPy", "[green]OK[/green]", numpy.__version__)
    except ImportError:
        table.add_row("NumPy", "[red]MISSING[/red]", "Install numpy")

    try:
        os.environ.setdefault("PYGAME_HIDE_SUPPORT_PROMPT", "1")
        import pygame

        table.add_row("Pygame CE", "[green]OK[/green]", pygame.version.ver)
    except ImportError:
        table.add_row("Pygame CE", "[red]MISSING[/red]", "Install pygame-ce")

    ffmpeg_bin = find_ffmpeg()
    if ffmpeg_bin:
        ver = get_ffmpeg_version(ffmpeg_bin) or ffmpeg_bin
        table.add_row("FFmpeg", "[green]OK[/green]", ver)
        usable = detect_usable_encoders(ffmpeg_bin)
        if usable:
            table.add_row("Usable H.264 Encoders", "[green]OK[/green]", ", ".join(usable))
        else:
            table.add_row(
                "Usable H.264 Encoders", "[red]NONE[/red]", "No usable H.264 encoder found"
            )
    else:
        table.add_row(
            "FFmpeg",
            "[red]MISSING[/red]",
            "Install FFmpeg and add to PATH (required for MP4 export)",
        )

    if is_pymunk_available():
        import pymunk

        table.add_row("Pymunk (optional)", "[green]OK[/green]", pymunk.version)
    else:
        table.add_row(
            "Pymunk (optional)", "[yellow]Not installed[/yellow]", "pip install motionforge[pymunk]"
        )

    has_scipy = importlib.util.find_spec("scipy") is not None
    table.add_row(
        "SciPy (optional)",
        "[green]OK[/green]" if has_scipy else "[yellow]Not installed[/yellow]",
        "Available" if has_scipy else "Optional (core synthesis uses NumPy)",
    )

    # Check preview audio availability safely
    audio_status = "[yellow]Unavailable[/yellow]"
    audio_detail = "Headless/no audio output (offline WAV export unaffected)"
    try:
        import pygame.mixer as pg_mixer

        was_init = pg_mixer.get_init()
        if not was_init:
            pg_mixer.init(frequency=48000, size=-16, channels=2, buffer=512)
        audio_status = "[green]OK[/green]"
        audio_detail = f"Pygame Mixer {pg_mixer.get_init()}"
        if not was_init:
            pg_mixer.quit()
    except Exception:
        pass
    table.add_row("Preview Audio", audio_status, audio_detail)

    console.print(table)
    return 0


def cmd_benchmark(args: Namespace) -> int:
    target = args.scene or "bouncing_ball"
    loaded = load_scene(target)
    cfg = load_config(
        config_path=loaded.default_config_path,
        overrides={
            "video.width": args.width,
            "video.height": args.height,
            "video.fps": args.fps,
            "video.duration": args.duration,
            "export.mode": "streaming",
            "export.save_metadata": False,
        },
    )

    with tempfile.TemporaryDirectory(prefix="motionforge_bench_") as tmp:
        out_mp4 = Path(tmp) / "benchmark.mp4"
        t0 = time.perf_counter()
        runner = OfflineRunner(loaded, cfg, output_path=out_mp4, verbosity="quiet")
        res = runner.run()
        total_wall = time.perf_counter() - t0

    st = res.stats
    table = Table(title=f"MotionForge Benchmark — {st.scene_name}")
    table.add_column("Metric", style="bold cyan")
    table.add_column("Value", justify="right")

    table.add_row("Resolution & FPS", f"{st.width}x{st.height} @ {st.fps} FPS")
    table.add_row("Physics Rate", f"{st.tick_rate} Hz ({cfg.physics.backend})")
    table.add_row("Encoder", res.encoder)
    table.add_row("Frames Rendered", str(res.frames_rendered))
    table.add_row("Physics Time", f"{st.physics_seconds:.3f} s")
    table.add_row("Frame Draw Time", f"{st.render_seconds:.3f} s")
    table.add_row("Frame Convert Time", f"{st.convert_seconds:.3f} s")
    table.add_row("Audio Mixing Time", f"{st.audio_seconds:.3f} s")
    table.add_row("Video Encode/Write Time", f"{st.encode_seconds:.3f} s")
    table.add_row("Total Wall Time", f"{total_wall:.3f} s")
    table.add_row("Effective Throughput", f"{res.frames_rendered / max(1e-6, total_wall):.1f} FPS")
    console.print(table)
    return 0
