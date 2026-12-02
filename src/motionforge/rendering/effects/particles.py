"""Bounded deterministic particle burst system."""

from __future__ import annotations

import math
from dataclasses import dataclass
from typing import Any

from motionforge.rendering.colors import ColorInput


@dataclass(slots=True)
class _Particle:
    x: float
    y: float
    vx: float
    vy: float
    radius: float
    color: ColorInput
    life: float
    max_life: float


class ParticleBurst:
    """Bounded pool of glowing fading particles emitted on collisions or ring breaks."""

    def __init__(
        self,
        *,
        max_particles: int = 500,
        default_count: int = 20,
        speed_range: tuple[float, float] = (90.0, 340.0),
        life_range: tuple[float, float] = (0.25, 0.75),
        radius_range: tuple[float, float] = (2.0, 5.5),
        gravity: tuple[float, float] = (0.0, 260.0),
        drag: float = 1.8,
    ) -> None:
        self.max_particles = max(1, int(max_particles))
        self.default_count = max(1, int(default_count))
        self.speed_range = (float(speed_range[0]), float(speed_range[1]))
        self.life_range = (float(life_range[0]), float(life_range[1]))
        self.radius_range = (float(radius_range[0]), float(radius_range[1]))
        self.gravity = (float(gravity[0]), float(gravity[1]))
        self.drag = max(0.0, float(drag))
        self._particles: list[_Particle] = []

    @property
    def active_count(self) -> int:
        return len(self._particles)

    def emit(
        self,
        position: tuple[float, float],
        *,
        count: int | None = None,
        color: ColorInput = "#00F5FF",
        rng: Any | None = None,
        speed_scale: float = 1.0,
        ring_radius: float = 0.0,
    ) -> None:
        """Spawn ``count`` particles at ``position`` (or along a ring if ``ring_radius > 0``)."""
        n = self.default_count if count is None else max(1, int(count))
        px, py = float(position[0]), float(position[1])
        s_min, s_max = self.speed_range
        l_min, l_max = self.life_range
        r_min, r_max = self.radius_range

        for i in range(n):
            if rng is not None:
                angle = float(rng.uniform(0.0, math.tau))
                speed = float(rng.uniform(s_min, s_max)) * speed_scale
                life = float(rng.uniform(l_min, l_max))
                rad = float(rng.uniform(r_min, r_max))
            else:
                angle = (i / n) * math.tau
                speed = (s_min + s_max) * 0.5 * speed_scale
                life = (l_min + l_max) * 0.5
                rad = (r_min + r_max) * 0.5

            sx = px + math.cos(angle) * ring_radius
            sy = py + math.sin(angle) * ring_radius
            vx = math.cos(angle) * speed
            vy = math.sin(angle) * speed

            if len(self._particles) >= self.max_particles:
                self._particles.pop(0)
            self._particles.append(
                _Particle(
                    x=sx,
                    y=sy,
                    vx=vx,
                    vy=vy,
                    radius=rad,
                    color=color,
                    life=life,
                    max_life=life,
                )
            )

    def update(self, entity: Any, dt: float, rng: Any = None) -> None:
        if not self._particles:
            return
        gx, gy = self.gravity
        damp = max(0.0, 1.0 - self.drag * dt)
        alive: list[_Particle] = []
        for p in self._particles:
            p.life -= dt
            if p.life <= 0.0:
                continue
            p.vx = (p.vx + gx * dt) * damp
            p.vy = (p.vy + gy * dt) * damp
            p.x += p.vx * dt
            p.y += p.vy * dt
            alive.append(p)
        self._particles = alive

    def render_post(self, canvas: Any, entity: Any, alpha: float = 1.0) -> None:
        if not canvas.particles_enabled or not self._particles:
            return
        for p in self._particles:
            frac = max(0.0, p.life / p.max_life)
            rad = max(0.8, p.radius * (0.3 + 0.7 * frac))
            canvas.draw_circle(
                (p.x, p.y),
                rad,
                color=p.color,
                fill=True,
                opacity=frac * 0.95,
            )
