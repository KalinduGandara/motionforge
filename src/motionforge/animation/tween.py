"""Property tweens and multi-stop keyframe tracks driven strictly by simulation time."""

from __future__ import annotations

from collections.abc import Callable
from typing import Any

from motionforge.animation.easing import EasingFn, resolve_easing


def _parse_hex_rgb(val: str) -> tuple[int, int, int]:
    s = val.lstrip("#")
    return (int(s[0:2], 16), int(s[2:4], 16), int(s[4:6], 16))


def _interpolate_value(start: Any, end: Any, t: float) -> Any:
    if (
        isinstance(start, str)
        and start.startswith("#")
        and isinstance(end, str)
        and end.startswith("#")
    ):
        r0, g0, b0 = _parse_hex_rgb(start)
        r1, g1, b1 = _parse_hex_rgb(end)
        r = max(0, min(255, round(r0 + (r1 - r0) * t)))
        g = max(0, min(255, round(g0 + (g1 - g0) * t)))
        b = max(0, min(255, round(b0 + (b1 - b0) * t)))
        return f"#{r:02X}{g:02X}{b:02X}"

    if (
        isinstance(start, (tuple, list))
        and isinstance(end, (tuple, list))
        and len(start) == len(end)
    ):
        out = tuple(float(a) + (float(b) - float(a)) * t for a, b in zip(start, end, strict=True))
        return out if isinstance(start, tuple) else list(out)

    if isinstance(start, (int, float)) and isinstance(end, (int, float)):
        return float(start) + (float(end) - float(start)) * t

    raise TypeError(f"Cannot interpolate between {type(start).__name__} and {type(end).__name__}")


class Tween:
    """Interpolates an attribute on ``target`` from ``start`` to ``end`` over ``duration``."""

    def __init__(
        self,
        target: Any,
        attr: str,
        end: Any,
        duration: float,
        *,
        start: Any | None = None,
        easing: str | EasingFn = "ease_in_out",
        on_complete: Callable[[], None] | None = None,
        name: str = "",
    ) -> None:
        self.target = target
        self.attr = attr
        self.end = end
        self.duration = max(1e-6, float(duration))
        self.start = start
        self.easing: EasingFn = resolve_easing(easing)
        self.on_complete = on_complete
        self.name = name or f"tween:{attr}"

        self._elapsed: float = 0.0
        self._started: bool = False
        self.finished: bool = False

    def reset(self) -> None:
        self._elapsed = 0.0
        self._started = False
        self.finished = False

    def update(self, dt: float) -> bool:
        """Advance tween by simulation ``dt``; return True once finished."""
        if self.finished:
            return True
        if not self._started:
            if self.start is None:
                self.start = getattr(self.target, self.attr)
            self._started = True

        self._elapsed += dt
        progress = min(1.0, self._elapsed / self.duration)
        eased = self.easing(progress)
        value = _interpolate_value(self.start, self.end, eased)
        setattr(self.target, self.attr, value)

        if progress >= 1.0:
            self.finished = True
            if self.on_complete is not None:
                self.on_complete()
            return True
        return False


class KeyframeTrack:
    """Interpolates a property through ordered ``(time_seconds, value)`` keyframes."""

    def __init__(
        self,
        target: Any,
        attr: str,
        keyframes: list[tuple[float, Any]],
        *,
        easing: str | EasingFn = "linear",
        on_complete: Callable[[], None] | None = None,
        name: str = "",
    ) -> None:
        if len(keyframes) < 2:
            raise ValueError("KeyframeTrack requires at least two (time, value) stops.")
        self.target = target
        self.attr = attr
        self.keyframes = sorted(keyframes, key=lambda kv: kv[0])
        self.easing: EasingFn = resolve_easing(easing)
        self.on_complete = on_complete
        self.name = name or f"keyframes:{attr}"
        self._elapsed: float = 0.0
        self.finished: bool = False

    def update(self, dt: float) -> bool:
        if self.finished:
            return True
        self._elapsed += dt
        end_t = self.keyframes[-1][0]

        if self._elapsed <= self.keyframes[0][0]:
            setattr(self.target, self.attr, self.keyframes[0][1])
            return False

        for i in range(len(self.keyframes) - 1):
            t0, v0 = self.keyframes[i]
            t1, v1 = self.keyframes[i + 1]
            if self._elapsed <= t1 or i == len(self.keyframes) - 2:
                span = max(1e-6, t1 - t0)
                local_t = max(0.0, min(1.0, (self._elapsed - t0) / span))
                setattr(self.target, self.attr, _interpolate_value(v0, v1, self.easing(local_t)))
                break

        if self._elapsed >= end_t:
            self.finished = True
            if self.on_complete is not None:
                self.on_complete()
            return True
        return False
