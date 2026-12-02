"""Simulation-time timeline supporting delayed/repeated actions, sequences, and parallel groups."""

from __future__ import annotations

from collections.abc import Callable
from dataclasses import dataclass
from typing import Any

from motionforge.animation.easing import EasingFn
from motionforge.animation.tween import KeyframeTrack, Tween
from motionforge.core.event_bus import EventBus
from motionforge.core.events import AnimationCompletedEvent, TimerEvent


class _TimelineAction:
    name: str = ""
    target: Any = None
    finished: bool = False

    def update(self, dt: float, time: float, tick: int) -> bool:
        raise NotImplementedError


class _CallbackAction(_TimelineAction):
    def __init__(self, fn: Callable[[], Any], name: str = "callback") -> None:
        self._fn = fn
        self.name = name
        self.finished = False

    def update(self, dt: float, time: float, tick: int) -> bool:
        if not self.finished:
            self._fn()
            self.finished = True
        return True


class _WaitAction(_TimelineAction):
    def __init__(self, duration: float) -> None:
        self._remaining = max(0.0, float(duration))
        self.name = "wait"
        self.finished = False

    def update(self, dt: float, time: float, tick: int) -> bool:
        self._remaining -= dt
        if self._remaining <= 1e-9:
            self.finished = True
        return self.finished


class _TweenAdapter(_TimelineAction):
    def __init__(self, tween: Tween | KeyframeTrack) -> None:
        self._tween = tween
        self.name = tween.name
        self.target = tween.target
        self.finished = False

    def update(self, dt: float, time: float, tick: int) -> bool:
        self.finished = self._tween.update(dt)
        return self.finished


class Sequence(_TimelineAction):
    """Runs child timeline actions sequentially."""

    def __init__(self, *actions: Any, name: str = "sequence") -> None:
        self._actions: list[_TimelineAction] = [_wrap_action(a) for a in actions]
        self._index: int = 0
        self.name = name
        self.finished = len(self._actions) == 0

    def update(self, dt: float, time: float, tick: int) -> bool:
        if self.finished:
            return True
        while self._index < len(self._actions):
            if self._actions[self._index].update(dt, time, tick):
                self._index += 1
            else:
                return False
        self.finished = True
        return True


class Parallel(_TimelineAction):
    """Runs child timeline actions simultaneously until all finish."""

    def __init__(self, *actions: Any, name: str = "parallel") -> None:
        self._actions: list[_TimelineAction] = [_wrap_action(a) for a in actions]
        self.name = name
        self.finished = len(self._actions) == 0

    def update(self, dt: float, time: float, tick: int) -> bool:
        if self.finished:
            return True
        all_done = True
        for act in self._actions:
            if not act.finished and not act.update(dt, time, tick):
                all_done = False
        self.finished = all_done
        return all_done


@dataclass
class _ScheduledTimer:
    next_time: float
    interval: float | None
    remaining: int | None
    callback: Callable[[], None] | None
    name: str
    fired_count: int = 0
    cancelled: bool = False


def _wrap_action(item: Any) -> _TimelineAction:
    if isinstance(item, _TimelineAction):
        return item
    if isinstance(item, (Tween, KeyframeTrack)):
        return _TweenAdapter(item)
    if callable(item):
        fn: Callable[[], Any] = item  # type: ignore[assignment]
        return _CallbackAction(fn)
    if isinstance(item, (int, float)):
        return _WaitAction(float(item))
    raise TypeError(f"Unsupported timeline action: {item!r}")


