"""Example 6: Chain Reaction — ball activation, multiplication with entity caps, explosions."""

from __future__ import annotations

import math

from motionforge import (
    NEON_PALETTE,
    Circle,
    CollisionEvent,
    CollisionPhase,
    Color,
    Entity,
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


class ChainReaction(Scene):
    name = "Chain Reaction"

    def setup(self) -> None:
        self.ring_radius = float(self.params.get("ring_radius", 440.0))
        self.max_balls = int(self.params.get("max_balls", 36))
        dormant_count = int(self.params.get("dormant_count", 14))

        self.notes = Scale.pentatonic("C4", octaves=2).notes
        self.active_count = 0
        self.activations = 0

        self.ring = self.world.add(
            Ring(
                radius=self.ring_radius,
                thickness=6.0,
                color="#FFFFFF",
                restitution=1.0,
            )
        )
        self.ring.add_effect(Glow(radius=16.0, intensity=0.45))

        self.fx = self.world.add(ParticleEmitter(layer=RenderLayer.PARTICLES))
        self.explosions = ParticleBurst(
            max_particles=1200,
            default_count=26,
            speed_range=(110.0, 420.0),
            life_range=(0.25, 0.7),
        )
        self.waves = Shockwave(start_radius=8.0, max_radius=130.0, duration=0.35, max_active=28)
        self.fx.add_effect(self.explosions)
        self.fx.add_effect(self.waves)

        # Seed a ring of dormant target orbs waiting to be triggered
        for i in range(dormant_count):
            ang = (i / max(1, dormant_count)) * math.tau
            dist = 150.0 + (i % 3) * 85.0
            px = math.cos(ang) * dist
            py = math.sin(ang) * dist
            self.world.add(
                Circle(
                    radius=18.0,
                    position=(px, py),
                    velocity=(0.0, 0.0),
                    color="#4A5578",
                    restitution=1.0,
                    gravity_scale=0.0,
                    tags={"dormant"},
                )
            )

        # Launch the initial energetic trigger orb
        self._spawn_active_ball((0.0, -290.0), (260.0, 390.0), color=Color.CYAN)

        self.hud = self.world.add(
            Text(
                f"ACTIVE: {self.active_count} / {self.max_balls}",
                position=(0.0, -610.0),
                font_size=42,
                color="#FFFFFF",
            )
        )

        self.events.subscribe(CollisionEvent, self.on_collision)

    def _spawn_active_ball(
        self,
        position: tuple[float, float],
        velocity: tuple[float, float],
        *,
        color: str,
    ) -> Entity:
        ball = self.world.add(
            Circle(
                radius=16.0,
                position=position,
                velocity=velocity,
                color=color,
                restitution=1.0,
                gravity_scale=0.35,
                tags={"active"},
            )
        )
        ball.add_effect(Glow(radius=18.0, intensity=0.75, color=color))
        ball.add_effect(Trail(length=16, opacity=0.55, sample_every=3))
        ball.add_effect(Flash(duration=0.12))
        self.active_count += 1
        return ball

    def on_collision(self, event: CollisionEvent) -> None:
        if event.phase != CollisionPhase.BEGIN:
            return

        ent_a, ent_b = event.entity_a, event.entity_b
        if ent_a is None or ent_b is None:
            return

        # Case 1: Active ball wakes a dormant orb -> explosion + multiply!
        dormant = None
        if ent_a.has_tag("dormant") and ent_b.has_tag("active"):
            dormant = ent_a
        elif ent_b.has_tag("dormant") and ent_a.has_tag("active"):
            dormant = ent_b

        if dormant is not None:
            self.activations += 1
            col = NEON_PALETTE[self.activations % len(NEON_PALETTE)]
            dormant.tags.discard("dormant")
            dormant.tags.add("active")
            dormant.color = col
            dormant.gravity_scale = 0.35
            dormant.add_effect(Glow(radius=18.0, intensity=0.75, color=col))
            dormant.add_effect(Trail(length=14, opacity=0.5, sample_every=3))
            self.active_count += 1

            # Give awakened orb energetic kick
            kick_angle = float(self.rng.uniform(0.0, math.tau))
            dormant.velocity = (math.cos(kick_angle) * 420.0, math.sin(kick_angle) * 420.0)

            self.explosions.emit(event.position, count=26, color=col, rng=self.rng)
            self.waves.trigger(event.position, color=col)
            self.camera.shake(intensity=6.5, duration=0.14)

            # Controlled multiplication up to max_balls
            if self.active_count < self.max_balls:
                child_ang = kick_angle + math.pi * 0.65
                child_pos = (
                    dormant.position[0] + math.cos(child_ang) * 28.0,
                    dormant.position[1] + math.sin(child_ang) * 28.0,
                )
                child_vel = (math.cos(child_ang) * 390.0, math.sin(child_ang) * 390.0)
                child_col = NEON_PALETTE[(self.activations + 2) % len(NEON_PALETTE)]
                self._spawn_active_ball(child_pos, child_vel, color=child_col)

            self.hud.text = f"ACTIVE: {self.active_count} / {self.max_balls}"

            pan = self.audio.pan_from_x(event.position[0], self.config.video.width * 0.5)
            self.audio.play(
                Sound.explosion(duration=0.35, punch=0.75),
                at=event.time,
                volume=0.55,
                pan=pan,
                entity_id=dormant.id,
            )
            note = self.notes[self.activations % len(self.notes)]
            self.audio.play(
                Sound.bell(note=note, duration=0.45),
                at=event.time,
                volume=0.65,
                pan=pan,
                force=True,
            )
            return

        # Case 2: Energetic impact sound on active ball wall/ball hits
        if event.impulse > 220.0 and (ent_a.has_tag("active") or ent_b.has_tag("active")):
            pan = self.audio.pan_from_x(event.position[0], self.config.video.width * 0.5)
            vol = self.audio.volume_from_impulse(
                event.impulse, ref_impulse=800.0, min_vol=0.15, max_vol=0.5
            )
            self.audio.play(
                Sound.pop(frequency=340.0 + (self.active_count * 12.0)),
                at=event.time,
                volume=vol,
                pan=pan,
                entity_id=ent_a.id,
                impulse=event.impulse,
            )
