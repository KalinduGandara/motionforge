"""Bounded fading motion trail effect."""

from __future__ import annotations

from collections import deque
from typing import Any

from motionforge.rendering.colors import ColorInput


class Trail:
    """Records a bounded history of recent positions and renders a tapered fading trail."""

    def __init__(
        self,
        *,
        length: int = 30,
        width: float | None = None,
        color: ColorInput | None = None,
        opacity: float = 0.65,
        sample_every: int = 2,
        taper: bool = True,
    ) -> None:
        self.length = max(2, int(length))
        self.width = width
        self.color = color
        self.opacity = max(0.0, min(1.0, float(opacity)))
        self.sample_every = max(1, int(sample_every))
        self.taper = bool(taper)

        self._points: deque[tuple[tuple[float, float], ColorInput, float]] = deque(
            maxlen=self.length
        )
        self._tick_counter: int = 0

    def clear(self) -> None:
        self._points.clear()

    def update(self, entity: Any, dt: float, rng: Any = None) -> None:
        self._tick_counter += 1
        if self._tick_counter % self.sample_every != 0:
            return
        col = self.color if self.color is not None else entity.color
        rad = (
            float(self.width * 0.5)
            if self.width is not None
            else float(entity.radius * entity.scale)
        )
        self._points.append((entity.position, col, rad))

    def render_pre(self, canvas: Any, entity: Any, alpha: float = 1.0) -> None:
        if not canvas.trails_enabled or len(self._points) < 2:
            return
        pts = list(self._points)
        n = len(pts)
        for i in range(n - 1):
            frac = (i + 1) / n
            p0, col, r0 = pts[i]
            p1, _, _ = pts[i + 1]
            seg_alpha = self.opacity * (frac * frac) * entity.opacity
            if seg_alpha < 0.02:
                continue
            seg_r = max(1.0, r0 * (0.15 + 0.85 * frac) if self.taper else r0)
            canvas.draw_line(
                p0,
                p1,
                color=col,
                thickness=seg_r * 2.0,
                opacity=seg_alpha,
            )
            if seg_r >= 2.0:
                canvas.draw_circle(p1, seg_r, color=col, fill=True, opacity=seg_alpha)
