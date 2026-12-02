"""Tests for deterministic simulation, physics reflection, tunneling, deduplication, and Pymunk."""

from __future__ import annotations

import math

import pytest

from motionforge import (
    Circle,
    CollisionEvent,
    CollisionPhase,
    Config,
    Line,
    Ring,
    Scene,
)
from motionforge.physics.custom_backend import CustomPhysicsBackend
from motionforge.physics.geometry import vec_reflect
from motionforge.physics.pymunk_backend import is_pymunk_available
from motionforge.runtime.engine import SimulationEngine


class _DeterministicTestScene(Scene):
    def setup(self) -> None:
        self.ring = self.world.add(Ring(radius=200.0, thickness=6.0, restitution=1.0))
        vx = float(self.rng.uniform(150.0, 350.0))
        vy = float(self.rng.uniform(-250.0, 250.0))
        self.ball = self.world.add(
            Circle(radius=18.0, position=(0.0, -30.0), velocity=(vx, vy), restitution=1.0)
        )
        self.collision_log: list[tuple[int, float, CollisionPhase]] = []
        self.events.subscribe(CollisionEvent, self._on_col)

    def _on_col(self, event: CollisionEvent) -> None:
        self.collision_log.append((event.tick, round(event.time, 6), event.phase))


def test_deterministic_seeded_simulation() -> None:
    def _run(fps: int) -> tuple[tuple[float, float], list[tuple[int, float, CollisionPhase]]]:
        cfg = Config()
        cfg.video.fps = fps
        cfg.video.duration = 2.0
        cfg.simulation.tick_rate = 240
        cfg.simulation.seed = 2026
        cfg.audio.enabled = False
        engine = SimulationEngine(_DeterministicTestScene, cfg)
        engine.initialize()
        for _ in range(240):
            engine.step_tick()
        scene = engine.scene
        assert isinstance(scene, _DeterministicTestScene)
        pos = scene.ball.position
        log = list(scene.collision_log)
        engine.teardown()
        return pos, log

    pos_a, log_a = _run(fps=60)
    pos_b, log_b = _run(fps=60)
    pos_30fps, log_30fps = _run(fps=30)

    assert pos_a == pos_b
    assert log_a == log_b
    # Physics trajectory is strictly independent of video FPS
    assert pos_a == pos_30fps
    assert log_a == log_30fps
    assert len(log_a) > 0


def test_vector_reflection_and_high_speed_tunneling_protection() -> None:
    reflected = vec_reflect((100.0, -50.0), (0.0, 1.0), restitution=1.0)
    assert reflected == pytest.approx((100.0, 50.0))

    # Fast ball inside a thin ring must NOT tunnel outside even at 3500 px/s
    cfg = Config()
    cfg.physics.gravity = (0.0, 0.0)
    backend = CustomPhysicsBackend(cfg.physics, substeps=2)

    ring = Ring(radius=150.0, thickness=4.0, restitution=1.0)
    ring.id = "ring_1"
    ball = Circle(radius=12.0, position=(0.0, 0.0), velocity=(3500.0, 1200.0), restitution=1.0)
    ball.id = "ball_1"

    backend.add_entity(ring)
    backend.add_entity(ball)

    dt = 1.0 / 240.0
    for tick in range(1, 240):
        backend.step(dt, time=tick * dt, tick=tick)
        state = backend.get_state("ball_1")
        assert state is not None
        dist = math.hypot(state.position[0], state.position[1])
        assert dist <= 150.0, f"Ball tunneled outside ring at tick {tick}: dist={dist}"


def test_ring_gap_allows_clean_escape() -> None:
    cfg = Config()
    cfg.physics.gravity = (0.0, 0.0)
    backend = CustomPhysicsBackend(cfg.physics, substeps=2)

    # Gap centered at angle 0 (+X direction), 60 degrees wide
    ring = Ring(radius=100.0, thickness=6.0, rotation=0.0, gap_degrees=60.0)
    ring.id = "ring_gap"
    ball = Circle(radius=10.0, position=(0.0, 0.0), velocity=(400.0, 0.0))
    ball.id = "ball_escape"

    backend.add_entity(ring)
    backend.add_entity(ball)

    dt = 1.0 / 240.0
    for tick in range(1, 120):
        backend.step(dt, time=tick * dt, tick=tick)

    state = backend.get_state("ball_escape")
    assert state is not None
    assert state.position[0] > 140.0


def test_collision_phase_deduplication_on_sustained_contact() -> None:
    cfg = Config()
    cfg.physics.gravity = (0.0, 980.0)
    backend = CustomPhysicsBackend(cfg.physics, substeps=2)

    floor = Line(start=(-200.0, 50.0), end=(200.0, 50.0), thickness=6.0, restitution=0.0)
    floor.id = "floor"
    ball = Circle(radius=15.0, position=(0.0, 30.0), velocity=(0.0, 0.0), restitution=0.0)
    ball.id = "ball"

    backend.add_entity(floor)
    backend.add_entity(ball)

    phases: list[CollisionPhase] = []
    dt = 1.0 / 240.0
    for tick in range(1, 60):
        backend.step(dt, time=tick * dt, tick=tick)
        for ev in backend.collect_events():
            phases.append(ev.phase)

    assert phases.count(CollisionPhase.BEGIN) == 1
    assert CollisionPhase.PERSIST in phases


def test_deferred_entity_removal_during_collision_callback() -> None:
    class _RemovalScene(Scene):
        def setup(self) -> None:
            self.removed = False
            self.wall = self.world.add(Line(start=(50.0, -100.0), end=(50.0, 100.0), thickness=6.0))
            self.ball = self.world.add(
                Circle(radius=15.0, position=(0.0, 0.0), velocity=(600.0, 0.0), gravity_scale=0.0)
            )
            self.events.subscribe(CollisionEvent, self._on_hit)

        def _on_hit(self, event: CollisionEvent) -> None:
            if event.phase == CollisionPhase.BEGIN and not self.removed:
                self.removed = True
                self.world.remove(self.wall)

    cfg = Config()
    cfg.physics.gravity = (0.0, 0.0)
    cfg.audio.enabled = False
    engine = SimulationEngine(_RemovalScene, cfg)
    engine.initialize()
    for _ in range(100):
        engine.step_tick()
    scene = engine.scene
    assert isinstance(scene, _RemovalScene)
    assert scene.removed is True
    assert engine.world.get(scene.wall.id) is None
    assert engine.physics.get_state(scene.wall.id) is None
    engine.teardown()


@pytest.mark.skipif(not is_pymunk_available(), reason="pymunk optional dependency not installed")
def test_pymunk_backend_gravity_and_collision() -> None:
    class _PymunkScene(Scene):
        def setup(self) -> None:
            self.hit = False
            self.world.add(
                Line(start=(-200.0, 100.0), end=(200.0, 100.0), thickness=8.0, restitution=0.9)
            )
            self.ball = self.world.add(Circle(radius=18.0, position=(0.0, 0.0), restitution=0.9))
            self.events.subscribe(CollisionEvent, self._on_col)

        def _on_col(self, event: CollisionEvent) -> None:
            if event.phase == CollisionPhase.BEGIN:
                self.hit = True

    cfg = Config()
    cfg.physics.backend = "pymunk"
    cfg.audio.enabled = False
    engine = SimulationEngine(_PymunkScene, cfg)
    engine.initialize()
    for _ in range(240):
        engine.step_tick()
    scene = engine.scene
    assert isinstance(scene, _PymunkScene)
    assert scene.hit is True
    engine.teardown()
