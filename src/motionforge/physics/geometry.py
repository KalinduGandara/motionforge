"""2D computational geometry helpers for analytical collision detection and reflection."""

from __future__ import annotations

import math

Vec2 = tuple[float, float]


def vec_add(a: Vec2, b: Vec2) -> Vec2:
    return (a[0] + b[0], a[1] + b[1])


def vec_sub(a: Vec2, b: Vec2) -> Vec2:
    return (a[0] - b[0], a[1] - b[1])


def vec_scale(v: Vec2, s: float) -> Vec2:
    return (v[0] * s, v[1] * s)


def vec_dot(a: Vec2, b: Vec2) -> float:
    return a[0] * b[0] + a[1] * b[1]


def vec_len(v: Vec2) -> float:
    return math.hypot(v[0], v[1])


def vec_normalize(v: Vec2) -> Vec2:
    length = math.hypot(v[0], v[1])
    if length <= 1e-12:
        return (0.0, 0.0)
    return (v[0] / length, v[1] / length)


def vec_reflect(velocity: Vec2, normal: Vec2, restitution: float = 1.0) -> Vec2:
    """Reflect ``velocity`` across unit ``normal`` with bounce factor ``restitution``."""
    vn = vec_dot(velocity, normal)
    if vn >= 0.0:
        return velocity
    factor = (1.0 + restitution) * vn
    return (velocity[0] - factor * normal[0], velocity[1] - factor * normal[1])


def normalize_angle(angle: float) -> float:
    """Normalize an angle in radians to ``[0, 2*pi)``."""
    return angle % math.tau


def shortest_angle_diff(angle: float, reference: float) -> float:
    """Signed shortest angular difference ``angle - reference`` in ``[-pi, pi)``."""
    return (angle - reference + math.pi) % math.tau - math.pi


def angle_in_gap(angle: float, ring_rotation: float, gap_angle: float) -> bool:
    """Return True if ``angle`` lies strictly inside a ring's opening gap."""
    if gap_angle <= 0.0:
        return False
    return abs(shortest_angle_diff(angle, ring_rotation)) < (gap_angle * 0.5)


def closest_point_on_segment(point: Vec2, seg_a: Vec2, seg_b: Vec2) -> tuple[Vec2, float]:
    """Return ``(closest_point, t)`` on segment AB where ``t`` is in ``[0, 1]``."""
    abx = seg_b[0] - seg_a[0]
    aby = seg_b[1] - seg_a[1]
    ab_len_sq = abx * abx + aby * aby
    if ab_len_sq <= 1e-12:
        return seg_a, 0.0
    t = ((point[0] - seg_a[0]) * abx + (point[1] - seg_a[1]) * aby) / ab_len_sq
    t = max(0.0, min(1.0, t))
    return (seg_a[0] + abx * t, seg_a[1] + aby * t), t


def transform_points(points: list[Vec2], position: Vec2, rotation: float) -> list[Vec2]:
    """Transform local polygon vertices to world coordinates."""
    cos_r = math.cos(rotation)
    sin_r = math.sin(rotation)
    px, py = position
    return [(px + x * cos_r - y * sin_r, py + x * sin_r + y * cos_r) for x, y in points]


def rectangle_world_vertices(
    position: Vec2, width: float, height: float, rotation: float
) -> list[Vec2]:
    """Return the 4 world-space corners of an oriented rectangle."""
    hw = width * 0.5
    hh = height * 0.5
    local = [(-hw, -hh), (hw, -hh), (hw, hh), (-hw, hh)]
    return transform_points(local, position, rotation)
