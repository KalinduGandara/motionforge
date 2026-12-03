"""Polygon Evolution — a ball bounces in a triangle; every bounce adds a side until it's a circle."""

from __future__ import annotations

import math

from motionforge import (
    NEON_PALETTE,
    BodyType,
    Circle,
    CollisionEvent,
    CollisionPhase,
    Color,
    Glow,
    ParticleBurst,
    ParticleEmitter,
    Polygon,
    RenderLayer,
    Scale,
    Scene,
    Shockwave,
    Sound,
    Text,
    Trail,
)


def regular_polygon(sides: int, radius: float) -> list[tuple[float, float]]:
    """Vertices of a regular polygon with an edge centred on angle 0 (local space)."""
    half = math.pi / sides
    return [
        (math.cos(half + i * 2 * half) * radius, math.sin(half + i * 2 * half) * radius)
        for i in range(sides)
    ]


class PolygonEvolution(Scene):
    name = "Polygon Evolution"

    def setup(self) -> None:
        self.radius = float(self.params.get("radius", 430.0))
        self.sides = int(self.params.get("start_sides", 3))
        self.max_sides = int(self.params.get("max_sides", 36))
        self.ball_radius = float(self.params.get("ball_radius", 22.0))

        self.notes = Scale.major("C3", octaves=5).notes
        self.done = False

        # Start with a flat bottom edge (edge centre pointing down = +Y).
        self.shape = self.world.add(
            Polygon(
                points=regular_polygon(self.sides, self.radius),
                rotation=math.pi / 2,
                color=Color.WHITE,
                thickness=8.0,
                body_type=BodyType.STATIC,
                restitution=1.0,
                tags={"shape"},
            )
        )

        self.ball = self.world.add(
            Circle(
                radius=self.ball_radius,
                position=(0.0, -40.0),
                velocity=(float(self.params.get("ball_vx", 380.0)), 0.0),
                color=NEON_PALETTE[0],
                restitution=1.0,
            )
        )
        self.ball.add_effect(Glow(radius=26.0, intensity=0.9))
        self.ball.add_effect(Trail(length=30, opacity=0.6, sample_every=2))

        self.fx = self.world.add(ParticleEmitter(layer=RenderLayer.PARTICLES))
        self.particles = ParticleBurst(max_particles=400, default_count=16)
        self.waves = Shockwave(start_radius=8.0, max_radius=120.0, duration=0.35)
        self.fx.add_effect(self.particles)
        self.fx.add_effect(self.waves)

        self.count = self.world.add(
            Text(str(self.sides), position=(0.0, -640.0), font_size=130, color="#FFFFFF")
        )
        self.label = self.world.add(
            Text(self._name(self.sides), position=(0.0, -545.0), font_size=40, color="#9AA6D8")
        )
        self.events.subscribe(CollisionEvent, self.on_collision)

    @staticmethod
    def _name(sides: int) -> str:
        names = {
            3: "TRIANGLE",
            4: "SQUARE",
            5: "PENTAGON",
            6: "HEXAGON",
            7: "HEPTAGON",
            8: "OCTAGON",
            9: "NONAGON",
            10: "DECAGON",
            12: "DODECAGON",
        }
        return names.get(sides, f"{sides}-GON")

    def on_collision(self, event: CollisionEvent) -> None:
        if event.phase != CollisionPhase.BEGIN or self.done:
            return
        if not (event.involves(self.ball) and event.involves(self.shape)):
            return

        color = NEON_PALETTE[self.sides % len(NEON_PALETTE)]
        self.particles.emit(event.position, count=16, color=color, rng=self.rng)
        self.waves.trigger(event.position, color=color)
        pan = self.audio.pan_from_x(event.position[0], self.config.video.width * 0.5)
        note = self.notes[min(len(self.notes) - 1, self.sides - 3)]
        self.audio.play(Sound.bell(note=note, duration=0.6), at=event.time, volume=0.55, pan=pan)

        self.sides += 1
        # Orient the new polygon so an edge is centred on the ball's direction. Then the
        # nearest wall to the ball is that edge, and one radial clamp keeps the ball inside.
        bx, by = self.ball.position
        angle = math.atan2(by, bx)
        self.shape.points = regular_polygon(self.sides, self.radius)
        self.shape.rotation = angle
        apothem = self.radius * math.cos(math.pi / self.sides)
        limit = apothem - self.ball_radius - 6.0
        dist = math.hypot(bx, by)
        if dist > limit:
            self.ball.position = (bx / dist * limit, by / dist * limit)

        self.ball.color = color
        self.count.text = str(self.sides)
        self.label.text = self._name(self.sides)

        if self.sides >= self.max_sides:
            self.done = True
            self.count.text = "∞"
            self.label.text = "CIRCLE"
            self.camera.shake(intensity=9.0, duration=0.35)
            for i, n in enumerate(("C4", "E4", "G4", "C5")):
                self.audio.play(
                    Sound.bell(note=n, duration=1.6),
                    at=event.time + i * 0.08,
                    volume=0.5,
                    force=True,
                )
