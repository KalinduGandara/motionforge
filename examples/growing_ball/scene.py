"""Example 2: Growing Ball — dynamic geometry growth, rising pitch, and early scene completion."""

from __future__ import annotations

from motionforge import (
    Circle,
    CollisionEvent,
    CollisionPhase,
    Color,
    ColorCycle,
    Flash,
    Glow,
    ParticleBurst,
    ParticleEmitter,
    RenderLayer,
    Ring,
    Scale,
    Scene,
    Shockwave,
    Sound,
    Text,
    Trail,
)


class GrowingBall(Scene):
    name = "Growing Ball"

    def setup(self) -> None:
        self.ring_radius = float(self.params.get("ring_radius", 430.0))
        self.initial_radius = float(self.params.get("ball_radius", 22.0))
        self.growth_step = float(self.params.get("growth_per_collision", 6.5))
        self.max_radius = float(self.params.get("max_radius", self.ring_radius - 12.0))
        speed_x = float(self.params.get("ball_speed_x", 320.0))
        speed_y = float(self.params.get("ball_speed_y", -180.0))

        self.bounces = 0
        self.scale_notes = Scale.pentatonic("C3", octaves=4).notes
        self._completing = False

        self.ring = self.world.add(
            Ring(
                radius=self.ring_radius,
                thickness=7.0,
                color=Color.WHITE,
                restitution=1.0,
            )
        )
        self.ring.add_effect(Glow(radius=18.0, intensity=0.45))

        self.ball = self.world.add(
            Circle(
                radius=self.initial_radius,
                position=(0.0, -60.0),
                velocity=(speed_x, speed_y),
                color=Color.CYAN,
                restitution=1.02,
            )
        )
        self.ball.add_effect(ColorCycle(speed=0.12))
        self.ball.add_effect(Glow(radius=28.0, intensity=0.85))
        self.ball.add_effect(Trail(length=28, opacity=0.55, sample_every=2))
        self.flash = Flash(duration=0.14, color=Color.WHITE, intensity=0.85)
        self.ball.add_effect(self.flash)

        self.fx = self.world.add(ParticleEmitter(layer=RenderLayer.PARTICLES))
        self.sparks = ParticleBurst(max_particles=450, default_count=16)
        self.waves = Shockwave(start_radius=10.0, max_radius=120.0, duration=0.3)
        self.fx.add_effect(self.sparks)
        self.fx.add_effect(self.waves)

        self.title = self.world.add(
            Text("GROWING BALL", position=(0.0, -620.0), font_size=46, color="#FFFFFF")
        )
        self.stats_text = self.world.add(
            Text(
                f"RADIUS: {self.initial_radius:.0f} px",
                position=(0.0, 560.0),
                font_size=36,
                color="#A8D8FF",
            )
        )

        self.events.subscribe(CollisionEvent, self.on_collision)

    def on_collision(self, event: CollisionEvent) -> None:
        if event.phase != CollisionPhase.BEGIN or not event.involves(self.ball):
            return
        if self._completing:
            return

        self.bounces += 1
        self.ball.radius = min(self.ball.radius + self.growth_step, self.max_radius)

        # Keep velocity energetic but bounded so motion stays smooth and exciting
        vx, vy = self.ball.velocity
        speed = (vx * vx + vy * vy) ** 0.5
        if speed > 1350.0:
            scale = 1350.0 / speed
            self.ball.velocity = (vx * scale, vy * scale)

        self.stats_text.text = f"RADIUS: {self.ball.radius:.0f} px  |  HITS: {self.bounces}"
        self.flash.trigger()
        self.waves.trigger(event.position, color=self.ball.color)
        self.sparks.emit(event.position, count=14, color=self.ball.color, rng=self.rng)

        note = self.scale_notes[min(self.bounces - 1, len(self.scale_notes) - 1)]
        pan = self.audio.pan_from_x(event.position[0], self.config.video.width * 0.5)
        self.audio.play(
            Sound.pluck(note=note, duration=0.36),
            at=event.time,
            volume=0.8,
            pan=pan,
            entity_id=self.ball.id,
        )

        if self.ball.radius >= self.max_radius:
            self._completing = True
            self.ball.velocity = (0.0, 0.0)
            self.stats_text.text = f"MAX SIZE REACHED IN {self.bounces} HITS!"
            self.audio.play(
                Sound.bell(note="C6", duration=1.1),
                at=event.time,
                volume=0.95,
                force=True,
            )
            self.sparks.emit(
                (0.0, 0.0),
                count=80,
                color=self.ball.color,
                rng=self.rng,
                ring_radius=self.ring_radius,
            )
            self.timeline.after(1.4, lambda: self.finish("max_radius_reached"))
