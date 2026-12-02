"""Deterministic contact lifecycle tracker (begin / persist / end)."""

from __future__ import annotations

from dataclasses import dataclass
from typing import Any

from motionforge.core.events import CollisionEvent, CollisionPhase


@dataclass(slots=True)
class ContactRecord:
    """Raw contact details observed between two bodies during a single tick."""

    entity_a: Any
    entity_b: Any
    position: tuple[float, float]
    normal: tuple[float, float]
    relative_speed: float
    impulse: float


def _pair_key(entity_a: Any, entity_b: Any) -> tuple[str, str]:
    id_a = str(getattr(entity_a, "id", id(entity_a)))
    id_b = str(getattr(entity_b, "id", id(entity_b)))
    return (id_a, id_b) if id_a <= id_b else (id_b, id_a)


class ContactTracker:
    """Tracks active body pairs across ticks to emit BEGIN, PERSIST, and END phases.

    Multiple substeps within one tick are deduplicated into a single contact
    record per colliding pair (keeping the maximum impulse/relative_speed), so
    scene audio and VFX callbacks are not flooded during sustained contacts.
    """

    def __init__(self) -> None:
        self._active: dict[tuple[str, str], ContactRecord] = {}
        self._current: dict[tuple[str, str], ContactRecord] = {}

    def record(self, contact: ContactRecord) -> None:
        """Record a contact observed during a substep of the current tick."""
        key = _pair_key(contact.entity_a, contact.entity_b)
        existing = self._current.get(key)
        if existing is None or contact.impulse > existing.impulse:
            self._current[key] = contact

    def finalize_tick(self, *, time: float, tick: int) -> list[CollisionEvent]:
        """Compute deterministic BEGIN/PERSIST/END events for the finished tick."""
        events: list[CollisionEvent] = []

        # Sort keys for guaranteed deterministic dispatch order.
        for key in sorted(self._current.keys()):
            rec = self._current[key]
            phase = CollisionPhase.PERSIST if key in self._active else CollisionPhase.BEGIN
            events.append(
                CollisionEvent(
                    time=time,
                    tick=tick,
                    entity_a=rec.entity_a,
                    entity_b=rec.entity_b,
                    position=rec.position,
                    normal=rec.normal,
                    relative_speed=rec.relative_speed,
                    impulse=rec.impulse,
                    phase=phase,
                )
            )

        ended_keys = sorted(set(self._active.keys()) - set(self._current.keys()))
        for key in ended_keys:
            prev = self._active[key]
            # Only emit END if both entities are still alive.
            if getattr(prev.entity_a, "alive", True) and getattr(prev.entity_b, "alive", True):
                events.append(
                    CollisionEvent(
                        time=time,
                        tick=tick,
                        entity_a=prev.entity_a,
                        entity_b=prev.entity_b,
                        position=prev.position,
                        normal=prev.normal,
                        relative_speed=0.0,
                        impulse=0.0,
                        phase=CollisionPhase.END,
                    )
                )

        self._active = self._current
        self._current = {}
        return events

    def remove_entity(self, entity_id: str) -> None:
        """Purge active contacts referencing a removed entity."""
        self._active = {k: v for k, v in self._active.items() if entity_id not in k}
        self._current = {k: v for k, v in self._current.items() if entity_id not in k}

    def clear(self) -> None:
        self._active.clear()
        self._current.clear()
