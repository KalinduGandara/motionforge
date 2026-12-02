"""High-level world-space drawing Canvas backed by Pygame CE surfaces."""

from __future__ import annotations

import math
from collections import OrderedDict
from pathlib import Path
from typing import Any

import numpy as np

from motionforge.physics.geometry import rectangle_world_vertices, transform_points
from motionforge.rendering.camera import Camera
from motionforge.rendering.colors import ColorInput, parse_color, to_rgb
from motionforge.scene.entity import Entity, ShapeKind


class _SurfaceCaches:
    """Bounded caches for glow buffers, fonts, gradients, and sprites."""

    def __init__(self, max_glows: int = 256) -> None:
        self.max_glows = max_glows
        self.glows: OrderedDict[tuple[Any, ...], Any] = OrderedDict()
        self.fonts: dict[tuple[str | None, int], Any] = {}
        self.sprites: dict[str, Any] = {}
        self.gradients: dict[tuple[int, int, tuple[int, int, int], tuple[int, int, int]], Any] = {}

    def get_glow(self, key: tuple[Any, ...]) -> Any | None:
        surf = self.glows.get(key)
        if surf is not None:
            self.glows.move_to_end(key)
        return surf

    def put_glow(self, key: tuple[Any, ...], surf: Any) -> None:
        self.glows[key] = surf
        self.glows.move_to_end(key)
        while len(self.glows) > self.max_glows:
            self.glows.popitem(last=False)


