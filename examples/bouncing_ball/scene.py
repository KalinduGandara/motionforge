"""Example 1: Neon Bouncing Ball — basic physics, neon glow, trails, and collision audio."""

from __future__ import annotations

from motionforge import (
    NEON_PALETTE,
    Circle,
    CollisionEvent,
    CollisionPhase,
    Color,
    Flash,
    Glow,
    ParticleBurst,
    ParticleEmitter,
    RenderLayer,
    Ring,
    Scene,
    Shockwave,
    Sound,
    Text,
    Trail,
)


class NeonBouncingBall(Scene):
    name = "Neon Bouncing Ball"

    def setup(self) -> None:
        ring_radius = float(self.params.get("ring_radius", 430.0))
        ball_radius = float(self.params.get("ball_radius", 24.0))
        vx = float(self.params.get("initial_vx", 340.0))
        vy = float(self.params.get("initial_vy", -220.0))

        self.color_index = 0
        self.bounces = 0

        self.ring = self.world.add(
            Ring(
                radius=ring_radius,
                thickness=6.0,
                color=Color.WHITE,
                restitution=1.0,
            )
        )
        self.ring.add_effect(Glow(radius=18.0, intensity=0.45))
        self.ring_flash = Flash(duration=0.14, color=NEON_PALETTE[0], intensity=0.65)
        self.ring.add_effect(self.ring_flash)

        self.ball = self.world.add(
            Circle(
                radius=ball_radius,
                position=(0.0, -100.0),
                velocity=(vx, vy),
                color=NEON_PALETTE[0],
                restitution=1.0,
            )
        )
        self.ball.add_effect(Glow(radius=30.0, intensity=0.9))
        self.ball.add_effect(Trail(length=38, opacity=0.72, sample_every=2))
        self.ball_flash = Flash(duration=0.12, color=Color.WHITE, intensity=0.9)
        self.ball.add_effect(self.ball_flash)

        self.fx = self.world.add(ParticleEmitter(layer=RenderLayer.PARTICLES))
        self.particles = ParticleBurst(max_particles=400, default_count=18)
        self.shockwave = Shockwave(start_radius=8.0, max_radius=130.0, duration=0.35)
        self.fx.add_effect(self.particles)
        self.fx.add_effect(self.shockwave)

        self.counter = self.world.add(
            Text("BOUNCES: 0", position=(0.0, -560.0), font_size=38, color="#D8E2FF")
        )

        self.events.subscribe(CollisionEvent, self.on_collision)

    def on_collision(self, event: CollisionEvent) -> None:
        if event.phase != CollisionPhase.BEGIN or not event.involves(self.ball):
            return

        self.bounces += 1
        self.color_index = (self.color_index + 1) % len(NEON_PALETTE)
        new_color = NEON_PALETTE[self.color_index]
        self.ball.color = new_color
        self.counter.text = f"BOUNCES: {self.bounces}"

        self.ball_flash.trigger()
        self.ring_flash.trigger(color=new_color)
        self.shockwave.trigger(event.position, color=new_color)
        self.particles.emit(event.position, count=18, color=new_color, rng=self.rng)

        if event.impulse > 350.0:
            self.camera.shake(intensity=6.0, duration=0.14)

        pan = self.audio.pan_from_x(event.position[0], self.config.video.width * 0.5)
        vol = self.audio.volume_from_impulse(event.impulse, ref_impulse=700.0)
        freq = 280.0 + (self.bounces % 12) * 38.0
        self.audio.play(
            Sound.pop(frequency=freq),
            at=event.time,
            volume=vol,
            pan=pan,
            entity_id=self.ball.id,
            impulse=event.impulse,
        )
