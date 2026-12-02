"""Lightweight synchronous typed event bus with deterministic dispatch ordering."""

from __future__ import annotations

from collections.abc import Callable
from dataclasses import dataclass
from typing import TypeVar

from motionforge.core.events import Event

TEvent = TypeVar("TEvent", bound=Event)


@dataclass(frozen=True, slots=True)
class SubscriptionHandle:
    """Opaque handle returned by ``EventBus.subscribe`` for clean unsubscription."""

    id: int
    event_type: type[Event]
    owner_id: str | None = None


@dataclass(slots=True)
class _Subscription:
    handle: SubscriptionHandle
    handler: Callable[[Event], None]


class EventBus:
    """Synchronous event bus preserving deterministic registration order.

    Subscribers registered for an event type receive events of that exact type
    or any subclass (via MRO lookup). Modifying subscriptions inside a handler
    is safe because dispatch iterates over a snapshot of matching handlers.
    """

    def __init__(self) -> None:
        self._next_id: int = 1
        self._subscribers: dict[type[Event], list[_Subscription]] = {}
        self._event_counts: dict[type[Event], int] = {}

    def subscribe(
        self,
        event_type: type[TEvent],
        handler: Callable[[TEvent], None],
        *,
        owner_id: str | None = None,
    ) -> SubscriptionHandle:
        """Register ``handler`` to receive events of ``event_type``."""
        if not isinstance(event_type, type) or not issubclass(event_type, Event):
            raise TypeError(f"event_type must be an Event subclass, got {event_type!r}")

        handle = SubscriptionHandle(
            id=self._next_id,
            event_type=event_type,
            owner_id=owner_id,
        )
        self._next_id += 1
        sub = _Subscription(handle=handle, handler=handler)  # type: ignore[arg-type]
        self._subscribers.setdefault(event_type, []).append(sub)
        return handle

    def unsubscribe(
        self,
        handle_or_type: SubscriptionHandle | type[Event],
        handler: Callable[..., None] | None = None,
    ) -> bool:
        """Remove a subscription by handle or by ``(event_type, handler)`` pair."""
        if isinstance(handle_or_type, SubscriptionHandle):
            subs = self._subscribers.get(handle_or_type.event_type)
            if not subs:
                return False
            before = len(subs)
            self._subscribers[handle_or_type.event_type] = [
                s for s in subs if s.handle.id != handle_or_type.id
            ]
            return len(self._subscribers[handle_or_type.event_type]) < before

        if handler is None:
            raise ValueError("handler must be provided when unsubscribing by event type")
        subs = self._subscribers.get(handle_or_type)
        if not subs:
            return False
        before = len(subs)
        self._subscribers[handle_or_type] = [s for s in subs if s.handler is not handler]
        return len(self._subscribers[handle_or_type]) < before

    def unsubscribe_owner(self, owner_id: str) -> int:
        """Remove all subscriptions owned by ``owner_id`` and return the count removed."""
        removed = 0
        for event_type, subs in list(self._subscribers.items()):
            kept = [s for s in subs if s.handle.owner_id != owner_id]
            removed += len(subs) - len(kept)
            self._subscribers[event_type] = kept
        return removed

    def publish(self, event: Event) -> None:
        """Dispatch ``event`` synchronously to matching subscribers in registration order."""
        event_cls = type(event)
        self._event_counts[event_cls] = self._event_counts.get(event_cls, 0) + 1

        # Collect matching subscriptions across MRO and sort by registration id for stability.
        matched: list[_Subscription] = []
        for cls in event_cls.__mro__:
            if cls is object or not issubclass(cls, Event):
                continue
            subs = self._subscribers.get(cls)
            if subs:
                matched.extend(subs)

        if not matched:
            return

        if len(matched) > 1:
            matched.sort(key=lambda s: s.handle.id)

        for sub in matched:
            sub.handler(event)

    def count(self, event_type: type[Event] | None = None) -> int:
        """Return total number of published events (optionally filtered by type)."""
        if event_type is None:
            return sum(self._event_counts.values())
        return sum(
            count for cls, count in self._event_counts.items() if issubclass(cls, event_type)
        )

    def clear(self) -> None:
        """Remove all subscribers and reset counters."""
        self._subscribers.clear()
        self._event_counts.clear()
