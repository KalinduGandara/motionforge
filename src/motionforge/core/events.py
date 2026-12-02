"""Typed domain event definitions for the synchronous simulation event bus."""

from __future__ import annotations

from dataclasses import dataclass
from enum import StrEnum
from typing import Any


class CollisionPhase(StrEnum):
    """Lifecycle phase of a physics contact between two entities."""

    BEGIN = "begin"
    PERSIST = "persist"
    END = "end"


@dataclass(slots=True)
class Event:
    """Base class for all simulation and user-defined events."""

    time: float = 0.0
    tick: int = 0


@dataclass(slots=True)
class CollisionEvent(Event):
    """Emitted when two entities collide in the physics backend."""

    entity_a: Any = None
    entity_b: Any = None
    position: tuple[float, float] = (0.0, 0.0)
    normal: tuple[float, float] = (0.0, -1.0)
    relative_speed: float = 0.0
    impulse: float = 0.0
    phase: CollisionPhase = CollisionPhase.BEGIN

    def involves(self, entity_or_tag: Any) -> bool:
        """Return True if either colliding entity matches the instance, ID, or tag."""
        for ent in (self.entity_a, self.entity_b):
            if ent is None:
                continue
            if ent is entity_or_tag:
                return True
            if isinstance(entity_or_tag, str):
                if getattr(ent, "id", None) == entity_or_tag:
                    return True
                tags = getattr(ent, "tags", None)
                if tags is not None and entity_or_tag in tags:
                    return True
        return False

    def other(self, entity: Any) -> Any:
        """Return the opposing entity in this collision, or None if not involved."""
        if self.entity_a is entity:
            return self.entity_b
        if self.entity_b is entity:
            return self.entity_a
        return None

    def has_tags(self, tag_a: str, tag_b: str) -> bool:
        """Return True if one entity has ``tag_a`` and the other has ``tag_b``."""
        tags_a = getattr(self.entity_a, "tags", set())
        tags_b = getattr(self.entity_b, "tags", set())
        return (tag_a in tags_a and tag_b in tags_b) or (tag_b in tags_a and tag_a in tags_b)


@dataclass(slots=True)
class EntitySpawnedEvent(Event):
    """Emitted when an entity is added to the world."""

    entity: Any = None


@dataclass(slots=True)
class EntityDestroyedEvent(Event):
    """Emitted when an entity is removed from the world."""

    entity: Any = None


@dataclass(slots=True)
class BoundaryCrossedEvent(Event):
    """Emitted when an entity crosses a monitored boundary or finish line."""

    entity: Any = None
    boundary: Any = None
    position: tuple[float, float] = (0.0, 0.0)
    direction: str = ""


@dataclass(slots=True)
class TimerEvent(Event):
    """Emitted by scheduled timeline timers."""

    name: str = ""
    count: int = 1


@dataclass(slots=True)
class AnimationCompletedEvent(Event):
    """Emitted when a tween or timeline sequence completes."""

    name: str = ""
    target: Any = None


@dataclass(slots=True)
class SceneCompletedEvent(Event):
    """Emitted when a scene finishes (either early via ``scene.finish()`` or at duration end)."""

    reason: str = "completed"
