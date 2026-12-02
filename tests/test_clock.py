"""Tests for fixed-timestep SimulationClock, rational frame scheduling, and Config validation."""

from __future__ import annotations

from fractions import Fraction
from pathlib import Path

import pytest

from motionforge.core.clock import SimulationClock
from motionforge.core.config import Config, load_config
from motionforge.core.exceptions import ConfigurationError


def test_clock_divisible_rates_exact_frames_and_zero_drift() -> None:
    clock = SimulationClock(tick_rate=240, fps=60, duration=2.0)
    assert clock.total_frames == 120

    captured: list[tuple[int, float, int]] = []
    while clock.is_frame_due():
        idx, alpha = clock.consume_frame()
        captured.append((idx, alpha, clock.tick))

    while not clock.is_complete:
        clock.advance_tick()
        while clock.is_frame_due():
            idx, alpha = clock.consume_frame()
            captured.append((idx, alpha, clock.tick))

    assert len(captured) == 120
    # Frame 0 at tick 0, Frame 1 at tick 4, ..., Frame 119 at tick 476, alpha strictly 1.0
    assert captured[0] == (0, 1.0, 0)
    assert captured[1] == (1, 1.0, 4)
    assert captured[-1] == (119, 1.0, 476)
    assert clock.time_exact == Fraction(476, 240)


def test_clock_non_divisible_rates_rational_scheduling() -> None:
    # 100 Hz sim at 60 FPS is non-divisible; rational scheduling prevents drift.
    clock = SimulationClock(tick_rate=100, fps=60, duration=1.0)
    assert clock.total_frames == 60

    alphas: list[float] = []
    while clock.is_frame_due():
        _, alpha = clock.consume_frame()
        alphas.append(alpha)

    while not clock.is_complete:
        clock.advance_tick()
        while clock.is_frame_due():
            _, alpha = clock.consume_frame()
            alphas.append(alpha)

    assert len(alphas) == 60
    assert all(0.0 <= a <= 1.0 for a in alphas)
    # Frame 1 due at 1/60s lies between tick 1 (1/100s) and tick 2 (2/100s) -> alpha = 2/3
    assert alphas[1] == pytest.approx(2.0 / 3.0, abs=1e-6)


def test_clock_higher_fps_than_tick_rate() -> None:
    clock = SimulationClock(tick_rate=30, fps=60, duration=0.5)
    assert clock.total_frames == 30
    frames = 0
    while clock.is_frame_due():
        clock.consume_frame()
        frames += 1
    while not clock.is_complete:
        clock.advance_tick()
        while clock.is_frame_due():
            clock.consume_frame()
            frames += 1
    assert frames == 30


def test_config_precedence_and_validation(tmp_path: Path) -> None:
    scene_yaml = tmp_path / "scene.yaml"
    scene_yaml.write_text(
        "video:\n  fps: 30\n  duration: 12.0\nsimulation:\n  seed: 123\nscene:\n  speed: 400\n",
        encoding="utf-8",
    )

    cfg = load_config(
        preset="draft",
        config_path=scene_yaml,
        overrides={"video.fps": 60, "simulation.seed": 999},
    )
    # Preset sets width=540, height=960; scene sets duration=12.0; override wins on fps & seed
    assert cfg.video.width == 540
    assert cfg.video.height == 960
    assert cfg.video.duration == 12.0
    assert cfg.video.fps == 60
    assert cfg.simulation.seed == 999
    assert cfg.scene["speed"] == 400


def test_config_validation_rejects_invalid_fields() -> None:
    cfg = Config()
    cfg.video.width = 1081  # odd width invalid for yuv420p
    with pytest.raises(ConfigurationError) as exc:
        cfg.validate()
    assert exc.value.field == "video.width"

    cfg2 = Config()
    cfg2.export.resume = True
    cfg2.export.mode = "streaming"
    with pytest.raises(ConfigurationError) as exc2:
        cfg2.validate()
    assert exc2.value.field == "export.resume"

    cfg3 = Config()
    cfg3.audio.sample_rate = 12345
    with pytest.raises(ConfigurationError) as exc3:
        cfg3.validate()
    assert exc3.value.field == "audio.sample_rate"
