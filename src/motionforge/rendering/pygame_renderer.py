"""Default Pygame Community Edition software renderer."""

from __future__ import annotations

import os
from pathlib import Path
from typing import Any

import numpy as np

from motionforge.core.config import RenderingConfig, VideoConfig
from motionforge.rendering.camera import Camera
from motionforge.rendering.canvas import Canvas, _SurfaceCaches
from motionforge.rendering.colors import to_rgb


class PygameRenderer:
    """Renders MotionForge worlds onto off-screen or window-backed Pygame CE surfaces."""

    def __init__(
        self,
        video_config: VideoConfig,
        rendering_config: RenderingConfig | None = None,
        *,
        headless: bool = True,
    ) -> None:
        self.video_config = video_config
        self.rendering_config = rendering_config or RenderingConfig()
        self.width: int = int(video_config.width)
        self.height: int = int(video_config.height)
        self.headless: bool = headless

        if headless:
            os.environ.setdefault("SDL_VIDEODRIVER", "dummy")
            os.environ.setdefault("SDL_AUDIODRIVER", "dummy")
        os.environ.setdefault("PYGAME_HIDE_SUPPORT_PROMPT", "1")

        import pygame
        from pygame import gfxdraw

        self._pg: Any = pygame
        self._gfx: Any = gfxdraw

        if not pygame.font.get_init():
            pygame.font.init()

        flags = pygame.SRCALPHA if video_config.transparent else 0
        self.surface: Any = pygame.Surface((self.width, self.height), flags)
        self._caches = _SurfaceCaches()
        self._closed: bool = False

    def _get_gradient_surface(
        self, top_rgb: tuple[int, int, int], bottom_rgb: tuple[int, int, int]
    ) -> Any:
        key = (self.width, self.height, top_rgb, bottom_rgb)
        cached = self._caches.gradients.get(key)
        if cached is not None:
            return cached

        t = np.linspace(0.0, 1.0, self.height, dtype=np.float32)[:, None]
        top = np.array(top_rgb, dtype=np.float32)[None, :]
        bot = np.array(bottom_rgb, dtype=np.float32)[None, :]
        col_row = np.clip(top + (bot - top) * t, 0, 255).astype(np.uint8)
        # Tile horizontally across width
        img = np.broadcast_to(col_row[:, None, :], (self.height, self.width, 3)).copy()
        surf = self._pg.image.frombuffer(img.tobytes(), (self.width, self.height), "RGB")
        self._caches.gradients[key] = surf
        return surf

    def begin_frame(
        self,
        background: str | None = None,
        gradient: tuple[str, str] | None = None,
        transparent: bool | None = None,
    ) -> None:
        is_transparent = self.video_config.transparent if transparent is None else transparent
        if is_transparent:
            self.surface.fill((0, 0, 0, 0))
            return

        grad = self.video_config.background_gradient if gradient is None else gradient
        if grad is not None:
            grad_surf = self._get_gradient_surface(to_rgb(grad[0]), to_rgb(grad[1]))
            self.surface.blit(grad_surf, (0, 0))
        else:
            bg = background if background is not None else self.video_config.background
            self.surface.fill(to_rgb(bg))

    def get_canvas(self, camera: Camera) -> Canvas:
        return Canvas(
            self.surface,
            camera,
            pygame_mod=self._pg,
            gfxdraw_mod=self._gfx,
            caches=self._caches,
            antialiasing=self.rendering_config.antialiasing,
            glow_enabled=self.rendering_config.glow,
            trails_enabled=self.rendering_config.trails,
            particles_enabled=self.rendering_config.particles,
        )

    def render_world(self, world: Any, camera: Camera, alpha: float = 1.0) -> None:
        canvas = self.get_canvas(camera)
        for entity in world.render_ordered():
            canvas.draw_entity(entity, alpha=alpha)

    def end_frame(self) -> None:
        pass

    def get_frame_rgb(self) -> bytes:
        """Return contiguous raw RGB24 bytes ready for FFmpeg stdin streaming."""
        return bytes(self._pg.image.tobytes(self.surface, "RGB"))

    def get_frame_rgba(self) -> bytes:
        """Return contiguous raw RGBA32 bytes."""
        return bytes(self._pg.image.tobytes(self.surface, "RGBA"))

    def save_png(self, path: Path, transparent: bool = False) -> None:
        """Save current frame to ``path`` cleanly."""
        _ = transparent
        self._pg.image.save(self.surface, str(path))

    def close(self) -> None:
        if not self._closed:
            self._caches.glows.clear()
            self._caches.fonts.clear()
            self._caches.sprites.clear()
            self._caches.gradients.clear()
            self._closed = True
