"""Impact flash and expanding shockwave visual effects."""

from __future__ import annotations

from dataclasses import dataclass
from typing import Any

from motionforge.rendering.colors import ColorInput


class Flash:
    """Short additive impact flash on an entity triggered on collisions."""

    def __init__(
        self,
        *,
        duration: float = 0.16,
        color: ColorInput = "#FFFFFF",
        intensity: float = 0.85,
        radius_scale: float = 1.45,
    ) -> None:
        self.duration = max(0.01, float(duration))
        self.color = color
        self.intensity = max(0.0, min(1.0, float(intensity)))
        self.radius_scale = float(radius_scale)
        self._remaining: float = 0.0

    def trigger(self, *, duration: float | None = None, color: ColorInput | None = None) -> None:
        self._remaining = self.duration if duration is None else max(0.01, float(duration))
        if color is not None:
            self.color = color

    def update(self, entity: Any, dt: float, rng: Any = None) -> None:
        if self._remaining > 0.0:
            self._remaining = max(0.0, self._remaining - dt)

    def render_post(self, canvas: Any, entity: Any, alpha: float = 1.0) -> None:
        if self._remaining <= 0.0:
            return
        t = self._remaining / self.duration
        strength = (t * t) * self.intensity * entity.opacity
        pos = entity.interpolated_position(alpha)
        if entity.shape.value == "ring":
            canvas.draw_ring(
                pos,
                entity.radius * entity.scale,
                thickness=entity.thickness * (1.0 + 0.8 * t),
                color=self.color,
                opacity=strength,
                rotation=entity.interpolated_rotation(alpha),
                gap_angle=entity.gap_angle,
            )
        else:
            r = entity.radius * entity.scale * (1.0 + (self.radius_scale - 1.0) * (1.0 - t))
            canvas.draw_circle(pos, r, color=self.color, fill=True, opacity=strength)


@dataclass(slots=True)
class _WaveInstance:
    position: tuple[float, float]
    elapsed: float
    duration: float
    start_radius: float
    max_radius: float
    thickness: float
    color: ColorInput


class Shockwave:
    """Spawns bounded expanding fading ring shockwaves at impact locations."""

    def __init__(
        self,
        *,
        start_radius: float = 10.0,
        max_radius: float = 140.0,
        duration: float = 0.35,
        thickness: float = 4.0,
        color: ColorInput | None = None,
        max_active: int = 24,
    ) -> None:
        self.start_radius = float(start_radius)
        self.max_radius = float(max_radius)
        self.duration = max(0.02, float(duration))
        self.thickness = max(1.0, float(thickness))
        self.color = color
        self.max_active = max(1, int(max_active))
        self._waves: list[_WaveInstance] = []

    def trigger(
        self,
        position: tuple[float, float],
        *,
        color: ColorInput | None = None,
        max_radius: float | None = None,
        duration: float | None = None,
    ) -> None:
        if len(self._waves) >= self.max_active:
            self._waves.pop(0)
        self._waves.append(
            _WaveInstance(
                position=(float(position[0]), float(position[1])),
                elapsed=0.0,
                duration=self.duration if duration is None else max(0.02, float(duration)),
                start_radius=self.start_radius,
                max_radius=self.max_radius if max_radius is None else float(max_radius),
                thickness=self.thickness,
                color=color if color is not None else (self.color or "#FFFFFF"),
            )
        )

    def update(self, entity: Any, dt: float, rng: Any = None) -> None:
        alive: list[_WaveInstance] = []
        for w in self._waves:
            w.elapsed += dt
            if w.elapsed < w.duration:
                alive.append(w)
        self._waves = alive

    def render_post(self, canvas: Any, entity: Any, alpha: float = 1.0) -> None:
        for w in self._waves:
            p = min(1.0, w.elapsed / w.duration)
            eased = 1.0 - (1.0 - p) ** 3
            radius = w.start_radius + (w.max_radius - w.start_radius) * eased
            opacity = (1.0 - p) * (1.0 - p) * 0.85
            thick = max(1.0, w.thickness * (1.0 - 0.6 * p))
            canvas.draw_ring(w.position, radius, thickness=thick, color=w.color, opacity=opacity)
