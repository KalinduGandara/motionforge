"""Reusable easing functions mapping progress ``t`` in ``[0, 1]`` to eased values."""

from __future__ import annotations

import math
from collections.abc import Callable

EasingFn = Callable[[float], float]


def _clamp01(t: float) -> float:
    return 0.0 if t <= 0.0 else (1.0 if t >= 1.0 else t)


def linear(t: float) -> float:
    return _clamp01(t)


def ease_in_quad(t: float) -> float:
    t = _clamp01(t)
    return t * t


def ease_out_quad(t: float) -> float:
    t = _clamp01(t)
    return 1.0 - (1.0 - t) * (1.0 - t)


def ease_in_out_quad(t: float) -> float:
    t = _clamp01(t)
    return 2.0 * t * t if t < 0.5 else 1.0 - ((-2.0 * t + 2.0) ** 2) / 2.0


def ease_in_cubic(t: float) -> float:
    t = _clamp01(t)
    return t * t * t


def ease_out_cubic(t: float) -> float:
    t = _clamp01(t)
    return 1.0 - (1.0 - t) ** 3


def ease_in_out_cubic(t: float) -> float:
    t = _clamp01(t)
    return 4.0 * t * t * t if t < 0.5 else 1.0 - ((-2.0 * t + 2.0) ** 3) / 2.0


def ease_in_sine(t: float) -> float:
    t = _clamp01(t)
    return 1.0 - math.cos((t * math.pi) * 0.5)


def ease_out_sine(t: float) -> float:
    t = _clamp01(t)
    return math.sin((t * math.pi) * 0.5)


def ease_in_out_sine(t: float) -> float:
    t = _clamp01(t)
    return -(math.cos(math.pi * t) - 1.0) * 0.5


def ease_out_bounce(t: float) -> float:
    t = _clamp01(t)
    n1 = 7.5625
    d1 = 2.75
    if t < 1.0 / d1:
        return n1 * t * t
    if t < 2.0 / d1:
        t -= 1.5 / d1
        return n1 * t * t + 0.75
    if t < 2.5 / d1:
        t -= 2.25 / d1
        return n1 * t * t + 0.9375
    t -= 2.625 / d1
    return n1 * t * t + 0.984375


def ease_in_bounce(t: float) -> float:
    return 1.0 - ease_out_bounce(1.0 - _clamp01(t))


def ease_in_out_bounce(t: float) -> float:
    t = _clamp01(t)
    if t < 0.5:
        return (1.0 - ease_out_bounce(1.0 - 2.0 * t)) * 0.5
    return (1.0 + ease_out_bounce(2.0 * t - 1.0)) * 0.5


def ease_out_elastic(t: float) -> float:
    t = _clamp01(t)
    if t == 0.0 or t == 1.0:
        return t
    c4 = math.tau / 3.0
    return (2.0 ** (-10.0 * t)) * math.sin((t * 10.0 - 0.75) * c4) + 1.0


def ease_in_elastic(t: float) -> float:
    t = _clamp01(t)
    if t == 0.0 or t == 1.0:
        return t
    c4 = math.tau / 3.0
    return -(2.0 ** (10.0 * t - 10.0)) * math.sin((t * 10.0 - 10.75) * c4)


class Easing:
    """Namespace of standard easing curves."""

    LINEAR = staticmethod(linear)
    EASE_IN = staticmethod(ease_in_cubic)
    EASE_OUT = staticmethod(ease_out_cubic)
    EASE_IN_OUT = staticmethod(ease_in_out_cubic)
    IN_QUAD = staticmethod(ease_in_quad)
    OUT_QUAD = staticmethod(ease_out_quad)
    IN_OUT_QUAD = staticmethod(ease_in_out_quad)
    IN_CUBIC = staticmethod(ease_in_cubic)
    OUT_CUBIC = staticmethod(ease_out_cubic)
    IN_OUT_CUBIC = staticmethod(ease_in_out_cubic)
    IN_SINE = staticmethod(ease_in_sine)
    OUT_SINE = staticmethod(ease_out_sine)
    IN_OUT_SINE = staticmethod(ease_in_out_sine)
    IN_BOUNCE = staticmethod(ease_in_bounce)
    OUT_BOUNCE = staticmethod(ease_out_bounce)
    IN_OUT_BOUNCE = staticmethod(ease_in_out_bounce)
    IN_ELASTIC = staticmethod(ease_in_elastic)
    OUT_ELASTIC = staticmethod(ease_out_elastic)


_EASING_BY_NAME: dict[str, EasingFn] = {
    "linear": linear,
    "ease_in": ease_in_cubic,
    "ease_out": ease_out_cubic,
    "ease_in_out": ease_in_out_cubic,
    "ease_in_quad": ease_in_quad,
    "ease_out_quad": ease_out_quad,
    "ease_in_out_quad": ease_in_out_quad,
    "ease_in_cubic": ease_in_cubic,
    "ease_out_cubic": ease_out_cubic,
    "ease_in_out_cubic": ease_in_out_cubic,
    "sine": ease_in_out_sine,
    "ease_in_sine": ease_in_sine,
    "ease_out_sine": ease_out_sine,
    "ease_in_out_sine": ease_in_out_sine,
    "cubic": ease_in_out_cubic,
    "bounce": ease_out_bounce,
    "ease_in_bounce": ease_in_bounce,
    "ease_out_bounce": ease_out_bounce,
    "ease_in_out_bounce": ease_in_out_bounce,
    "elastic": ease_out_elastic,
    "ease_in_elastic": ease_in_elastic,
    "ease_out_elastic": ease_out_elastic,
}


def resolve_easing(easing: str | EasingFn) -> EasingFn:
    """Resolve an easing name or callable to an ``EasingFn``."""
    if callable(easing):
        return easing
    key = easing.strip().lower()
    if key not in _EASING_BY_NAME:
        raise ValueError(f"Unknown easing {easing!r}. Available: {sorted(_EASING_BY_NAME)}")
    return _EASING_BY_NAME[key]
