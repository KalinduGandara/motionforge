"""Camera: single source of truth for world-to-screen coordinate conversion, zoom, and shake."""

from __future__ import annotations

from typing import Any


class Camera:
    """Maps world coordinates (center origin, +X right, +Y down) to screen pixels.

    All world-to-screen and screen-to-world transforms are centralized here.
    """

    def __init__(
        self,
        width: int,
        height: int,
        *,
        position: tuple[float, float] = (0.0, 0.0),
        zoom: float = 1.0,
        render_scale: float = 1.0,
    ) -> None:
        self.width: int = int(width)
        self.height: int = int(height)
        self.position: tuple[float, float] = (float(position[0]), float(position[1]))
        self.zoom: float = max(1e-4, float(zoom))
        self.render_scale: float = max(1e-4, float(render_scale))

        self._shake_intensity: float = 0.0
        self._shake_duration: float = 0.0
        self._shake_remaining: float = 0.0
        self._shake_offset: tuple[float, float] = (0.0, 0.0)

    @property
    def effective_scale(self) -> float:
        return self.zoom * self.render_scale

    @property
    def center_screen(self) -> tuple[float, float]:
        return (self.width * 0.5, self.height * 0.5)

    def shake(self, intensity: float = 10.0, duration: float = 0.2) -> None:
        """Trigger deterministic screen shake decaying over ``duration`` seconds."""
        if intensity >= self._shake_intensity or self._shake_remaining <= 0.0:
            self._shake_intensity = float(intensity)
            self._shake_duration = max(1e-4, float(duration))
            self._shake_remaining = self._shake_duration

    def update(self, dt: float, rng: Any | None = None) -> None:
        """Advance screen-shake offset deterministically using simulation ``dt`` and ``rng``."""
        if self._shake_remaining <= 0.0:
            self._shake_offset = (0.0, 0.0)
            self._shake_intensity = 0.0
            return

        self._shake_remaining = max(0.0, self._shake_remaining - dt)
        decay = self._shake_remaining / max(1e-6, self._shake_duration)
        amp = self._shake_intensity * decay
        if rng is not None:
            ox = float(rng.uniform(-amp, amp))
            oy = float(rng.uniform(-amp, amp))
        else:
            ox = amp if (int(self._shake_remaining * 1000) % 2 == 0) else -amp
            oy = -ox * 0.5
        self._shake_offset = (ox, oy)

    def world_to_screen(self, x: float, y: float) -> tuple[float, float]:
        """Convert world coordinates ``(x, y)`` to screen pixel coordinates."""
        s = self.effective_scale
        cx, cy = self.position
        sx = (x - cx + self._shake_offset[0]) * s + self.width * 0.5
        sy = (y - cy + self._shake_offset[1]) * s + self.height * 0.5
        return (sx, sy)

    def screen_to_world(self, sx: float, sy: float) -> tuple[float, float]:
        """Convert screen pixel coordinates back into world space."""
        s = self.effective_scale
        cx, cy = self.position
        wx = (sx - self.width * 0.5) / s + cx - self._shake_offset[0]
        wy = (sy - self.height * 0.5) / s + cy - self._shake_offset[1]
        return (wx, wy)

    def scale_length(self, world_length: float) -> float:
        """Scale a world-space radius or thickness into pixel units."""
        return float(world_length) * self.effective_scale
