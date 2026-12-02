"""End-to-end headless render, FFmpeg streaming, timeline, and replay-based resume tests."""

from __future__ import annotations

import json
import subprocess
from pathlib import Path

import pytest

from motionforge import (
    Circle,
    CollisionEvent,
    CollisionPhase,
    Config,
    Glow,
    Ring,
    Scene,
    Sound,
    Trail,
)
from motionforge.core.exceptions import ResumeMismatchError
from motionforge.export.ffmpeg import find_ffmpeg, find_ffprobe
from motionforge.export.frame_writer import frame_path_for_index
from motionforge.runtime.engine import SimulationEngine
from motionforge.runtime.offline import OfflineRunner
from motionforge.scene.loader import LoadedScene


class _TinyRenderScene(Scene):
    name = "Tiny Render Scene"

    def setup(self) -> None:
        self.ring = self.world.add(
            Ring(radius=90.0, thickness=4.0, color="#FFFFFF", restitution=1.0)
        )
        self.ball = self.world.add(
            Circle(
                radius=12.0,
                position=(0.0, -20.0),
                velocity=(180.0, -120.0),
                color="#00F5FF",
                restitution=1.0,
            )
        )
        self.ball.add_effect(Glow(radius=12.0, intensity=0.6))
        self.ball.add_effect(Trail(length=10))
        self.events.subscribe(CollisionEvent, self._on_hit)

    def _on_hit(self, event: CollisionEvent) -> None:
        if event.phase == CollisionPhase.BEGIN:
            self.audio.play(Sound.pop(frequency=420.0), at=event.time, volume=0.7)


def _loaded_tiny_scene() -> LoadedScene:
    return LoadedScene(
        scene_cls=_TinyRenderScene,
        identifier="tiny_test_scene",
        source_path=None,
        default_config_path=None,
        source_hash="unit_test_v1",
    )


def test_timeline_tween_runs_on_simulation_clock() -> None:
    class _TweenScene(Scene):
        def setup(self) -> None:
            self.dot = self.world.add(Circle(radius=10.0, position=(0.0, 0.0), gravity_scale=0.0))
            self.done = False
            self.timeline.tween(
                self.dot,
                "radius",
                50.0,
                duration=0.5,
                easing="linear",
                on_complete=lambda: setattr(self, "done", True),
            )

    cfg = Config()
    cfg.physics.gravity = (0.0, 0.0)
    cfg.audio.enabled = False
    cfg.simulation.tick_rate = 100
    engine = SimulationEngine(_TweenScene, cfg)
    engine.initialize()

    # Halfway (t = 0.25s = 25 ticks): radius should be 30.0
    for _ in range(25):
        engine.step_tick()
    scene = engine.scene
    assert isinstance(scene, _TweenScene)
    assert scene.dot.radius == pytest.approx(30.0, abs=0.5)
    assert scene.done is False

    # Complete (t = 0.50s = 50 ticks): radius == 50.0
    for _ in range(25):
        engine.step_tick()
    assert scene.dot.radius == pytest.approx(50.0, abs=1e-4)
    assert scene.done is True
    engine.teardown()


@pytest.mark.skipif(find_ffmpeg() is None, reason="FFmpeg executable not available on PATH")
def test_headless_streaming_export_produces_valid_mp4(tmp_path: Path) -> None:
    cfg = Config()
    cfg.video.width = 240
    cfg.video.height = 320
    cfg.video.fps = 24
    cfg.video.duration = 0.5
    cfg.simulation.tick_rate = 120
    cfg.export.mode = "streaming"
    cfg.export.hardware_encoding = False
    cfg.export.save_metadata = True

    out_mp4 = tmp_path / "tiny_stream.mp4"
    runner = OfflineRunner(_loaded_tiny_scene(), cfg, output_path=out_mp4, verbosity="quiet")
    res = runner.run()

    assert res.output_path.is_file()
    assert res.output_path.stat().st_size > 1024
    assert res.frames_rendered == 12
    assert res.config_path is not None and res.config_path.is_file()
    assert res.metadata_path is not None and res.metadata_path.is_file()

    ffprobe = find_ffprobe()
    if ffprobe is not None:
        probe = subprocess.run(
            [ffprobe, "-v", "error", "-show_streams", "-of", "json", str(out_mp4)],
            capture_output=True,
            text=True,
            check=True,
        )
        streams = json.loads(probe.stdout)["streams"]
        codec_types = {s["codec_type"] for s in streams}
        assert "video" in codec_types
        assert "audio" in codec_types


@pytest.mark.skipif(find_ffmpeg() is None, reason="FFmpeg executable not available on PATH")
def test_replay_based_resume_consistency_and_mismatch_guard(tmp_path: Path) -> None:
    def _make_cfg(resume: bool, seed: int = 42) -> Config:
        cfg = Config()
        cfg.video.width = 200
        cfg.video.height = 240
        cfg.video.fps = 20
        cfg.video.duration = 0.6  # 12 frames total
        cfg.simulation.tick_rate = 120
        cfg.simulation.seed = seed
        cfg.export.mode = "frames"
        cfg.export.resume = resume
        cfg.export.hardware_encoding = False
        cfg.export.save_wav = True
        return cfg

    # 1. Clean uninterrupted reference render
    ref_dir = tmp_path / "ref_frames"
    ref_mp4 = tmp_path / "ref.mp4"
    ref_res = OfflineRunner(
        _loaded_tiny_scene(),
        _make_cfg(resume=False),
        output_path=ref_mp4,
        temp_dir=ref_dir,
        verbosity="quiet",
    ).run()
    assert ref_res.frames_rendered == 12
    assert ref_res.wav_path is not None

    # 2. Interrupted render stopping at frame 6
    res_dir = tmp_path / "resume_frames"
    res_mp4 = tmp_path / "resumed.mp4"
    part_res = OfflineRunner(
        _loaded_tiny_scene(),
        _make_cfg(resume=False),
        output_path=res_mp4,
        temp_dir=res_dir,
        verbosity="quiet",
    ).run(max_frames_override=6)
    assert part_res.frames_rendered == 6
    assert frame_path_for_index(res_dir, 5).is_file()
    assert not frame_path_for_index(res_dir, 6).is_file()

    # 3. Attempting to resume with a different seed must fail fast!
    with pytest.raises(ResumeMismatchError):
        OfflineRunner(
            _loaded_tiny_scene(),
            _make_cfg(resume=True, seed=999),
            output_path=res_mp4,
            temp_dir=res_dir,
            verbosity="quiet",
        ).run()

    # 4. Resuming with matching config skips first 6 frames and reproduces exact PNGs + WAV
    final_res = OfflineRunner(
        _loaded_tiny_scene(),
        _make_cfg(resume=True),
        output_path=res_mp4,
        temp_dir=res_dir,
        verbosity="quiet",
    ).run()
    assert final_res.skipped_frames == 6
    assert final_res.frames_rendered == 12
    assert final_res.output_path.is_file()
    assert final_res.wav_path is not None

    # Deterministic replay reproduces identical audio WAV bytes and identical remaining frame PNGs
    assert final_res.wav_path.read_bytes() == ref_res.wav_path.read_bytes()
    for idx in range(12):
        assert (
            frame_path_for_index(res_dir, idx).read_bytes()
            == frame_path_for_index(ref_dir, idx).read_bytes()
        )