class Canvas:
    """World-space drawing context passed to effects and ``scene.draw(canvas)``."""

    def __init__(
        self,
        surface: Any,
        camera: Camera,
        *,
        pygame_mod: Any,
        gfxdraw_mod: Any,
        caches: _SurfaceCaches,
        antialiasing: bool = True,
        glow_enabled: bool = True,
        trails_enabled: bool = True,
        particles_enabled: bool = True,
    ) -> None:
        self.surface = surface
        self.camera = camera
        self._pg = pygame_mod
        self._gfx = gfxdraw_mod
        self._caches = caches
        self.antialiasing = antialiasing
        self.glow_enabled = glow_enabled
        self.trails_enabled = trails_enabled
        self.particles_enabled = particles_enabled

    def draw_circle(
        self,
        position: tuple[float, float],
        radius: float,
        *,
        color: ColorInput = "#FFFFFF",
        fill: bool = True,
        outline_color: ColorInput | None = None,
        outline_width: float = 0.0,
        opacity: float = 1.0,
    ) -> None:
        sx, sy = self.camera.world_to_screen(position[0], position[1])
        r = self.camera.scale_length(radius)
        if r < 0.5:
            return
        ix, iy, ir = round(sx), round(sy), max(1, round(r))
        rgba = parse_color(color, opacity)
        if rgba[3] <= 0:
            return

        if fill:
            if self.antialiasing and ir >= 2:
                self._gfx.filled_circle(self.surface, ix, iy, ir, rgba)
                self._gfx.aacircle(self.surface, ix, iy, ir, rgba)
            else:
                self._gfx.filled_circle(self.surface, ix, iy, ir, rgba)
        else:
            thick = max(1.0, outline_width if outline_width > 0 else 2.0)
            self.draw_ring(position, radius, thickness=thick, color=color, opacity=opacity)

        if fill and outline_color is not None and outline_width > 0.0:
            self.draw_ring(
                position,
                radius,
                thickness=outline_width,
                color=outline_color,
                opacity=opacity,
            )

    def draw_ring(
        self,
        position: tuple[float, float],
        radius: float,
        *,
        thickness: float = 4.0,
        color: ColorInput = "#FFFFFF",
        opacity: float = 1.0,
        rotation: float = 0.0,
        gap_angle: float = 0.0,
    ) -> None:
        """Draw a crisp anti-aliased ring or rotating ring with a gap using a polygon strip."""
        sx, sy = self.camera.world_to_screen(position[0], position[1])
        r = self.camera.scale_length(radius)
        t = max(1.0, self.camera.scale_length(thickness))
        rgba = parse_color(color, opacity)
        if rgba[3] <= 0 or r < 1.0:
            return

        if gap_angle <= 1e-4:
            start_a = 0.0
            span = math.tau
            closed = True
        else:
            gap = min(math.tau - 0.02, max(0.0, float(gap_angle)))
            start_a = rotation + gap * 0.5
            span = math.tau - gap
            closed = False

        self._draw_arc_strip(sx, sy, r, t, start_a, span, rgba, closed=closed)

    def draw_arc(
        self,
        position: tuple[float, float],
        radius: float,
        start_angle: float,
        end_angle: float,
        *,
        thickness: float = 4.0,
        color: ColorInput = "#FFFFFF",
        opacity: float = 1.0,
    ) -> None:
        sx, sy = self.camera.world_to_screen(position[0], position[1])
        r = self.camera.scale_length(radius)
        t = max(1.0, self.camera.scale_length(thickness))
        rgba = parse_color(color, opacity)
        if rgba[3] <= 0 or r < 1.0:
            return
        span = end_angle - start_angle
        if abs(span) < 1e-4:
            return
        self._draw_arc_strip(
            sx, sy, r, t, start_angle, span, rgba, closed=abs(span) >= math.tau - 1e-3
        )

    def _draw_arc_strip(
        self,
        cx: float,
        cy: float,
        radius: float,
        thickness: float,
        start_angle: float,
        span: float,
        rgba: tuple[int, int, int, int],
        *,
        closed: bool,
    ) -> None:
        half_t = thickness * 0.5
        r_outer = radius + half_t
        r_inner = max(0.5, radius - half_t)

        # Segment count scales smoothly with pixel radius for crisp curvature.
        segments = max(24, min(180, int(radius * abs(span) * 0.14)))

        if closed:
            # Draw as two half-strips so gfxdraw.filled_polygon never self-intersects.
            half_span = span * 0.5
            self._draw_open_arc_poly(
                cx, cy, r_inner, r_outer, start_angle, half_span, segments // 2, rgba
            )
            self._draw_open_arc_poly(
                cx, cy, r_inner, r_outer, start_angle + half_span, half_span, segments // 2, rgba
            )
        else:
            self._draw_open_arc_poly(cx, cy, r_inner, r_outer, start_angle, span, segments, rgba)
            # Rounded end caps at gap edges
            cap_r = max(1, round(half_t))
            for end_a in (start_angle, start_angle + span):
                ex = round(cx + math.cos(end_a) * radius)
                ey = round(cy + math.sin(end_a) * radius)
                self._gfx.filled_circle(self.surface, ex, ey, cap_r, rgba)
                if self.antialiasing and cap_r >= 2:
                    self._gfx.aacircle(self.surface, ex, ey, cap_r, rgba)

    def _draw_open_arc_poly(
        self,
        cx: float,
        cy: float,
        r_inner: float,
        r_outer: float,
        start_angle: float,
        span: float,
        segments: int,
        rgba: tuple[int, int, int, int],
    ) -> None:
        angles = np.linspace(start_angle, start_angle + span, segments + 1)
        cos_a = np.cos(angles)
        sin_a = np.sin(angles)

        outer_x = cx + cos_a * r_outer
        outer_y = cy + sin_a * r_outer
        inner_x = cx + cos_a[::-1] * r_inner
        inner_y = cy + sin_a[::-1] * r_inner

        pts: list[tuple[int, int]] = [
            (round(float(x)), round(float(y))) for x, y in zip(outer_x, outer_y, strict=True)
        ]
        pts.extend(
            (round(float(x)), round(float(y))) for x, y in zip(inner_x, inner_y, strict=True)
        )
        self._gfx.filled_polygon(self.surface, pts, rgba)
        if self.antialiasing:
            self._gfx.aapolygon(self.surface, pts, rgba)

    def draw_line(
        self,
        start: tuple[float, float],
        end: tuple[float, float],
        *,
        color: ColorInput = "#FFFFFF",
        thickness: float = 2.0,
        opacity: float = 1.0,
    ) -> None:
        x0, y0 = self.camera.world_to_screen(start[0], start[1])
        x1, y1 = self.camera.world_to_screen(end[0], end[1])
        rgba = parse_color(color, opacity)
        if rgba[3] <= 0:
            return
        w = max(1.0, self.camera.scale_length(thickness))

        if w <= 1.5 and self.antialiasing and rgba[3] == 255:
            self._pg.draw.aaline(self.surface, rgba[:3], (x0, y0), (x1, y1))
            return

        dx = x1 - x0
        dy = y1 - y0
        length = math.hypot(dx, dy)
        if length < 0.5:
            self._gfx.filled_circle(
                self.surface, round(x0), round(y0), max(1, round(w * 0.5)), rgba
            )
            return
        nx = -dy / length * (w * 0.5)
        ny = dx / length * (w * 0.5)
        poly = [
            (round(x0 + nx), round(y0 + ny)),
            (round(x1 + nx), round(y1 + ny)),
            (round(x1 - nx), round(y1 - ny)),
            (round(x0 - nx), round(y0 - ny)),
        ]
        self._gfx.filled_polygon(self.surface, poly, rgba)
        if self.antialiasing:
            self._gfx.aapolygon(self.surface, poly, rgba)

    def draw_polyline(
        self,
        points: list[tuple[float, float]],
        *,
        color: ColorInput = "#FFFFFF",
        thickness: float = 2.0,
        opacity: float = 1.0,
        closed: bool = False,
    ) -> None:
        if len(points) < 2:
            return
        for i in range(len(points) - 1):
            self.draw_line(
                points[i], points[i + 1], color=color, thickness=thickness, opacity=opacity
            )
        if closed:
            self.draw_line(points[-1], points[0], color=color, thickness=thickness, opacity=opacity)

    def draw_polygon(
        self,
        points: list[tuple[float, float]],
        *,
        color: ColorInput = "#FFFFFF",
        fill: bool = True,
        thickness: float = 3.0,
        outline_color: ColorInput | None = None,
        outline_width: float = 0.0,
        opacity: float = 1.0,
    ) -> None:
        if len(points) < 3:
            return
        screen_pts = [
            (round(sx), round(sy))
            for sx, sy in (self.camera.world_to_screen(x, y) for x, y in points)
        ]
        rgba = parse_color(color, opacity)
        if rgba[3] <= 0:
            return
        if fill:
            self._gfx.filled_polygon(self.surface, screen_pts, rgba)
            if self.antialiasing:
                self._gfx.aapolygon(self.surface, screen_pts, rgba)
            if outline_color is not None and outline_width > 0.0:
                self.draw_polyline(
                    points,
                    color=outline_color,
                    thickness=outline_width,
                    opacity=opacity,
                    closed=True,
                )
        else:
            self.draw_polyline(
                points, color=color, thickness=thickness, opacity=opacity, closed=True
            )

    def draw_rect(
        self,
        position: tuple[float, float],
        width: float,
        height: float,
        *,
        rotation: float = 0.0,
        color: ColorInput = "#FFFFFF",
        fill: bool = True,
        outline_color: ColorInput | None = None,
        outline_width: float = 0.0,
        opacity: float = 1.0,
    ) -> None:
        verts = rectangle_world_vertices(position, width, height, rotation)
        self.draw_polygon(
            verts,
            color=color,
            fill=fill,
            thickness=max(2.0, outline_width),
            outline_color=outline_color,
            outline_width=outline_width,
            opacity=opacity,
        )

    def draw_text(
        self,
        text: str,
        position: tuple[float, float],
        *,
        font_size: int = 36,
        font_name: str | None = None,
        color: ColorInput = "#FFFFFF",
        align: str = "center",
        opacity: float = 1.0,
    ) -> None:
        if not text:
            return
        px_size = max(8, round(self.camera.scale_length(font_size)))
        font_key = (font_name, px_size)
        font = self._caches.fonts.get(font_key)
        if font is None:
            if font_name and Path(font_name).is_file():
                font = self._pg.font.Font(font_name, px_size)
            else:
                font = self._pg.font.SysFont(
                    font_name or "arial,dejavusans,sans", px_size, bold=True
                )
            self._caches.fonts[font_key] = font

        rgba = parse_color(color, opacity)
        if rgba[3] <= 0:
            return
        rendered = font.render(text, self.antialiasing, rgba[:3])
        if rgba[3] < 255:
            rendered.set_alpha(rgba[3])

        sx, sy = self.camera.world_to_screen(position[0], position[1])
        rect = rendered.get_rect()
        if align == "left":
            rect.midleft = (round(sx), round(sy))
        elif align == "right":
            rect.midright = (round(sx), round(sy))
        else:
            rect.center = (round(sx), round(sy))
        self.surface.blit(rendered, rect)

    def draw_sprite(
        self,
        image_path: str,
        position: tuple[float, float],
        *,
        scale: float = 1.0,
        rotation: float = 0.0,
        opacity: float = 1.0,
    ) -> None:
        img = self._caches.sprites.get(image_path)
        if img is None:
            img = self._pg.image.load(image_path).convert_alpha()
            self._caches.sprites[image_path] = img

        eff_scale = scale * self.camera.effective_scale
        surf = img
        if abs(eff_scale - 1.0) > 1e-3 or abs(rotation) > 1e-3:
            deg = -math.degrees(rotation)
            surf = self._pg.transform.rotozoom(img, deg, eff_scale)
        if opacity < 1.0:
            surf = surf.copy()
            surf.set_alpha(max(0, min(255, round(opacity * 255))))

        sx, sy = self.camera.world_to_screen(position[0], position[1])
        rect = surf.get_rect(center=(round(sx), round(sy)))
        self.surface.blit(surf, rect)

    def draw_glow_circle(
        self,
        position: tuple[float, float],
        radius: float,
        color: ColorInput,
        *,
        glow_radius: float = 24.0,
        intensity: float = 0.75,
        layers: int = 3,
    ) -> None:
        """Blit a cached vectorized radial soft glow surface with additive blending."""
        if not self.glow_enabled or intensity <= 0.0:
            return
        sx, sy = self.camera.world_to_screen(position[0], position[1])
        r_px = max(2, round(self.camera.scale_length(radius)))
        g_px = max(4, round(self.camera.scale_length(glow_radius)))
        rgb = to_rgb(color)

        # Quantize radius to nearest 2 px so growing balls reuse cache smoothly.
        q_r = (r_px // 2) * 2
        q_g = (g_px // 2) * 2
        q_int = round(intensity, 2)
        key = ("circle", q_r, q_g, rgb, q_int, layers)

        glow_surf = self._caches.get_glow(key)
        if glow_surf is None:
            glow_surf = self._build_radial_glow_surface(q_r, q_g, rgb, q_int, layers)
            self._caches.put_glow(key, glow_surf)

        half = glow_surf.get_width() // 2
        self.surface.blit(
            glow_surf,
            (round(sx) - half, round(sy) - half),
            special_flags=self._pg.BLEND_RGB_ADD,
        )

    def _build_radial_glow_surface(
        self,
        core_r: int,
        glow_r: int,
        rgb: tuple[int, int, int],
        intensity: float,
        layers: int,
    ) -> Any:
        total_r = max(4, core_r + glow_r)
        # Render glow at half resolution for fast generation and soft natural blur.
        scale_down = 2 if total_r >= 32 else 1
        small_r = max(4, total_r // scale_down)
        size = small_r * 2 + 1
        coords = np.arange(size, dtype=np.float32) - small_r
        yy, xx = np.meshgrid(coords, coords, indexing="ij")
        dist = np.sqrt(xx * xx + yy * yy)

        core_s = core_r / scale_down
        glow_s = max(1.0, glow_r / scale_down)
        norm = np.clip((dist - core_s * 0.7) / (glow_s + core_s * 0.3), 0.0, 1.0)

        # Multi-layer smooth exponential + cosine falloff
        falloff = np.zeros_like(norm)
        for idx in range(layers):
            power = 1.6 + idx * 1.1
            weight = 1.0 / (idx + 1)
            falloff += weight * ((1.0 - norm) ** power)
        falloff = np.clip(falloff / max(1e-5, float(falloff.max())) * intensity * 0.85, 0.0, 1.0)

        arr = np.zeros((size, size, 3), dtype=np.uint8)
        arr[:, :, 0] = np.clip(falloff * rgb[0], 0, 255).astype(np.uint8)
        arr[:, :, 1] = np.clip(falloff * rgb[1], 0, 255).astype(np.uint8)
        arr[:, :, 2] = np.clip(falloff * rgb[2], 0, 255).astype(np.uint8)

        surf = self._pg.image.frombuffer(arr.tobytes(), (size, size), "RGB")
        if scale_down > 1:
            full_size = total_r * 2 + 1
            surf = self._pg.transform.smoothscale(surf, (full_size, full_size))
        return surf

    def draw_glow_ring(
        self,
        position: tuple[float, float],
        radius: float,
        thickness: float,
        color: ColorInput,
        *,
        glow_radius: float = 16.0,
        intensity: float = 0.5,
        rotation: float = 0.0,
        gap_angle: float = 0.0,
    ) -> None:
        """Render soft layered glow behind a ring without full-frame blur."""
        if not self.glow_enabled or intensity <= 0.0:
            return
        for step in (2.6, 1.8, 1.2):
            self.draw_ring(
                position,
                radius,
                thickness=thickness + glow_radius * step * 0.35,
                color=color,
                opacity=min(0.32, intensity * 0.16 / (step * 0.5)),
                rotation=rotation,
                gap_angle=gap_angle,
            )

    def draw_entity(self, entity: Entity, alpha: float = 1.0) -> None:
        """Draw a single entity and its attached pre/post visual effects."""
        if not entity.visible or entity.opacity <= 0.0:
            return

        for eff in entity.effects:
            pre = getattr(eff, "render_pre", None)
            if callable(pre):
                pre(self, entity, alpha)

        pos = entity.interpolated_position(alpha)
        rot = entity.interpolated_rotation(alpha)
        s = entity.scale

        if entity.shape == ShapeKind.CIRCLE:
            self.draw_circle(
                pos,
                entity.radius * s,
                color=entity.color,
                fill=entity.fill,
                outline_color=entity.outline_color,
                outline_width=entity.outline_width,
                opacity=entity.opacity,
            )
        elif entity.shape == ShapeKind.RING:
            self.draw_ring(
                pos,
                entity.radius * s,
                thickness=entity.thickness * s,
                color=entity.color,
                opacity=entity.opacity,
                rotation=rot,
                gap_angle=entity.gap_angle,
            )
        elif entity.shape == ShapeKind.ARC:
            self.draw_arc(
                pos,
                entity.radius * s,
                entity.start_angle + rot,
                entity.end_angle + rot,
                thickness=entity.thickness * s,
                color=entity.color,
                opacity=entity.opacity,
            )
        elif entity.shape == ShapeKind.RECTANGLE:
            self.draw_rect(
                pos,
                entity.width * s,
                entity.height * s,
                rotation=rot,
                color=entity.color,
                fill=entity.fill,
                outline_color=entity.outline_color,
                outline_width=entity.outline_width,
                opacity=entity.opacity,
            )
        elif entity.shape == ShapeKind.POLYGON and entity.points:
            scaled = [(px * s, py * s) for px, py in entity.points]
            world_pts = transform_points(scaled, pos, rot)
            self.draw_polygon(
                world_pts,
                color=entity.color,
                fill=entity.fill,
                thickness=entity.thickness,
                outline_color=entity.outline_color,
                outline_width=entity.outline_width,
                opacity=entity.opacity,
            )
        elif entity.shape == ShapeKind.LINE:
            self.draw_line(
                entity.start,
                entity.end,
                color=entity.color,
                thickness=entity.thickness,
                opacity=entity.opacity,
            )
        elif entity.shape == ShapeKind.TEXT:
            self.draw_text(
                entity.text,
                pos,
                font_size=round(entity.font_size * s),
                font_name=entity.font_name,
                color=entity.color,
                align=entity.align,
                opacity=entity.opacity,
            )
        elif entity.shape == ShapeKind.SPRITE and entity.image_path:
            self.draw_sprite(
                entity.image_path,
                pos,
                scale=s,
                rotation=rot,
                opacity=entity.opacity,
            )
        elif entity.shape == ShapeKind.CUSTOM and entity.custom_draw is not None:
            entity.custom_draw(self, entity)

        for eff in entity.effects:
            post = getattr(eff, "render_post", None)
            if callable(post):
                post(self, entity, alpha)

    def draw_safe_area_overlay(self) -> None:
        """Preview-only vertical 9:16 safe-zone guide (Reels/TikTok/Shorts)."""
        w, h = self.surface.get_size()
        top_margin = int(h * 0.13)
        bottom_margin = int(h * 0.20)
        right_margin = int(w * 0.12)
        rect = self._pg.Rect(24, top_margin, w - 24 - right_margin, h - top_margin - bottom_margin)
        self._pg.draw.rect(self.surface, (255, 220, 80), rect, width=1)

    def draw_debug_collider(self, entity: Entity) -> None:
        """Preview-only wireframe collider visualization."""
        col = (80, 255, 120)
        if entity.shape == ShapeKind.CIRCLE:
            self.draw_ring(entity.position, entity.radius, thickness=1.5, color=col, opacity=0.7)
        elif entity.shape == ShapeKind.RING:
            self.draw_ring(
                entity.position,
                entity.radius,
                thickness=max(1.5, entity.thickness),
                color=col,
                opacity=0.6,
                rotation=entity.rotation,
                gap_angle=entity.gap_angle,
            )
        elif entity.shape == ShapeKind.RECTANGLE:
            self.draw_rect(
                entity.position,
                entity.width,
                entity.height,
                rotation=entity.rotation,
                color=col,
                fill=False,
                outline_width=1.5,
                opacity=0.7,
            )
        elif entity.shape == ShapeKind.LINE:
            self.draw_line(entity.start, entity.end, color=col, thickness=2.0, opacity=0.7)
