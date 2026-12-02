"""Interactive real-time Pygame preview runner with fixed-timestep simulation and debug overlays."""

from __future__ import annotations

import os
import time
from typing import Any

from motionforge.core.config import Config
from motionforge.extensions.registry import ExtensionRegistry
from motionforge.runtime.engine import SimulationEngine, register_builtins
from motionforge.scene.loader import LoadedScene


class PreviewRunner:
    """Runs a MotionForge scene interactively in a Pygame window with preview audio."""

    _SPEED_STEPS: tuple[float, ...] = (0.25, 0.5, 1.0, 1.5, 2.0)

    def __init__(
        self,
        loaded_scene: LoadedScene,
        config: Config,
        *,
        max_window_height: int = 900,
        reg: ExtensionRegistry | None = None,
    ) -> None:
        self.loaded_scene = loaded_scene
        self.config = config
        self.config.validate()
        self.max_window_height = max_window_height
        self.registry = register_builtins(reg)

    def _compute_window_size(self) -> tuple[int, int]:
        w, h = self.config.video.width, self.config.video.height
        if h > self.max_window_height:
            scale = self.max_window_height / float(h)
            return (max(240, round(w * scale)), self.max_window_height)
        return (w, h)

    def run(self) -> None:
        os.environ.setdefault("PYGAME_HIDE_SUPPORT_PROMPT", "1")
        import pygame

        pygame.init()
        win_w, win_h = self._compute_window_size()
        screen = pygame.display.set_mode((win_w, win_h))

        scene_dir = self.loaded_scene.source_path.parent if self.loaded_scene.source_path else None
        renderer_factory = self.registry.get_renderer(self.config.rendering.backend)
        renderer: Any = renderer_factory(self.config.video, self.config.rendering, headless=False)

        def _create_engine() -> SimulationEngine:
            eng = SimulationEngine(
                self.loaded_scene.scene_cls,
                self.config,
                scene_dir=scene_dir,
                enable_preview_audio=True,
                reg=self.registry,
            )
            eng.initialize()
            return eng

        engine = _create_engine()
        pygame.display.set_caption(f"MotionForge Preview — {engine.scene.scene_name}")

        paused = False
        show_debug = False
        show_safe_area = False
        speed_idx = self._SPEED_STEPS.index(1.0)
        accumulator = 0.0
        last_wall = time.perf_counter()
        fps_clock = pygame.time.Clock()
        hud_font = pygame.font.SysFont("consolas,dejavusansmono,monospace", 15)

        running = True
        try:
            while running:
                now = time.perf_counter()
                wall_dt = min(0.1, max(0.0, now - last_wall))
                last_wall = now

                for event in pygame.event.get():
                    if event.type == pygame.QUIT:
                        running = False
                    elif event.type == pygame.KEYDOWN:
                        if event.key in (pygame.K_ESCAPE, pygame.K_q):
                            running = False
                        elif event.key == pygame.K_SPACE:
                            paused = not paused
                        elif event.key == pygame.K_r:
                            engine.teardown()
                            engine = _create_engine()
                            accumulator = 0.0
                        elif event.key == pygame.K_d:
                            show_debug = not show_debug
                        elif event.key == pygame.K_g:
                            show_safe_area = not show_safe_area
                        elif event.key == pygame.K_LEFTBRACKET:
                            speed_idx = max(0, speed_idx - 1)
                        elif event.key == pygame.K_RIGHTBRACKET:
                            speed_idx = min(len(self._SPEED_STEPS) - 1, speed_idx + 1)
                        elif event.key in (pygame.K_PERIOD, pygame.K_RIGHT) and paused:
                            # Step one video frame worth of fixed simulation ticks
                            ticks_per_frame = max(
                                1, round(engine.clock.tick_rate / engine.clock.fps)
                            )
                            for _ in range(ticks_per_frame):
                                if not engine.scene.is_finished:
                                    engine.step_tick()
                        elif (
                            event.key == pygame.K_COMMA and paused and not engine.scene.is_finished
                        ):
                            # Step a single simulation tick
                            engine.step_tick()

                speed = self._SPEED_STEPS[speed_idx]
                if (
                    not paused
                    and not engine.scene.is_finished
                    and engine.clock.time < self.config.video.duration
                ):
                    accumulator += wall_dt * speed
                    fixed_dt = engine.clock.dt
                    max_steps = 16
                    steps = 0
                    while accumulator >= fixed_dt and steps < max_steps:
                        engine.step_tick()
                        accumulator -= fixed_dt
                        steps += 1
                        if (
                            engine.scene.is_finished
                            or engine.clock.time >= self.config.video.duration
                        ):
                            break

                engine.render_frame(renderer, alpha=1.0)

                # Preview-only overlays (never present in offline exported video)
                if show_safe_area or show_debug:
                    canvas = renderer.get_canvas(engine.camera)
                    if show_safe_area:
                        canvas.draw_safe_area_overlay()
                    if show_debug:
                        for ent in engine.world.entities():
                            canvas.draw_debug_collider(ent)

                if (win_w, win_h) != (self.config.video.width, self.config.video.height):
                    scaled = pygame.transform.smoothscale(renderer.surface, (win_w, win_h))
                    screen.blit(scaled, (0, 0))
                else:
                    screen.blit(renderer.surface, (0, 0))

                if show_debug:
                    lines = [
                        f"Scene: {engine.scene.scene_name}  ({'PAUSED' if paused else f'{speed:.2f}x'})",
                        f"Sim t: {engine.clock.time:.3f}s / {self.config.video.duration:.1f}s  (tick {engine.clock.tick})",
                        f"Entities: {len(engine.world)}  Collisions: {engine.collision_count}  Audio: {engine.audio_engine.scheduler.event_count}",
                        f"Preview FPS: {fps_clock.get_fps():.1f}   [Space]Pause [R]Restart [./,]Step [D]Debug [G]Safe",
                    ]
                    y_off = 10
                    for line in lines:
                        surf = hud_font.render(line, True, (220, 255, 220))
                        bg_rect = surf.get_rect(topleft=(10, y_off)).inflate(8, 4)
                        pygame.draw.rect(screen, (10, 12, 20), bg_rect)
                        screen.blit(surf, (10, y_off))
                        y_off += 22

                pygame.display.flip()
                fps_clock.tick(self.config.video.fps)
        finally:
            engine.teardown()
            renderer.close()
            pygame.quit()
