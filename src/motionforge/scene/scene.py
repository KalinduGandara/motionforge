"""Base Scene authoring class and lifecycle interface."""

from __future__ import annotations

import random
from typing import Any

import numpy as np

from motionforge.core.clock import SimulationClock
from motionforge.core.config import Config
from motionforge.core.context import SimulationContext
from motionforge.core.event_bus import EventBus
from motionforge.core.events import SceneCompletedEvent
from motionforge.scene.assets import AssetLoader
from motionforge.scene.world import World


class Scene:
    """Base class for all MotionForge animations.

    Subclass ``Scene`` and override ``setup()``, ``update(dt)``, ``draw(canvas)``,
    and/or ``teardown()``. The runtime binds all simulation services before
    calling ``setup()``.
    """

    name: str = ""

    def __init__(self) -> None:
        self._context: SimulationContext | None = None
        self._finished: bool = False
        self._finish_reason: str = ""

    def bind(self, context: SimulationContext) -> None:
        """Bind runtime subsystems to this scene instance."""
        self._context = context
        self._finished = False
        self._finish_reason = ""

    def _require_context(self) -> SimulationContext:
        if self._context is None:
            raise RuntimeError(
                f"Scene {type(self).__name__!r} is not bound to a SimulationContext. "
                "Run scenes through the MotionForge runtime or CLI."
            )
        return self._context

    @property
    def scene_name(self) -> str:
        return self.name or type(self).__name__

    @property
    def config(self) -> Config:
        return self._require_context().config

    @property
    def params(self) -> dict[str, Any]:
        """Shortcut to scene-specific YAML parameters (``config.scene``)."""
        return self._require_context().config.scene

    @property
    def clock(self) -> SimulationClock:
        return self._require_context().clock

    @property
    def world(self) -> World:
        return self._require_context().world

    @property
    def physics(self) -> Any:
        return self._require_context().physics

    @property
    def events(self) -> EventBus:
        return self._require_context().events

    @property
    def audio(self) -> Any:
        return self._require_context().audio

    @property
    def timeline(self) -> Any:
        return self._require_context().timeline

    @property
    def camera(self) -> Any:
        return self._require_context().camera

    @property
    def assets(self) -> AssetLoader:
        return self._require_context().assets

    @property
    def rng(self) -> np.random.Generator:
        """Seeded NumPy random generator for deterministic scene behavior."""
        return self._require_context().rng

    @property
    def py_rng(self) -> random.Random:
        """Seeded Python standard-library random generator."""
        return self._require_context().py_rng

    @property
    def is_finished(self) -> bool:
        return self._finished

    @property
    def finish_reason(self) -> str:
        return self._finish_reason

    def finish(self, reason: str = "scene_finished") -> None:
        """Request early deterministic completion of the scene."""
        if not self._finished:
            self._finished = True
            self._finish_reason = reason
            if self._context is not None:
                self._context.events.publish(
                    SceneCompletedEvent(
                        time=self._context.clock.time,
                        tick=self._context.clock.tick,
                        reason=reason,
                    )
                )

    # --- Lifecycle hooks (override in subclasses) ---

    def setup(self) -> None:
        """Initialize entities, effects, timelines, and event subscriptions."""

    def update(self, dt: float) -> None:
        """Advance custom per-tick scene logic at fixed timestep ``dt``."""

    def draw(self, canvas: Any) -> None:
        """Draw optional custom geometry or overlays after world entities."""

    def teardown(self) -> None:
        """Optional cleanup called once simulation concludes."""
