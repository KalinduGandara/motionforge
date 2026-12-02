"""Shared deterministic SimulationEngine used by both Preview and Offline runtimes."""

from __future__ import annotations

import random
import time
from pathlib import Path
from typing import Any

import numpy as np

from motionforge.animation.timeline import Timeline
from motionforge.audio.engine import AudioEngine
from motionforge.core.clock import SimulationClock
from motionforge.core.config import Config
from motionforge.core.context import SimulationContext
from motionforge.core.event_bus import EventBus
from motionforge.core.events import CollisionEvent
from motionforge.extensions.registry import ExtensionRegistry
from motionforge.extensions.registry import registry as default_registry
from motionforge.physics.custom_backend import CustomPhysicsBackend
from motionforge.physics.pymunk_backend import PymunkBackend
from motionforge.rendering.camera import Camera
from motionforge.rendering.effects import (
    ColorCycle,
    Flash,
    Glow,
    ParticleBurst,
    PulseOutline,
    Shockwave,
    Trail,
)
from motionforge.rendering.pygame_renderer import PygameRenderer
from motionforge.scene.assets import AssetLoader
from motionforge.scene.scene import Scene
from motionforge.scene.world import World


def register_builtins(reg: ExtensionRegistry | None = None) -> ExtensionRegistry:
    """Explicitly register built-in physics backends, renderers, effects, and exporters."""
    target = reg or default_registry

    if "custom" not in target.list_physics():
        target.register_physics(
            "custom",
            lambda cfg, substeps=2: CustomPhysicsBackend(cfg, substeps=substeps),
        )
    if "pymunk" not in target.list_physics():
        target.register_physics(
            "pymunk",
            lambda cfg, substeps=2: PymunkBackend(cfg, substeps=substeps),
        )
    if "pygame" not in target.list_renderers():
        target.register_renderer(
            "pygame",
            lambda video_cfg, render_cfg, headless=True: PygameRenderer(
                video_cfg, render_cfg, headless=headless
            ),
        )

    builtin_effects = {
        "glow": Glow,
        "trail": Trail,
        "particles": ParticleBurst,
        "flash": Flash,
        "shockwave": Shockwave,
        "color_cycle": ColorCycle,
        "pulse_outline": PulseOutline,
    }
    for name, cls in builtin_effects.items():
        if name not in target.list_effects():
            target.register_effect(name, cls)

    return target


class SimulationEngine:
    """Deterministic fixed-timestep simulation coordinator.

    Both ``PreviewRunner`` and ``OfflineRunner`` drive scenes through this class
    so preview and final video share identical simulation semantics.
    """

    def __init__(
        self,
        scene_cls: type[Scene],
        config: Config,
        *,
        scene_dir: Path | None = None,
        enable_preview_audio: bool = False,
        reg: ExtensionRegistry | None = None,
    ) -> None:
        self.scene_cls = scene_cls
        self.config = config
        self.config.validate()

        self.registry = register_builtins(reg)
        self.clock = SimulationClock(
            tick_rate=config.simulation.tick_rate,
            fps=config.video.fps,
            duration=config.video.duration,
        )
        self.events = EventBus()
        self.rng = np.random.default_rng(config.simulation.seed)
        self.py_rng = random.Random(config.simulation.seed)

        physics_factory = self.registry.get_physics(config.physics.backend)
        self.physics: Any = physics_factory(config.physics, substeps=config.simulation.substeps)
        self.world = World(physics=self.physics, events=self.events, clock=self.clock)
        self.timeline = Timeline(events=self.events)
        self.audio_engine = AudioEngine(
            self.clock,
            config.audio,
            enable_preview_playback=enable_preview_audio,
        )
        self.camera = Camera(
            width=config.video.width,
            height=config.video.height,
            render_scale=config.rendering.render_scale,
        )

        search_paths: list[Path] = []
        if scene_dir is not None:
            search_paths.append(scene_dir)
            if (scene_dir / "assets").is_dir():
                search_paths.append(scene_dir / "assets")
        self.assets = AssetLoader(search_paths=search_paths)

        self.context = SimulationContext(
            config=config,
            clock=self.clock,
            events=self.events,
            rng=self.rng,
            py_rng=self.py_rng,
            world=self.world,
            physics=self.physics,
            audio=self.audio_engine.scheduler,
            timeline=self.timeline,
            camera=self.camera,
            assets=self.assets,
        )

        self.scene: Scene = scene_cls()
        self.physics_seconds: float = 0.0
        self.collision_count: int = 0
        self._initialized: bool = False

    def initialize(self) -> None:
        """Bind context, run ``scene.setup()``, and commit initial entities."""
        self.scene.bind(self.context)
        self.scene.setup()
        self.world.flush()
        self.world.snapshot_prev_transforms()
        self._initialized = True

    def step_tick(self) -> None:
        """Execute one deterministic fixed-timestep simulation tick."""
        if not self._initialized:
            self.initialize()

        dt = self.clock.dt
        self.world.snapshot_prev_transforms()
        tick = self.clock.advance_tick()
        sim_time = self.clock.time

        # 1. Advance timeline & scheduled callbacks
        self.timeline.advance(dt, time=sim_time, tick=tick)

        # 2. Scene update logic (with safe deferred entity mutations)
        self.world.begin_deferred()
        try:
            self.scene.update(dt)
        finally:
            self.world.end_deferred()
        self.world.flush()

        # 3. Sync scripted/timeline property edits into physics & step physics
        t0 = time.perf_counter()
        for ent in self.world.entities():
            if ent._physics_dirty:
                self.physics.update_body(ent)
                ent.clear_physics_dirty()

        self.physics.step(dt, time=sim_time, tick=tick)
        self.physics.sync_to_entities()
        self.physics_seconds += time.perf_counter() - t0

        # 4. Collect and dispatch collision events synchronously in stable order
        collisions: list[CollisionEvent] = self.physics.collect_events()
        self.collision_count += len(collisions)
        if collisions:
            self.world.begin_deferred()
            try:
                for ev in collisions:
                    self.events.publish(ev)
            finally:
                self.world.end_deferred()
            # 5. Apply mutations queued inside event listeners
            self.world.flush()

        # 6. Update simulation-dependent visual effects and camera shake
        self.world.update_effects(dt, self.rng)
        self.camera.update(dt, self.rng)

    def render_frame(self, renderer: Any, *, alpha: float = 1.0) -> float:
        """Render current world state + optional custom ``scene.draw(canvas)``."""
        t0 = time.perf_counter()
        renderer.begin_frame(
            background=self.config.video.background,
            gradient=self.config.video.background_gradient,
            transparent=self.config.video.transparent,
        )
        renderer.render_world(self.world, self.camera, alpha=alpha)
        canvas = renderer.get_canvas(self.camera)
        self.scene.draw(canvas)
        renderer.end_frame()
        return time.perf_counter() - t0

    def teardown(self) -> None:
        """Cleanly shut down scene and audio subsystems."""
        if self._initialized:
            self.scene.teardown()
        self.audio_engine.close()
