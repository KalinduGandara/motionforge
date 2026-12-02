"""SimulationContext: explicit dependency bundle injected into scenes and runtime."""

from __future__ import annotations

import random
from dataclasses import dataclass
from typing import Any

import numpy as np

from motionforge.core.clock import SimulationClock
from motionforge.core.config import Config
from motionforge.core.event_bus import EventBus


@dataclass
class SimulationContext:
    """Explicit container for per-run simulation dependencies.

    Passed to ``Scene.bind(context)`` by the runtime so scenes never rely on
    global mutable state.
    """

    config: Config
    clock: SimulationClock
    events: EventBus
    rng: np.random.Generator
    py_rng: random.Random
    world: Any
    physics: Any
    audio: Any
    timeline: Any
    camera: Any
    assets: Any
