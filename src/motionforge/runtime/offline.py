"""Headless offline video rendering pipeline with streaming, frame sequence, and resume support."""

from __future__ import annotations

import contextlib
import json
import tempfile
import time
from dataclasses import dataclass
from pathlib import Path
from typing import Any

from motionforge.core.config import Config
from motionforge.export.checkpoint import CheckpointManager, CheckpointMetadata
from motionforge.export.exporter import StreamingExporter, VideoExporter
from motionforge.export.ffmpeg import require_ffmpeg, select_video_encoder
from motionforge.export.frame_writer import FrameSequenceExporter
from motionforge.export.progress import RenderProgressDisplay, RenderStats
from motionforge.extensions.registry import ExtensionRegistry
from motionforge.runtime.engine import SimulationEngine, register_builtins
from motionforge.scene.loader import LoadedScene


@dataclass
class RenderResult:
    """Summary returned after an offline render completes."""

    output_path: Path
    wav_path: Path | None
    config_path: Path | None
    metadata_path: Path | None
    frames_rendered: int
    skipped_frames: int
    encoder: str
    stats: RenderStats


class OfflineRunner:
    """Executes a scene headlessly and exports synchronized MP4 video + audio."""

    def __init__(
        self,
        loaded_scene: LoadedScene,
        config: Config,
        *,
        output_path: str | Path | None = None,
        temp_dir: str | Path | None = None,
        verbosity: str = "normal",
        reg: ExtensionRegistry | None = None,
    ) -> None:
        self.loaded_scene = loaded_scene
        self.config = config
        self.config.validate()
        self.verbosity = verbosity
        self.registry = register_builtins(reg)

        default_name = loaded_scene.identifier.replace(":", "_").replace("/", "_")
        if output_path is not None:
            self.output_path = Path(output_path)
        else:
            self.output_path = Path(config.export.output_dir) / f"{default_name}.mp4"

        if temp_dir is not None:
            self.temp_dir = Path(temp_dir)
        else:
            self.temp_dir = Path(config.export.temporary_dir) / default_name

    def run(self, *, max_frames_override: int | None = None) -> RenderResult:
        """Run deterministic simulation, off-screen rendering, audio mixing, and FFmpeg export.

        ``max_frames_override`` is an optional testing/profiling hook that halts
        after writing that many frames (useful for simulating interrupted renders).
        """
        ffmpeg_bin = require_ffmpeg()
        encoder = select_video_encoder(
            self.config.export.codec,
            hardware_encoding=self.config.export.hardware_encoding,
            ffmpeg_bin=ffmpeg_bin,
        )

        scene_dir = self.loaded_scene.source_path.parent if self.loaded_scene.source_path else None
        engine = SimulationEngine(
            self.loaded_scene.scene_cls,
            self.config,
            scene_dir=scene_dir,
            enable_preview_audio=False,
            reg=self.registry,
        )

        renderer_factory = self.registry.get_renderer(self.config.rendering.backend)
        renderer: Any = renderer_factory(self.config.video, self.config.rendering, headless=True)

        mode = self.config.export.mode
        checkpoint_mgr: CheckpointManager | None = None
        checkpoint_meta: CheckpointMetadata | None = None
        resume_from_frame = 0

        if mode == "frames":
            self.temp_dir.mkdir(parents=True, exist_ok=True)
            checkpoint_mgr = CheckpointManager(self.temp_dir)
            checkpoint_meta = CheckpointMetadata.from_run(
                scene_id=self.loaded_scene.identifier,
                source_hash=self.loaded_scene.source_hash,
                config=self.config,
                total_frames=engine.clock.total_frames,
            )
            if self.config.export.resume:
                resume_from_frame = checkpoint_mgr.validate_and_find_resume_frame(checkpoint_meta)
                checkpoint_meta.completed_frames = resume_from_frame
            checkpoint_mgr.save(checkpoint_meta)

            exporter: VideoExporter = FrameSequenceExporter(
                self.config,
                frames_dir=self.temp_dir,
                encoder=encoder,
            )
        else:
            temp_vid = Path(tempfile.gettempdir()) / (
                f"motionforge_vid_{self.output_path.stem}_{time.time_ns()}.mp4"
            )
            exporter = StreamingExporter(
                self.config,
                temp_video_path=temp_vid,
                encoder=encoder,
            )

        stats = RenderStats(
            scene_name=engine.scene.scene_name,
            width=self.config.video.width,
            height=self.config.video.height,
            fps=self.config.video.fps,
            tick_rate=self.config.simulation.tick_rate,
            renderer_name=self.config.rendering.backend,
            encoder_name=encoder,
            export_mode=mode,
            output_path=self.output_path,
            total_frames=engine.clock.total_frames,
            skipped_frames=resume_from_frame,
        )
        progress = RenderProgressDisplay(stats, verbosity=self.verbosity)
        progress.start()

        rendered_frames = 0
        interrupted_early = False
        wav_path: Path | None = None
        temp_wav_created = False

        try:
            engine.initialize()
            exporter.start()

            if mode == "streaming":
                stats.stages["Simulation and rendering"] = "Running"
                stats.stages["Video encoding"] = "Running"
            else:
                stats.stages["Simulation and frame export"] = "Running"
            progress.update(force=True)

            def _emit_due_frames() -> bool:
                nonlocal rendered_frames, interrupted_early
                while engine.clock.is_frame_due():
                    frame_idx, alpha = engine.clock.consume_frame()
                    if max_frames_override is not None and frame_idx >= max_frames_override:
                        interrupted_early = True
                        return False

                    if frame_idx < resume_from_frame:
                        # Replay-based resume: skip drawing already-validated PNGs.
                        rendered_frames = frame_idx + 1
                    else:
                        render_dt = engine.render_frame(renderer, alpha=alpha)
                        stats.render_seconds += render_dt
                        exporter.write_frame(renderer, frame_idx)
                        rendered_frames = frame_idx + 1

                        if checkpoint_mgr is not None and checkpoint_meta is not None:
                            checkpoint_meta.completed_frames = rendered_frames
                            if rendered_frames % 15 == 0:
                                checkpoint_mgr.save(checkpoint_meta)

                    stats.current_frame = rendered_frames
                    stats.sim_time = engine.clock.time
                    stats.entity_count = len(engine.world)
                    stats.collision_count = engine.collision_count
                    stats.audio_event_count = engine.audio_engine.scheduler.event_count
                    stats.physics_seconds = engine.physics_seconds
                    progress.update()
                return True

            # Capture initial frame 0 at t = 0.0
            keep_going = _emit_due_frames()

            # Advance simulation ticks until all frames captured or scene finishes early
            while keep_going and not engine.clock.is_complete and not engine.scene.is_finished:
                engine.step_tick()
                keep_going = _emit_due_frames()

            # Ensure early-finished scene emits its concluding frame if not yet captured
            if keep_going and engine.scene.is_finished and rendered_frames == 0:
                render_dt = engine.render_frame(renderer, alpha=1.0)
                stats.render_seconds += render_dt
                exporter.write_frame(renderer, 0)
                rendered_frames = 1

            stats.physics_seconds = engine.physics_seconds
            stats.convert_seconds = getattr(exporter, "convert_seconds", 0.0)
            stats.current_frame = rendered_frames

            if checkpoint_mgr is not None and checkpoint_meta is not None:
                checkpoint_meta.completed_frames = rendered_frames
                checkpoint_meta.status = "interrupted" if interrupted_early else "frames_complete"
                checkpoint_mgr.save(checkpoint_meta)

            if interrupted_early:
                exporter.abort()
                return RenderResult(
                    output_path=self.output_path,
                    wav_path=None,
                    config_path=None,
                    metadata_path=None,
                    frames_rendered=rendered_frames,
                    skipped_frames=resume_from_frame,
                    encoder=encoder,
                    stats=stats,
                )

            if mode == "streaming":
                stats.stages["Simulation and rendering"] = "Done"
            else:
                stats.stages["Simulation and frame export"] = "Done"

            # Mix deterministic offline stereo audio aligned to exact simulation timestamps
            actual_duration = max(
                1.0 / self.config.video.fps, rendered_frames / self.config.video.fps
            )
            if self.config.audio.enabled:
                stats.stages["Audio mixing"] = "Running"
                progress.update(force=True)
                t_aud = time.perf_counter()
                if self.config.export.save_wav:
                    wav_path = self.output_path.with_suffix(".wav")
                else:
                    wav_path = Path(tempfile.gettempdir()) / (
                        f"motionforge_aud_{self.output_path.stem}_{time.time_ns()}.wav"
                    )
                    temp_wav_created = True
                engine.audio_engine.render_wav(actual_duration, wav_path)
                stats.audio_seconds = time.perf_counter() - t_aud
                stats.stages["Audio mixing"] = "Done"
            else:
                stats.stages["Audio mixing"] = "Done"

            # Finalize encoding and muxing
            if mode == "streaming":
                stats.stages["Video encoding"] = "Done"
                stats.stages["Final muxing"] = "Running"
            else:
                stats.stages["Video encoding and muxing"] = "Running"
            progress.update(force=True)

            final_path = exporter.finalize(wav_path, self.output_path)
            stats.encode_seconds = getattr(exporter, "encode_seconds", 0.0)

            if mode == "streaming":
                stats.stages["Final muxing"] = "Done"
            else:
                stats.stages["Video encoding and muxing"] = "Done"
            progress.update(force=True)

            if checkpoint_mgr is not None and checkpoint_meta is not None:
                checkpoint_meta.status = "completed"
                checkpoint_mgr.save(checkpoint_meta)

            # Save resolved configuration and optional render metadata alongside video
            resolved_cfg_path = final_path.with_suffix(".config.yaml")
            resolved_cfg_path.write_text(self.config.to_yaml(), encoding="utf-8")

            metadata_path: Path | None = None
            if self.config.export.save_metadata:
                metadata_path = final_path.with_suffix(".metadata.json")
                meta_payload = stats.to_metadata_dict()
                meta_payload["seed"] = self.config.simulation.seed
                meta_payload["config_fingerprint"] = self.config.fingerprint()
                meta_payload["scene_id"] = self.loaded_scene.identifier
                metadata_path.write_text(json.dumps(meta_payload, indent=2), encoding="utf-8")

            return RenderResult(
                output_path=final_path,
                wav_path=wav_path if self.config.export.save_wav else None,
                config_path=resolved_cfg_path,
                metadata_path=metadata_path,
                frames_rendered=rendered_frames,
                skipped_frames=resume_from_frame,
                encoder=encoder,
                stats=stats,
            )
        except Exception:
            exporter.abort()
            raise
        finally:
            progress.stop()
            engine.teardown()
            renderer.close()
            if temp_wav_created and wav_path is not None and wav_path.exists():
                with contextlib.suppress(OSError):
                    wav_path.unlink()