class Timeline:
    """Deterministic animation and callback scheduler driven strictly by simulation time."""

    def __init__(self, events: EventBus | None = None) -> None:
        self._events = events
        self._time: float = 0.0
        self._actions: list[_TimelineAction] = []
        self._timers: list[_ScheduledTimer] = []

    def after(
        self,
        delay: float,
        callback: Callable[[], None],
        *,
        name: str = "",
    ) -> _ScheduledTimer:
        """Schedule a one-shot callback ``delay`` seconds of simulation time from now."""
        timer = _ScheduledTimer(
            next_time=self._time + max(0.0, float(delay)),
            interval=None,
            remaining=1,
            callback=callback,
            name=name or "after",
        )
        self._timers.append(timer)
        return timer

    def every(
        self,
        interval: float,
        callback: Callable[[], None] | None = None,
        *,
        repeat: int | None = None,
        start_delay: float | None = None,
        name: str = "",
    ) -> _ScheduledTimer:
        """Schedule a repeating callback and/or ``TimerEvent`` every ``interval`` seconds."""
        if interval <= 0.0:
            raise ValueError(f"interval must be positive, got {interval}")
        delay = float(interval) if start_delay is None else max(0.0, float(start_delay))
        timer = _ScheduledTimer(
            next_time=self._time + delay,
            interval=float(interval),
            remaining=repeat,
            callback=callback,
            name=name or "timer",
        )
        self._timers.append(timer)
        return timer

    def tween(
        self,
        target: Any,
        attr: str,
        end: Any,
        duration: float,
        *,
        start: Any | None = None,
        delay: float = 0.0,
        easing: str | EasingFn = "ease_in_out",
        on_complete: Callable[[], None] | None = None,
        name: str = "",
    ) -> Tween:
        """Animate ``target.<attr>`` to ``end`` over ``duration`` seconds."""
        tw = Tween(
            target,
            attr,
            end,
            duration,
            start=start,
            easing=easing,
            on_complete=on_complete,
            name=name,
        )
        if delay > 0.0:
            self._actions.append(Sequence(_WaitAction(delay), tw, name=tw.name))
        else:
            self._actions.append(_TweenAdapter(tw))
        return tw

    def keyframes(
        self,
        target: Any,
        attr: str,
        stops: list[tuple[float, Any]],
        *,
        easing: str | EasingFn = "linear",
        delay: float = 0.0,
        on_complete: Callable[[], None] | None = None,
        name: str = "",
    ) -> KeyframeTrack:
        """Animate ``target.<attr>`` along ``[(t, val), ...]`` keyframes."""
        track = KeyframeTrack(
            target,
            attr,
            stops,
            easing=easing,
            on_complete=on_complete,
            name=name,
        )
        if delay > 0.0:
            self._actions.append(Sequence(_WaitAction(delay), track, name=track.name))
        else:
            self._actions.append(_TweenAdapter(track))
        return track

    def sequence(self, *actions: Any, name: str = "sequence") -> Sequence:
        seq = Sequence(*actions, name=name)
        self._actions.append(seq)
        return seq

    def parallel(self, *actions: Any, name: str = "parallel") -> Parallel:
        par = Parallel(*actions, name=name)
        self._actions.append(par)
        return par

    def add(self, action: Any) -> None:
        self._actions.append(_wrap_action(action))

    def advance(self, dt: float, *, time: float, tick: int) -> None:
        """Advance all scheduled timers and animations by one simulation tick."""
        self._time = time

        # 1. Process due timers in deterministic registration order.
        active_timers: list[_ScheduledTimer] = []
        for timer in list(self._timers):
            if timer.cancelled:
                continue
            while not timer.cancelled and self._time + 1e-9 >= timer.next_time:
                timer.fired_count += 1
                if timer.callback is not None:
                    timer.callback()
                if self._events is not None:
                    self._events.publish(
                        TimerEvent(time=time, tick=tick, name=timer.name, count=timer.fired_count)
                    )
                if timer.remaining is not None:
                    timer.remaining -= 1
                    if timer.remaining <= 0:
                        timer.cancelled = True
                        break
                if timer.interval is None:
                    timer.cancelled = True
                    break
                timer.next_time += timer.interval
            if not timer.cancelled:
                active_timers.append(timer)
        self._timers = active_timers

        # 2. Advance active tweens, sequences, and parallel blocks.
        remaining_actions: list[_TimelineAction] = []
        for act in list(self._actions):
            done = act.update(dt, time, tick)
            if done:
                if self._events is not None:
                    self._events.publish(
                        AnimationCompletedEvent(
                            time=time, tick=tick, name=act.name, target=act.target
                        )
                    )
            else:
                remaining_actions.append(act)
        self._actions = remaining_actions

    def clear(self) -> None:
        self._actions.clear()
        self._timers.clear()
        self._time = 0.0
