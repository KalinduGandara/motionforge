"""Doubling Bar — a spinning bar inside a ring splits every ball it hits until the ring is full."""

from __future__ import annotations

import math

from motionforge import (
    NEON_PALETTE,
    BodyType,
    Circle,
    CollisionEvent,
    CollisionPhase,
    Color,
    Entity,
    Flash,
    Glow,
    ParticleBurst,
    ParticleEmitter,
    Rectangle,
    RenderLayer,
    Ring,
    Scale,
    Scene,
    Shockwave,
    Sound,
    Text,
)


class DoublingBar(Scene):
    name = "Doubling Bar"

    def setup(self) -> None:
        self.ring_radius = float(self.params.get("ring_radius", 430.0))
        self.ball_radius = float(self.params.get("ball_radius", 22.0))
        self.max_balls = int(self.params.get("max_balls", 250))
        self.split_cooldown = float(self.params.get("split_cooldown", 0.3))
        self.split_speed = float(self.params.get("split_speed", 520.0))
        bar_gap = float(self.params.get("bar_gap", 140.0))
        bar_speed = float(self.params.get("bar_speed", 2.0))

        self.notes = Scale.pentatonic("C4", octaves=3).notes
        self.balls: list[Entity] = []
        self.last_split: dict[str, float] = {}
        self.filled = False

        self.ring = self.world.add(
            Ring(radius=self.ring_radius, thickness=8.0, color=Color.WHITE, restitution=1.0)
        )
        self.ring.add_effect(Glow(radius=18.0, intensity=0.5))
        self.ring_flash = Flash(duration=0.5, color=NEON_PALETTE[0], intensity=0.8)
        self.ring.add_effect(self.ring_flash)

        # Bar a little shorter than the diameter, spinning about the ring centre.
        self.bar = self.world.add(
            Rectangle(
                width=self.ring_radius * 2.0 - bar_gap,
                height=16.0,
                position=(0.0, 0.0),
                angular_velocity=bar_speed,
                color="#FFFFFF",
                body_type=BodyType.KINEMATIC,
                restitution=1.0,
                friction=0.0,
                tags={"bar"},
            )
        )
        self.bar_flash = Flash(duration=0.1, color=NEON_PALETTE[0], intensity=0.8)
        self.bar.add_effect(self.bar_flash)

        self.fx = self.world.add(ParticleEmitter(layer=RenderLayer.PARTICLES))
        self.particles = ParticleBurst(max_particles=900, default_count=12)
        self.waves = Shockwave(start_radius=6.0, max_radius=90.0, duration=0.3, max_active=24)
        self.fx.add_effect(self.particles)
        self.fx.add_effect(self.waves)

        self._spawn_ball((0.0, -260.0), (310.0, -180.0), generation=0)

        self.counter = self.world.add(
            Text("1", position=(0.0, -640.0), font_size=120, color="#FFFFFF")
        )
        self.caption = self.world.add(
            Text("BALLS", position=(0.0, -555.0), font_size=36, color="#9AA6D8")
        )

        self.events.subscribe(CollisionEvent, self.on_collision)

    def _spawn_ball(
        self,
        position: tuple[float, float],
        velocity: tuple[float, float],
        *,
        generation: int,
    ) -> Entity:
        color = NEON_PALETTE[generation % len(NEON_PALETTE)]
        ball = self.world.add(
            Circle(
                radius=self.ball_radius,
                position=position,
                velocity=velocity,
                color=color,
                restitution=0.96,
                gravity_scale=1.0,
                tags={"ball"},
            )
        )
        ball.add_effect(Glow(radius=16.0, intensity=0.7, color=color))
        ball.add_effect(Flash(duration=0.15, color=Color.WHITE, intensity=0.9))
        ball.metadata["generation"] = generation
        self.balls.append(ball)
        self.last_split[ball.id] = self.clock.time
        return ball

    def on_collision(self, event: CollisionEvent) -> None:
        if event.phase != CollisionPhase.BEGIN or self.filled:
            return
        a, b = event.entity_a, event.entity_b
        if a is None or b is None:
            return
        if a is self.bar and b.has_tag("ball"):
            ball = b
        elif b is self.bar and a.has_tag("ball"):
            ball = a
        else:
            return

        now = event.time
        if now - self.last_split.get(ball.id, -1.0) < self.split_cooldown:
            return
        self._split(ball, event)

    def _split(self, ball: Entity, event: CollisionEvent) -> None:
        now = event.time
        self.last_split[ball.id] = now

        # Direction pointing from the bar surface out to the ball.
        nx = ball.position[0] - event.position[0]
        ny = ball.position[1] - event.position[1]
        n_len = math.hypot(nx, ny)
        if n_len < 1e-6:
            nx, ny = 0.0, -1.0
        else:
            nx, ny = nx / n_len, ny / n_len
        tx, ty = -ny, nx

        # Both halves fly away from the bar, fanned apart along it.
        spread = 0.6
        speed = self.split_speed
        v1 = (
            (nx * math.cos(spread) + tx * math.sin(spread)) * speed,
            (ny * math.cos(spread) + ty * math.sin(spread)) * speed,
        )
        v2 = (
            (nx * math.cos(spread) - tx * math.sin(spread)) * speed,
            (ny * math.cos(spread) - ty * math.sin(spread)) * speed,
        )
        r = self.ball_radius
        ball.velocity = v1
        ball.position = (ball.position[0] + tx * r * 1.05, ball.position[1] + ty * r * 1.05)
        child_pos = (ball.position[0] - tx * r * 2.1, ball.position[1] - ty * r * 2.1)

        generation = int(ball.metadata.get("generation", 0)) + 1
        ball.metadata["generation"] = generation
        color = NEON_PALETTE[generation % len(NEON_PALETTE)]
        ball.color = color
        self._spawn_ball(child_pos, v2, generation=generation)

        count = len(self.balls)
        self.counter.text = str(count)
        self.bar_flash.trigger(color=color)
        self.particles.emit(event.position, count=10, color=color, rng=self.rng)
        self.waves.trigger(event.position, color=color)

        pan = self.audio.pan_from_x(event.position[0], self.config.video.width * 0.5)
        note = self.notes[min(len(self.notes) - 1, int(math.log2(count) * 2))]
        self.audio.play(
            Sound.pluck(note=note, duration=0.3),
            at=now,
            volume=0.45,
            pan=pan,
            entity_id=ball.id,
        )

        if count >= self.max_balls:
            self._on_filled(now)

    def _on_filled(self, now: float) -> None:
        self.filled = True
        self.caption.text = "FULL!"
        self.ring_flash.trigger(color=Color.WHITE)
        self.camera.shake(intensity=10.0, duration=0.4)
        self.waves.trigger((0.0, 0.0), color=Color.WHITE)
        for i, note in enumerate(("C4", "E4", "G4", "C5")):
            self.audio.play(
                Sound.bell(note=note, duration=1.4), at=now + i * 0.06, volume=0.5, force=True
            )
