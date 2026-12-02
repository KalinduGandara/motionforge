"""World container managing entities, deterministic ordering, queries, and deferred mutations."""

from __future__ import annotations

from collections.abc import Callable, Iterator
from typing import Any

from motionforge.core.clock import SimulationClock
from motionforge.core.event_bus import EventBus
from motionforge.core.events import EntityDestroyedEvent, EntitySpawnedEvent
from motionforge.scene.entity import BodyType, Entity


class World:
    """Manages active entities and synchronizes lifecycle with physics and events.

    During physics steps or event callbacks, ``begin_deferred()`` queues calls
    to ``add()`` and ``remove()`` so active collections and physics spaces are
    never mutated mid-iteration. ``flush()`` applies queued operations cleanly
    in deterministic FIFO order.
    """

    def __init__(
        self,
        *,
        physics: Any | None = None,
        events: EventBus | None = None,
        clock: SimulationClock | None = None,
    ) -> None:
        self._physics = physics
        self._events = events
        self._clock = clock

        self._entities: dict[str, Entity] = {}
        self._next_id: int = 1
        self._defer_depth: int = 0
        self._pending_adds: list[Entity] = []
        self._pending_removes: list[str] = []

    def bind_subsystems(
        self,
        *,
        physics: Any | None = None,
        events: EventBus | None = None,
        clock: SimulationClock | None = None,
    ) -> None:
        self._physics = physics
        self._events = events
        self._clock = clock

    def begin_deferred(self) -> None:
        self._defer_depth += 1

    def end_deferred(self) -> None:
        if self._defer_depth > 0:
            self._defer_depth -= 1

    def _assign_id(self, entity: Entity) -> str:
        if not entity.id:
            entity.id = f"ent_{self._next_id:06d}"
            self._next_id += 1
        return entity.id

    def add(self, entity: Entity) -> Entity:
        """Add an entity to the world (queued safely if deferred)."""
        self._assign_id(entity)
        entity.alive = True
        if self._defer_depth > 0:
            self._pending_adds.append(entity)
            return entity
        self._commit_add(entity)
        return entity

    def remove(self, entity_or_id: Entity | str) -> bool:
        """Remove an entity from the world (queued safely if deferred)."""
        entity_id = entity_or_id.id if isinstance(entity_or_id, Entity) else entity_or_id
        if self._defer_depth > 0:
            self._pending_removes.append(entity_id)
            ent = self._entities.get(entity_id)
            if ent is not None:
                ent.alive = False
            return True
        return self._commit_remove(entity_id)

    def _commit_add(self, entity: Entity) -> None:
        if entity.id in self._entities:
            return
        entity.alive = True
        entity.snapshot_prev()
        self._entities[entity.id] = entity
        if self._physics is not None and entity.body_type != BodyType.NONE:
            self._physics.add_entity(entity)
            entity.clear_physics_dirty()
        if self._events is not None:
            t = self._clock.time if self._clock is not None else 0.0
            tick = self._clock.tick if self._clock is not None else 0
            self._events.publish(EntitySpawnedEvent(time=t, tick=tick, entity=entity))

    def _commit_remove(self, entity_id: str) -> bool:
        entity = self._entities.pop(entity_id, None)
        if entity is None:
            return False
        entity.alive = False
        if self._physics is not None:
            self._physics.remove_body(entity_id)
        if self._events is not None:
            self._events.unsubscribe_owner(entity_id)
            t = self._clock.time if self._clock is not None else 0.0
            tick = self._clock.tick if self._clock is not None else 0
            self._events.publish(EntityDestroyedEvent(time=t, tick=tick, entity=entity))
        entity.effects.clear()
        return True

    def flush(self) -> None:
        """Apply all queued entity additions and removals in deterministic order."""
        # Loop in case spawned/destroyed listeners queue further mutations.
        guard = 0
        while (self._pending_adds or self._pending_removes) and guard < 16:
            guard += 1
            adds = self._pending_adds
            removes = self._pending_removes
            self._pending_adds = []
            self._pending_removes = []

            for entity in adds:
                if entity.alive:
                    self._commit_add(entity)
            for entity_id in removes:
                self._commit_remove(entity_id)

    def get(self, entity_id: str) -> Entity | None:
        return self._entities.get(entity_id)

    def find_by_tag(self, tag: str) -> list[Entity]:
        return [ent for ent in self._entities.values() if tag in ent.tags and ent.alive]

    def find_by_group(self, group: str) -> list[Entity]:
        return [ent for ent in self._entities.values() if ent.group == group and ent.alive]

    def query(self, predicate: Callable[[Entity], bool]) -> list[Entity]:
        return [ent for ent in self._entities.values() if ent.alive and predicate(ent)]

    def entities(self) -> list[Entity]:
        """Return active entities in deterministic insertion order."""
        return [ent for ent in self._entities.values() if ent.alive]

    def render_ordered(self) -> list[Entity]:
        """Return visible entities sorted deterministically by ``(layer, id)``."""
        return sorted(
            (ent for ent in self._entities.values() if ent.alive and ent.visible),
            key=lambda e: (e.layer, e.id),
        )

    def snapshot_prev_transforms(self) -> None:
        for ent in self._entities.values():
            ent.snapshot_prev()

    def update_effects(self, dt: float, rng: Any = None) -> None:
        for ent in list(self._entities.values()):
            if not ent.alive:
                continue
            for eff in list(ent.effects):
                update_fn = getattr(eff, "update", None)
                if callable(update_fn):
                    update_fn(ent, dt, rng)

    def clear(self) -> None:
        for entity_id in list(self._entities.keys()):
            self._commit_remove(entity_id)
        self._pending_adds.clear()
        self._pending_removes.clear()
        self._next_id = 1

    def __len__(self) -> int:
        return len(self._entities)

    def __iter__(self) -> Iterator[Entity]:
        return iter(self.entities())
