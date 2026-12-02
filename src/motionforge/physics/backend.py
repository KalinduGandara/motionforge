"""Physics backend protocol and shared state types."""

from __future__ import annotations

from dataclasses import dataclass
from typing import Any, Protocol, runtime_checkable

from motionforge.core.events import CollisionEvent


@dataclass(slots=True)
class BodyState:
    """Snapshot of a physics body's kinematic state."""

    position: tuple[float, float]
    velocity: tuple[float, float]
    rotation: float
    angular_velocity: float


@runtime_checkable
class PhysicsBackend(Protocol):
    """Minimal pluggable physics engine interface.

    Physics backends must remain completely independent of rendering and audio.
    """

    gravity: tuple[float, float]

    def add_entity(self, entity: Any) -> None:
        """Register an entity with a non-NONE body_type into the physics world."""
        ...

    def add_body(self, body: Any) -> None:
        """Register a PhysicsBody directly."""
        ...

    def remove_body(self, body_id: str) -> None:
        """Remove a body by entity/body ID."""
        ...

    def update_body(self, entity: Any) -> None:
        """Synchronize mutated entity properties into the physics backend."""
        ...

    def step(self, dt: float, *, time: float = 0.0, tick: int = 0) -> None:
        """Advance physics simulation by fixed timestep ``dt``."""
        ...

    def get_state(self, body_id: str) -> BodyState | None:
        """Return current kinematic state for ``body_id`` if present."""
        ...

    def sync_to_entities(self) -> None:
        """Copy simulated states back to their owning Entity objects."""
        ...

    def collect_events(self) -> list[CollisionEvent]:
        """Return and clear collision events generated during the last step."""
        ...

    def query_region(self, min_x: float, min_y: float, max_x: float, max_y: float) -> list[str]:
        """Return body IDs whose bounding box intersects the given AABB."""
        ...

    def clear(self) -> None:
        """Remove all bodies and reset contact state."""
        ...
