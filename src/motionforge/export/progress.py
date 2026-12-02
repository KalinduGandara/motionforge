"""Rich live progress reporting and structured timing telemetry for offline renders."""

from __future__ import annotations

import time
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

from rich.console import Console
from rich.live import Live
from rich.panel import Panel
from rich.table import Table


@dataclass
class RenderStats:
    """Mutable telemetry updated during offline simulation, rendering, audio, and export."""

    scene_name: str
    width: int
    height: int
    fps: int
    tick_rate: int
    renderer_name: str
    encoder_name: str
    export_mode: str
    output_path: Path
    total_frames: int

    current_frame: int = 0
    skipped_frames: int = 0
    sim_time: float = 0.0
    entity_count: int = 0
    collision_count: int = 0
    audio_event_count: int = 0

    start_wall: float = field(default_factory=time.perf_counter)
    physics_seconds: float = 0.0
    render_seconds: float = 0.0
    convert_seconds: float = 0.0
    audio_seconds: float = 0.0
    encode_seconds: float = 0.0

    stages: dict[str, str] = field(default_factory=dict)

    def __post_init__(self) -> None:
        if not self.stages:
            if self.export_mode == "streaming":
                self.stages = {
                    "Simulation and rendering": "Pending",
                    "Video encoding": "Pending",
                    "Audio mixing": "Pending",
                    "Final muxing": "Pending",
                }
            else:
                self.stages = {
                    "Simulation and frame export": "Pending",
                    "Audio mixing": "Pending",
                    "Video encoding and muxing": "Pending",
                }

    @property
    def elapsed(self) -> float:
        return max(1e-6, time.perf_counter() - self.start_wall)

    @property
    def rendered_this_run(self) -> int:
        return max(0, self.current_frame - self.skipped_frames)

    @property
    def avg_fps(self) -> float:
        return self.rendered_this_run / self.elapsed

    @property
    def progress_pct(self) -> float:
        if self.total_frames <= 0:
            return 100.0
        return min(100.0, (self.current_frame / self.total_frames) * 100.0)

    @property
    def eta_seconds(self) -> float:
        remaining = max(0, self.total_frames - self.current_frame)
        if remaining == 0:
            return 0.0
        fps = self.avg_fps
        return (remaining / fps) if fps > 0.1 else 0.0

    def to_metadata_dict(self) -> dict[str, Any]:
        return {
            "scene_name": self.scene_name,
            "resolution": f"{self.width}x{self.height}",
            "fps": self.fps,
            "tick_rate": self.tick_rate,
            "renderer": self.renderer_name,
            "encoder": self.encoder_name,
            "export_mode": self.export_mode,
            "output_path": str(self.output_path),
            "frames_rendered": self.current_frame,
            "total_frames": self.total_frames,
            "skipped_frames_on_resume": self.skipped_frames,
            "simulation_time_seconds": round(self.sim_time, 4),
            "collision_events": self.collision_count,
            "audio_events": self.audio_event_count,
            "timings": {
                "total_wall_seconds": round(self.elapsed, 4),
                "physics_seconds": round(self.physics_seconds, 4),
                "render_seconds": round(self.render_seconds, 4),
                "convert_seconds": round(self.convert_seconds, 4),
                "audio_seconds": round(self.audio_seconds, 4),
                "encode_seconds": round(self.encode_seconds, 4),
                "average_render_fps": round(self.avg_fps, 2),
            },
        }


def _fmt_duration(seconds: float) -> str:
    s = max(0, round(seconds))
    if s < 60:
        return f"{s}s"
    m, rem = divmod(s, 60)
    return f"{m}m {rem:02d}s"


class RenderProgressDisplay:
    """Rich terminal progress view supporting quiet, normal, and debug verbosity."""

    def __init__(self, stats: RenderStats, *, verbosity: str = "normal") -> None:
        self.stats = stats
        self.verbosity = verbosity
        self._console = Console(stderr=False)
        self._live: Live | None = None
        self._last_refresh: float = 0.0

    def _build_renderable(self) -> Panel:
        st = self.stats
        grid = Table.grid(padding=(0, 2))
        grid.add_column(style="bold cyan", justify="right")
        grid.add_column()

        grid.add_row("Scene", st.scene_name)
        grid.add_row("Resolution", f"{st.width}x{st.height} @ {st.fps} FPS ({st.tick_rate} Hz sim)")
        grid.add_row("Renderer / Encoder", f"{st.renderer_name} / {st.encoder_name}")
        grid.add_row("Output", str(st.output_path))
        grid.add_row("", "")
        grid.add_row(
            "Progress", f"{st.progress_pct:5.1f}%  ({st.current_frame} / {st.total_frames} frames)"
        )
        grid.add_row("Render speed", f"{st.avg_fps:6.1f} FPS   (sim t={st.sim_time:.2f}s)")
        grid.add_row(
            "Counters",
            f"Entities: {st.entity_count}   Collisions: {st.collision_count}   Audio events: {st.audio_event_count}",
        )
        grid.add_row(
            "Timing",
            f"Elapsed: {_fmt_duration(st.elapsed)}   Remaining: {_fmt_duration(st.eta_seconds)}",
        )
        grid.add_row("", "")

        for stage_name, status in st.stages.items():
            color = "green" if status == "Done" else ("yellow" if status == "Running" else "dim")
            grid.add_row(stage_name, f"[{color}]{status}[/{color}]")

        return Panel(grid, title="MotionForge Render", border_style="bright_blue")

    def start(self) -> None:
        if self.verbosity == "quiet":
            return
        live = Live(
            self._build_renderable(),
            console=self._console,
            refresh_per_second=6,
            transient=False,
        )
        self._live = live
        live.start()

    def update(self, *, force: bool = False) -> None:
        if self._live is None:
            return
        now = time.perf_counter()
        if force or (now - self._last_refresh) >= 0.12:
            self._live.update(self._build_renderable())
            self._last_refresh = now

    def stop(self) -> None:
        if self._live is not None:
            self._live.update(self._build_renderable())
            self._live.stop()
            self._live = None
