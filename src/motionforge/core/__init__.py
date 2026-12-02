"""Core foundation primitives for MotionForge."""

from motionforge.core.clock import SimulationClock
from motionforge.core.config import (
    AudioConfig,
    Config,
    ExportConfig,
    PhysicsConfig,
    RenderingConfig,
    SimulationConfig,
    VideoConfig,
    load_config,
)
from motionforge.core.event_bus import EventBus, SubscriptionHandle
from motionforge.core.events import (
    AnimationCompletedEvent,
    BoundaryCrossedEvent,
    CollisionEvent,
    CollisionPhase,
    EntityDestroyedEvent,
    EntitySpawnedEvent,
    Event,
    SceneCompletedEvent,
    TimerEvent,
)
from motionforge.core.exceptions import (
    AssetNotFoundError,
    AudioError,
    BackendUnavailableError,
    ConfigurationError,
    ExportError,
    MotionForgeError,
    ResumeMismatchError,
    SceneLoadError,
)

__all__ = [
    "AnimationCompletedEvent",
    "AssetNotFoundError",
    "AudioConfig",
    "AudioError",
    "BackendUnavailableError",
    "BoundaryCrossedEvent",
    "CollisionEvent",
    "CollisionPhase",
    "Config",
    "ConfigurationError",
    "EntityDestroyedEvent",
    "EntitySpawnedEvent",
    "Event",
    "EventBus",
    "ExportConfig",
    "ExportError",
    "MotionForgeError",
    "PhysicsConfig",
    "RenderingConfig",
    "ResumeMismatchError",
    "SceneCompletedEvent",
    "SceneLoadError",
    "SimulationClock",
    "SimulationConfig",
    "SubscriptionHandle",
    "TimerEvent",
    "VideoConfig",
    "load_config",
]
