"""Example 5: Mirror Reflections — custom analytical reflections without rigid-body physics."""

from __future__ import annotations

import math
from collections import deque

from motionforge import (
    NEON_PALETTE,
    BodyType,
    Canvas,
    Circle,
    Glow,
    Ring,
    Scale,
    Scene,
    Sound,
    Text,
)


class MirrorReflections(Scene):
    name = "Mirror Reflections"

    def setup(self) -> None:
        self.mirror_radius = float(self.params.get("mirror_radius", 435.0))
        beam_count = int(self.params.get("beam_count", 4))
        speed = float(self.params.get("speed", 560.0))
        self.max_segments = int(self.params.get("max_segments", 600))

        self.scale_notes = Scale.pentatonic("D4", octaves=2).notes
        self.reflection_count = 0

        # Pure visual outer mirror boundary (no rigid-body physics required)
        self.mirror = self.world.add(
            Ring(
                radius=self.mirror_radius,
                thickness=5.0,
                color="#E0E8FF",
                body_type=BodyType.NONE,
            )
        )
        self.mirror.add_effect(Glow(radius=16.0, intensity=0.45, color="#7AA2FF"))

        self.orbs = []
        self.chords: deque[tuple[tuple[float, float], tuple[float, float], str]] = deque(
            maxlen=self.max_segments
        )

        # Initialize symmetric light orbs with slightly offset reflection angles
        for i in range(beam_count):
            base_angle = (i / max(1, beam_count)) * math.tau
            launch_angle = base_angle + 1.18 + i * 0.045
            sx = math.cos(base_angle) * (self.mirror_radius * 0.45)
            sy = math.sin(base_angle) * (self.mirror_radius * 0.45)
            vx = math.cos(launch_angle) * speed
            vy = math.sin(launch_angle) * speed
            col = NEON_PALETTE[i % len(NEON_PALETTE)]

            orb = self.world.add(
                Circle(
                    radius=10.0,
                    position=(sx, sy),
                    velocity=(vx, vy),
                    color=col,
                    body_type=BodyType.NONE,
                    metadata={"last_bounce": (sx, sy)},
                )
            )
            orb.add_effect(Glow(radius=22.0, intensity=0.95, color=col))
            self.orbs.append(orb)

        self.hud = self.world.add(
            Text("REFLECTIONS: 0", position=(0.0, -610.0), font_size=40, color="#DCE6FF")
        )

    def update(self, dt: float) -> None:
        r_limit = self.mirror_radius - 6.0

        for idx, orb in enumerate(self.orbs):
            px, py = orb.position
            vx, vy = orb.velocity
            nx = px + vx * dt
            ny = py + vy * dt
            dist = math.hypot(nx, ny)

            if dist >= r_limit and dist > 1e-6:
                # Clamp impact point onto the circular mirror and reflect analytically
                ux, uy = nx / dist, ny / dist
                hx, hy = ux * r_limit, uy * r_limit
                # Inward normal = (-ux, -uy)
                dot = vx * (-ux) + vy * (-uy)
                rvx = vx - 2.0 * dot * (-ux)
                rvy = vy - 2.0 * dot * (-uy)

                # Slight deterministic angular precession creates hypnotic evolving caustics
                precess = 0.025 * (1 if idx % 2 == 0 else -1)
                c, s = math.cos(precess), math.sin(precess)
                rvx, rvy = rvx * c - rvy * s, rvx * s + rvy * c

                last_pt = orb.metadata["last_bounce"]
                self.chords.append((last_pt, (hx, hy), str(orb.color)))
                orb.metadata["last_bounce"] = (hx, hy)

                orb.position = (hx, hy)
                orb.velocity = (rvx, rvy)

                self.reflection_count += 1
                self.hud.text = f"REFLECTIONS: {self.reflection_count}"

                note = self.scale_notes[self.reflection_count % len(self.scale_notes)]
                pan = self.audio.pan_from_x(hx, self.config.video.width * 0.5)
                self.audio.play(
                    Sound.glass(note=note, duration=0.35),
                    at=self.clock.time,
                    volume=0.45,
                    pan=pan,
                    entity_id=orb.id,
                )
            else:
                orb.position = (nx, ny)

    def draw(self, canvas: Canvas) -> None:
        # Render persistent luminous reflection chords + active live rays
        total = len(self.chords)
        for i, (p0, p1, col) in enumerate(self.chords):
            age_frac = (i + 1) / max(1, total)
            opacity = 0.12 + 0.52 * (age_frac**1.3)
            canvas.draw_line(p0, p1, color=col, thickness=2.2, opacity=opacity)

        for orb in self.orbs:
            start_pt = orb.metadata["last_bounce"]
            canvas.draw_line(start_pt, orb.position, color=orb.color, thickness=3.0, opacity=0.92)
