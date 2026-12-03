"""Last Ball Standing — eight balls fight in a shrinking arena; whoever lands the hit deals damage."""

from __future__ import annotations

import math

from motionforge import (
    NEON_PALETTE,
    Circle,
    CollisionEvent,
    CollisionPhase,
    Entity,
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

NAMES = ("CYAN", "PINK", "LIME", "ORANGE", "PURPLE", "MINT", "GOLD", "RED")


class LastBallStanding(Scene):
    name = "Last Ball Standing"

    def setup(self) -> None:
        count = min(len(NAMES), int(self.params.get("fighters", 8)))
        self.start_hp = int(self.params.get("hp", 8))
        self.speed = float(self.params.get("speed", 520.0))
        self.radius = float(self.params.get("ball_radius", 34.0))
        self.kill_bonus = int(self.params.get("kill_bonus", 3))
        self.grow_per_kill = float(self.params.get("grow_per_kill", 6.0))
        self.ring_start = float(self.params.get("ring_start", 470.0))
        self.ring_end = float(self.params.get("ring_end", 230.0))
        self.shrink_time = float(self.params.get("shrink_seconds", 40.0))

        self.ring = self.world.add(
            Ring(radius=self.ring_start, thickness=8.0, color="#FFFFFF", restitution=1.0)
        )
        self.ring.add_effect(Glow(radius=18.0, intensity=0.5))

        self.fx = self.world.add(ParticleEmitter(layer=RenderLayer.PARTICLES))
        self.sparks = ParticleBurst(max_particles=1200, default_count=14)
        self.blasts = Shockwave(start_radius=10.0, max_radius=220.0, duration=0.5, max_active=12)
        self.fx.add_effect(self.sparks)
        self.fx.add_effect(self.blasts)

        self.fighters: list[Entity] = []
        self.labels: dict[str, Entity] = {}
        for i in range(count):
            ang = i / count * math.tau
            pos = (math.cos(ang) * self.ring_start * 0.55, math.sin(ang) * self.ring_start * 0.55)
            heading = ang + math.pi * 0.5 + float(self.rng.uniform(-0.6, 0.6))
            color = NEON_PALETTE[i]
            ball = self.world.add(
                Circle(
                    radius=self.radius,
                    position=pos,
                    velocity=(math.cos(heading) * self.speed, math.sin(heading) * self.speed),
                    color=color,
                    restitution=1.0,
                    gravity_scale=0.0,
                    tags={"fighter"},
                    metadata={"hp": self.start_hp, "name": NAMES[i], "kills": 0, "pre_v": (0, 0)},
                )
            )
            ball.add_effect(Glow(radius=24.0, intensity=0.7, color=color))
            ball.add_effect(Trail(length=14, opacity=0.4, sample_every=2))
            ball.add_effect(Flash(duration=0.15, color="#FFFFFF", intensity=0.9))
            self.fighters.append(ball)
            self.labels[ball.id] = self.world.add(
                Text(str(self.start_hp), position=pos, font_size=34, color="#0A0A14")
            )

        self.hud = self.world.add(
            Text(f"{count} LEFT", position=(0.0, -640.0), font_size=56, color="#FFFFFF")
        )
        self.world.add(Text("WHO WINS?", position=(0.0, -760.0), font_size=72, color="#FFD166"))
        self.feed = self.world.add(Text("", position=(0.0, 620.0), font_size=40, color="#9AA6D8"))
        self.winner: Entity | None = None
        self.win_time = 0.0

        self.events.subscribe(CollisionEvent, self.on_collision)

    # --- simulation -------------------------------------------------------------------------

    def update(self, dt: float) -> None:
        t = self.clock.time
        frac = min(1.0, t / self.shrink_time)
        self.ring.radius = self.ring_start + (self.ring_end - self.ring_start) * frac

        for ball in self.fighters:
            # Keep every fighter at its cruising speed so the fight never stalls.
            vx, vy = ball.velocity
            sp = math.hypot(vx, vy)
            if sp > 1e-6 and abs(sp - self.speed) > 1.0:
                ball.velocity = (vx / sp * self.speed, vy / sp * self.speed)
            ball.metadata["pre_v"] = ball.velocity
            label = self.labels[ball.id]
            label.position = ball.position

        if self.winner is not None and t - self.win_time > 3.0:
            self.finish("winner")

    def on_collision(self, event: CollisionEvent) -> None:
        if event.phase != CollisionPhase.BEGIN or self.winner is not None:
            return
        a, b = event.entity_a, event.entity_b
        if a is None or b is None:
            return
        pan = self.audio.pan_from_x(event.position[0], self.config.video.width * 0.5)

        if not (a.has_tag("fighter") and b.has_tag("fighter")):
            ball = a if a.has_tag("fighter") else b
            self._rough_wall(ball)
            self.audio.play(
                Sound.pop(frequency=300.0), at=event.time, volume=0.18, pan=pan, entity_id=ball.id
            )
            return

        # The attacker is whichever ball was driving into the other harder before contact.
        ax, ay = a.position
        bx, by = b.position
        d = math.hypot(bx - ax, by - ay) or 1.0
        nx, ny = (bx - ax) / d, (by - ay) / d
        va, vb = a.metadata["pre_v"], b.metadata["pre_v"]
        push_a = va[0] * nx + va[1] * ny
        push_b = -(vb[0] * nx + vb[1] * ny)
        attacker, victim = (a, b) if push_a >= push_b else (b, a)
        if victim not in self.fighters or attacker not in self.fighters:
            return  # already knocked out earlier in this tick

        victim.metadata["hp"] -= 1
        self.labels[victim.id].text = str(victim.metadata["hp"])
        for eff in victim.effects:
            if isinstance(eff, Flash):
                eff.trigger()
        self.sparks.emit(event.position, count=14, color=attacker.color, rng=self.rng)
        self.audio.play(
            Sound.metallic(frequency=520.0 + 40.0 * victim.metadata["hp"], duration=0.25),
            at=event.time,
            volume=0.4,
            pan=pan,
            force=True,
        )
        if victim.metadata["hp"] <= 0:
            self._eliminate(victim, attacker, event)

    def _rough_wall(self, ball: Entity) -> None:
        """Bend a wall bounce toward the centre with a little noise.

        In a perfect circle a ball keeps its bounce angle forever, so two balls can skim the rim
        side by side and never meet. A slightly rough wall keeps the fight mixing.
        """
        px, py = ball.position
        vx, vy = ball.velocity
        dist = math.hypot(px, py) or 1.0
        sp = math.hypot(vx, vy) or self.speed
        dx = vx / sp - 0.35 * px / dist
        dy = vy / sp - 0.35 * py / dist
        ang = math.atan2(dy, dx) + float(self.rng.uniform(-0.3, 0.3))
        ball.velocity = (math.cos(ang) * self.speed, math.sin(ang) * self.speed)

    def _eliminate(self, victim: Entity, attacker: Entity, event: CollisionEvent) -> None:
        self.fighters.remove(victim)
        self.world.remove(self.labels.pop(victim.id))
        self.world.remove(victim)

        attacker.metadata["kills"] += 1
        attacker.metadata["hp"] += self.kill_bonus
        attacker.radius = attacker.radius + self.grow_per_kill
        self.labels[attacker.id].text = str(attacker.metadata["hp"])

        self.sparks.emit(victim.position, count=60, color=victim.color, rng=self.rng)
        self.blasts.trigger(victim.position, color=victim.color)
        self.camera.shake(intensity=10.0, duration=0.25)
        self.audio.play(Sound.explosion(duration=0.5, punch=0.9), at=event.time, volume=0.7)

        left = len(self.fighters)
        self.hud.text = f"{left} LEFT"
        self.feed.text = f"{attacker.metadata['name']} knocked out {victim.metadata['name']}"
        self.feed.color = attacker.color

        if left == 1:
            self.winner = attacker
            self.win_time = event.time
            self.hud.text = f"{attacker.metadata['name']} WINS!"
            self.hud.color = attacker.color
            self.feed.text = f"{attacker.metadata['kills']} knockouts"
            for i, note in enumerate(("C5", "E5", "G5", "C6")):
                self.audio.play(
                    Sound.bell(note=note, duration=0.9 if i == 3 else 0.3),
                    at=event.time + 0.2 + i * 0.15,
                    volume=0.5,
                    force=True,
                )
