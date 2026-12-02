"""Glow, soft bloom, pulsating outline, and color-cycling visual effects."""

from __future__ import annotations

import math
from typing import Any

from motionforge.rendering.colors import ColorInput, hsv_to_hex


class Glow:
    """Multi-layer cached soft additive glow attached to an entity."""

    def __init__(
        self,
        *,
        radius: float = 24.0,
        intensity: float = 0.75,
        layers: int = 3,
        color: ColorInput | None = None,
    ) -> None:
        self.radius = max(1.0, float(radius))
        self.intensity = max(0.0, min(2.0, float(intensity)))
        self.layers = max(1, min(5, int(layers)))
        self.color = color
        self.enabled: bool = True

    def update(self, entity: Any, dt: float, rng: Any = None) -> None:
        pass

    def render_pre(self, canvas: Any, entity: Any, alpha: float = 1.0) -> None:
        if not self.enabled or not canvas.glow_enabled or self.intensity <= 0.0:
            return
        pos = entity.interpolated_position(alpha)
        glow_color = self.color if self.color is not None else entity.color
        eff_intensity = self.intensity * entity.opacity
        if entity.shape.value == "ring":
            canvas.draw_glow_ring(
                pos,
                entity.radius * entity.scale,
                entity.thickness,
                glow_color,
                glow_radius=self.radius,
                intensity=eff_intensity,
                rotation=entity.interpolated_rotation(alpha),
                gap_angle=entity.gap_angle,
            )
        else:
            base_r = (
                entity.radius * entity.scale
                if entity.shape.value == "circle"
                else max(entity.width, entity.height) * 0.5 * entity.scale
            )
            canvas.draw_glow_circle(
                pos,
                base_r,
                glow_color,
                glow_radius=self.radius,
                intensity=eff_intensity,
                layers=self.layers,
            )


class PulseOutline:
    """Smoothly oscillating glowing outline around circular or ring entities."""

    def __init__(
        self,
        *,
        speed: float = 4.0,
        amplitude: float = 5.0,
        width: float = 2.0,
        color: ColorInput | None = None,
    ) -> None:
        self.speed = float(speed)
        self.amplitude = float(amplitude)
        self.width = max(1.0, float(width))
        self.color = color
        self._phase: float = 0.0

    def update(self, entity: Any, dt: float, rng: Any = None) -> None:
        self._phase += dt * self.speed

    def render_post(self, canvas: Any, entity: Any, alpha: float = 1.0) -> None:
        pulse = (math.sin(self._phase) + 1.0) * 0.5
        pos = entity.interpolated_position(alpha)
        color = self.color if self.color is not None else entity.color
        r = entity.radius * entity.scale + 2.0 + pulse * self.amplitude
        canvas.draw_ring(
            pos,
            r,
            thickness=self.width,
            color=color,
            opacity=(0.35 + 0.5 * (1.0 - pulse)) * entity.opacity,
            rotation=entity.interpolated_rotation(alpha),
            gap_angle=entity.gap_angle if entity.shape.value == "ring" else 0.0,
        )


class ColorCycle:
    """Cycles an entity's color smoothly through vibrant HSV hues over simulation time."""

    def __init__(
        self,
        *,
        speed: float = 0.2,
        saturation: float = 0.92,
        value: float = 1.0,
        hue_offset: float = 0.0,
    ) -> None:
        self.speed = float(speed)
        self.saturation = float(saturation)
        self.value = float(value)
        self._hue: float = float(hue_offset) % 1.0

    def update(self, entity: Any, dt: float, rng: Any = None) -> None:
        self._hue = (self._hue + dt * self.speed) % 1.0
        entity.color = hsv_to_hex(self._hue, self.saturation, self.value)
