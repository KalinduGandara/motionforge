"""Example 3: Escape the Rings — concentric rotating rings with gaps, bursts, and entity removal."""

from __future__ import annotations

import math

from motionforge import (
    BoundaryCrossedEvent,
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


class EscapeRings(Scene):
    name = "Escape the Rings"

    def setup(self) -> None:
        ring_count = int(self.params.get("ring_count", 7))
        inner_radius = float(self.params.get("inner_radius", 135.0))
        ring_spacing = float(self.params.get("ring_spacing", 46.0))
        gap_degrees = float(self.params.get("gap_degrees", 54.0))
        base_rot_speed = float(self.params.get("rotation_speed", 1.15))

        self.rings: list[Entity] = []
        self.escaped_count = 0
        self.total_rings = ring_count
        self.notes = Scale.major("C4", octaves=2).notes
        self._won = False

        for i in range(ring_count):
            radius = inner_radius + i * ring_spacing
            hue = (i / max(1, ring_count)) * 0.78 + 0.45
            col = Color.from_hsv(hue, 0.92, 1.0)
            direction = 1.0 if i % 2 == 0 else -1.0
            rot_speed = direction * (base_rot_speed + i * 0.14)
            start_rot = float(self.rng.uniform(0.0, math.tau))

            ring = self.world.add(
                Ring(
                    radius=radius,
                    thickness=7.0,
                    color=col,
                    rotation=start_rot,
                    angular_velocity=rot_speed,
                    gap_degrees=gap_degrees,
                    restitution=1.0,
                    tags={"ring"},
                )
            )
            ring.add_effect(Glow(radius=14.0, intensity=0.45))
            self.rings.append(ring)

        self.ball = self.world.add(
            Circle(
                radius=17.0,
                position=(0.0, -25.0),
                velocity=(220.0, -260.0),
                color=Color.WHITE,
                restitution=1.0,
                tags={"ball"},
            )
        )
        self.ball.add_effect(Glow(radius=24.0, intensity=0.95, color=Color.CYAN))
        self.ball.add_effect(Trail(length=34, color=Color.CYAN, opacity=0.72, sample_every=2))
        self.ball_flash = Flash(duration=0.12, color=Color.WHITE)
        self.ball.add_effect(self.ball_flash)

        self.fx = self.world.add(ParticleEmitter(layer=RenderLayer.PARTICLES))
        self.burst = ParticleBurst(
            max_particles=900,
            default_count=40,
            speed_range=(100.0, 420.0),
            life_range=(0.35, 0.9),
        )
        self.shockwave = Shockwave(start_radius=12.0, max_radius=160.0, duration=0.4)
        self.fx.add_effect(self.burst)
        self.fx.add_effect(self.shockwave)

        self.hud = self.world.add(
            Text(
                f"RINGS LEFT: {ring_count}",
                position=(0.0, -640.0),
                font_size=44,
                color="#FFFFFF",
            )
        )

        self.events.subscribe(CollisionEvent, self.on_collision)

    def on_collision(self, event: CollisionEvent) -> None:
        if event.phase != CollisionPhase.BEGIN or not event.involves(self.ball):
            return
        other = event.other(self.ball)
        col = other.color if other is not None else Color.CYAN
        self.ball_flash.trigger()
        self.burst.emit(event.position, count=10, color=col, rng=self.rng, speed_scale=0.6)
        pan = self.audio.pan_from_x(event.position[0], self.config.video.width * 0.5)
        self.audio.play(
            Sound.pop(frequency=380.0 + self.escaped_count * 45.0),
            at=event.time,
            volume=0.55,
            pan=pan,
            entity_id=self.ball.id,
        )

    def update(self, dt: float) -> None:
        if not self.rings:
            return

        bx, by = self.ball.position
        dist = math.hypot(bx, by)

        escaped_now = [r for r in self.rings if dist > r.radius + self.ball.radius * 0.65]
        for ring in escaped_now:
            self.rings.remove(ring)
            self.escaped_count += 1
            col = ring.color

            self.events.publish(
                BoundaryCrossedEvent(
                    time=self.clock.time,
                    tick=self.clock.tick,
                    entity=self.ball,
                    boundary=ring,
                    position=self.ball.position,
                    direction="outward",
                )
            )

            # Shatter the escaped ring into glowing radial particles
            self.burst.emit(
                ring.position,
                count=56,
                color=col,
                rng=self.rng,
                ring_radius=ring.radius,
                speed_scale=0.85,
            )
            self.shockwave.trigger(ring.position, color=col, max_radius=ring.radius + 90.0)
            self.camera.shake(intensity=8.0, duration=0.18)

            note = self.notes[min(self.escaped_count - 1, len(self.notes) - 1)]
            self.audio.play(
                Sound.glass(note=note, duration=0.55),
                at=self.clock.time,
                volume=0.85,
                force=True,
            )
            self.world.remove(ring)

            remaining = len(self.rings)
            if remaining > 0:
                self.hud.text = f"RINGS LEFT: {remaining}"
            else:
                self.hud.text = "ALL RINGS ESCAPED!"
                self.hud.color = Color.LIME
                if not self._won:
                    self._won = True
                    self.audio.play(
                        Sound.bell(note="C6", duration=1.2),
                        at=self.clock.time,
                        volume=0.95,
                        force=True,
                    )
                    self.timeline.after(1.6, lambda: self.finish("all_rings_escaped"))
