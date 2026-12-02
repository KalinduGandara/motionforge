"""Escape or Freeze — Drop balls one by one into a top-opening ring playing Twinkle Star.

Rules:
- A glowing circle has a small opening at the very top.
- Balls drop in one by one from the top opening.
- Every impact plays the next note of "Twinkle, Twinkle, Little Star".
- Ball #1 freezes, sticks, and grays out on its 1st hit.
- Ball #2 can bounce 2 times before freezing/sticking; Ball #3 can bounce 3 times, etc.
- High restitution lets balls launch high enough to escape back out the top opening.
- Escape within 10 balls -> WIN; if all 10 balls freeze inside -> FAIL.
"""

from __future__ import annotations

import math

from motionforge import (
    NEON_PALETTE,
    BodyType,
    BoundaryCrossedEvent,
    Canvas,
    Circle,
    CollisionEvent,
    CollisionPhase,
    Color,
    Entity,
    Flash,
    Glow,
    Melody,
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

TWINKLE_STAR_NOTES: tuple[str, ...] = (
    # Twinkle, twinkle, little star
    "C4",
    "C4",
    "G4",
    "G4",
    "A4",
    "A4",
    "G4",
    # How I wonder what you are
    "F4",
    "F4",
    "E4",
    "E4",
    "D4",
    "D4",
    "C4",
    # Up above the world so high
    "G4",
    "G4",
    "F4",
    "F4",
    "E4",
    "E4",
    "D4",
    # Like a diamond in the sky
    "G4",
    "G4",
    "F4",
    "F4",
    "E4",
    "E4",
    "D4",
    # Twinkle, twinkle, little star
    "C4",
    "C4",
    "G4",
    "G4",
    "A4",
    "A4",
    "G4",
    # How I wonder what you are
    "F4",
    "F4",
    "E4",
    "E4",
    "D4",
    "D4",
    "C4",
)


class EscapeFreeze(Scene):
    name = "Escape or Freeze"

    def setup(self) -> None:
        self.ring_radius = float(self.params.get("ring_radius", 390.0))
        self.gap_degrees = float(self.params.get("gap_degrees", 20.0))
        self.ball_radius = float(self.params.get("ball_radius", 20.0))
        self.max_balls = int(self.params.get("max_balls", 10))
        self.bounce_restitution = float(self.params.get("bounce_restitution", 1.12))
        self.max_ball_speed = float(self.params.get("max_ball_speed", 1680.0))
        self.spawn_delay = float(self.params.get("spawn_delay", 0.30))

        self.melody = Melody(TWINKLE_STAR_NOTES, loop=True)
        self.ball_number = 0
        self.active_ball: Entity | None = None
        self.active_flash: Flash | None = None
        self.frozen_balls: list[Entity] = []
        self.outcome: str | None = None  # "win" | "fail" | None
        self._pending_spawn = False

        # Ring with small opening centered straight up (-pi / 2 in Y-down coordinates)
        self.ring = self.world.add(
            Ring(
                radius=self.ring_radius,
                position=(0.0, 40.0),
                thickness=9.0,
                color="#FFFFFF",
                rotation=-math.pi * 0.5,
                gap_degrees=self.gap_degrees,
                restitution=1.0,
                tags={"ring"},
            )
        )
        self.ring.add_effect(Glow(radius=18.0, intensity=0.45, color="#8AB4FF"))
        self.ring_flash = Flash(duration=0.14, color=Color.CYAN, intensity=0.65)
        self.ring.add_effect(self.ring_flash)

        # Particle & shockwave layer
        self.fx = self.world.add(ParticleEmitter(layer=RenderLayer.PARTICLES))
        self.sparks = ParticleBurst(
            max_particles=800,
            default_count=16,
            speed_range=(90.0, 380.0),
            life_range=(0.25, 0.75),
        )
        self.waves = Shockwave(start_radius=8.0, max_radius=130.0, duration=0.35, max_active=20)
        self.fx.add_effect(self.sparks)
        self.fx.add_effect(self.waves)

        # HUD overlays
        self.title_hud = self.world.add(
            Text(
                "ESCAPE IN 10 BALLS",
                position=(0.0, -720.0),
                font_size=46,
                color="#FFFFFF",
            )
        )
        self.status_hud = self.world.add(
            Text(
                "BALL 1 / 10  |  STICKS ON 1ST HIT",
                position=(0.0, -640.0),
                font_size=34,
                color=Color.CYAN,
            )
        )
        self.note_hud = self.world.add(
            Text(
                "SONG: TWINKLE STAR",
                position=(0.0, 560.0),
                font_size=30,
                color="#A6B4D8",
            )
        )
        self.banner = self.world.add(
            Text(
                "",
                position=(0.0, 40.0),
                font_size=72,
                color=Color.LIME,
                visible=False,
                layer=RenderLayer.HUD + 5,
            )
        )

        self.events.subscribe(CollisionEvent, self.on_collision)

        # Drop the first ball shortly after start
        self.timeline.after(0.25, self._spawn_next_ball)

    def _spawn_next_ball(self) -> None:
        self._pending_spawn = False
        if self.outcome is not None or self.active_ball is not None:
            return

        if self.ball_number >= self.max_balls:
            self._trigger_fail()
            return

        self.ball_number += 1
        # Ball #1 freezes on 1st hit (0 bounces allowed).
        # Ball #k (k >= 2) can bounce k times before freezing on the next hit.
        allowed_bounces = 0 if self.ball_number == 1 else self.ball_number
        color = NEON_PALETTE[(self.ball_number - 1) % len(NEON_PALETTE)]

        cx, cy = self.ring.position
        # Drop cleanly through the top opening with a small deterministic angle variation
        drop_x = cx + float(self.rng.uniform(-16.0, 16.0))
        drop_y = cy - self.ring_radius - self.ball_radius * 2.2
        init_vx = float(self.rng.uniform(-115.0, 115.0))
        init_vy = float(self.rng.uniform(110.0, 180.0))

        ball = self.world.add(
            Circle(
                radius=self.ball_radius,
                position=(drop_x, drop_y),
                velocity=(init_vx, init_vy),
                color=color,
                restitution=self.bounce_restitution,
                tags={"ball", "active_ball"},
                metadata={
                    "number": self.ball_number,
                    "allowed_bounces": allowed_bounces,
                    "bounces_done": 0,
                    "has_entered": False,
                    "frozen": False,
                    "idle_time": 0.0,
                },
            )
        )
        ball.add_effect(Glow(radius=26.0, intensity=0.9, color=color))
        ball.add_effect(Trail(length=28, opacity=0.68, sample_every=2))
        flash = Flash(duration=0.14, color=Color.WHITE, intensity=0.9)
        ball.add_effect(flash)

        self.active_ball = ball
        self.active_flash = flash
        self._update_status_hud()

    def _update_status_hud(self) -> None:
        if self.active_ball is None:
            return
        num = int(self.active_ball.metadata["number"])
        allowed = int(self.active_ball.metadata["allowed_bounces"])
        done = int(self.active_ball.metadata["bounces_done"])
        remaining = max(0, allowed - done)

        if allowed == 0:
            detail = "STICKS ON 1ST HIT"
        elif remaining > 0:
            detail = f"BOUNCES LEFT: {remaining}"
        else:
            detail = "NEXT HIT FREEZES!"

        self.status_hud.text = f"BALL {num} / {self.max_balls}  |  {detail}"
        self.status_hud.color = self.active_ball.color

    def _freeze_active_ball(self, impact_pos: tuple[float, float]) -> None:
        ball = self.active_ball
        if ball is None or ball.metadata.get("frozen"):
            return

        ball.metadata["frozen"] = True
        ball.tags.discard("active_ball")
        ball.tags.add("frozen_ball")

        # Freeze in place as a solid gray obstacle for subsequent balls
        ball.velocity = (0.0, 0.0)
        ball.acceleration = (0.0, 0.0)
        ball.gravity_scale = 0.0
        ball.body_type = BodyType.STATIC
        ball.restitution = 1.0
        ball.color = "#5E6578"
        ball.outline_color = "#868FA6"
        ball.outline_width = 2.0
        ball.effects.clear()

        self.frozen_balls.append(ball)
        self.active_ball = None
        self.active_flash = None

        self.sparks.emit(impact_pos, count=14, color="#9AA4BD", rng=self.rng, speed_scale=0.6)

        if self.ball_number >= self.max_balls:
            self.timeline.after(0.45, self._trigger_fail)
        elif not self._pending_spawn:
            self._pending_spawn = True
            self.timeline.after(self.spawn_delay, self._spawn_next_ball)

    def _trigger_win(self, ball: Entity) -> None:
        if self.outcome is not None:
            return
        self.outcome = "win"
        num = int(ball.metadata["number"])
        col = ball.color

        self.events.publish(
            BoundaryCrossedEvent(
                time=self.clock.time,
                tick=self.clock.tick,
                entity=ball,
                boundary=self.ring,
                position=ball.position,
                direction="outward_top",
            )
        )

        self.status_hud.text = f"BALL #{num} ESCAPED!"
        self.status_hud.color = Color.LIME
        self.banner.text = "YOU WIN!"
        self.banner.color = Color.LIME
        self.banner.visible = True

        self.sparks.emit(ball.position, count=75, color=col, rng=self.rng, speed_scale=1.25)
        self.sparks.emit(
            self.ring.position,
            count=60,
            color=Color.LIME,
            rng=self.rng,
            ring_radius=self.ring_radius,
            speed_scale=0.85,
        )
        self.waves.trigger(ball.position, color=Color.LIME, max_radius=220.0, duration=0.55)
        self.camera.shake(intensity=10.0, duration=0.25)

        # Celebratory C-major victory fanfare
        for idx, note in enumerate(("C5", "E5", "G5", "C6")):
            self.audio.play(
                Sound.bell(note=note, duration=0.75),
                at=self.clock.time + idx * 0.08,
                volume=0.88,
                force=True,
            )
        self.timeline.after(2.0, lambda: self.finish(f"win_ball_{num}"))

    def _trigger_fail(self) -> None:
        if self.outcome is not None:
            return
        self.outcome = "fail"
        self.status_hud.text = f"ALL {self.max_balls} BALLS FROZEN INSIDE!"
        self.status_hud.color = Color.CORAL
        self.banner.text = "FAILED!"
        self.banner.color = Color.CORAL
        self.banner.visible = True
        self.ring.color = "#FF4D6D"
        self.camera.shake(intensity=8.0, duration=0.22)

        for idx, note in enumerate(("E4", "Eb4", "D4", "C4")):
            self.audio.play(
                Sound.bass(note=note, duration=0.35),
                at=self.clock.time + idx * 0.12,
                volume=0.8,
                force=True,
            )
        self.timeline.after(2.0, lambda: self.finish("fail_all_balls_stuck"))

    def on_collision(self, event: CollisionEvent) -> None:
        if self.outcome is not None or event.phase != CollisionPhase.BEGIN:
            return
        ball = self.active_ball
        if ball is None or not event.involves(ball):
            return

        # Play next note of Twinkle, Twinkle, Little Star on every collision
        note = self.melody.next()
        self.note_hud.text = f"TWINKLE STAR  |  NOTE: {note}"
        pan = self.audio.pan_from_x(event.position[0], self.config.video.width * 0.5)
        vol = self.audio.volume_from_impulse(
            event.impulse, ref_impulse=650.0, min_vol=0.35, max_vol=0.9
        )

        allowed = int(ball.metadata["allowed_bounces"])
        done = int(ball.metadata["bounces_done"])

        if done < allowed:
            # Energetic bounce!
            ball.metadata["bounces_done"] = done + 1
            ball.metadata["idle_time"] = 0.0

            # Give an extra upward/energetic boost while keeping max speed controlled
            vx, vy = ball.velocity
            speed = math.hypot(vx, vy)
            if speed > self.max_ball_speed:
                scale = self.max_ball_speed / speed
                ball.velocity = (vx * scale, vy * scale)
            elif speed < 620.0 and speed > 1e-3:
                scale = 620.0 / speed
                ball.velocity = (vx * scale, vy * scale)

            if self.active_flash is not None:
                self.active_flash.trigger()
            self.ring_flash.trigger(color=ball.color)
            self.waves.trigger(event.position, color=ball.color)
            self.sparks.emit(event.position, count=14, color=ball.color, rng=self.rng)
            if event.impulse > 550.0:
                self.camera.shake(intensity=5.0, duration=0.12)

            self.audio.play(
                Sound.pluck(note=note, duration=0.42),
                at=event.time,
                volume=vol,
                pan=pan,
                entity_id=ball.id,
                force=True,
            )
            self._update_status_hud()
        else:
            # Final impact: play glass/chime freeze note, stick to wall, and gray out!
            self.audio.play(
                Sound.glass(note=note, duration=0.45),
                at=event.time,
                volume=max(0.55, vol),
                pan=pan,
                entity_id=ball.id,
                force=True,
            )
            self.waves.trigger(event.position, color="#9AA4BD", max_radius=95.0, duration=0.25)
            self._freeze_active_ball(event.position)

    def update(self, dt: float) -> None:
        if self.outcome is not None or self.active_ball is None:
            return

        ball = self.active_ball
        cx, cy = self.ring.position
        dx = ball.position[0] - cx
        dy = ball.position[1] - cy
        dist = math.hypot(dx, dy)

        if not ball.metadata["has_entered"]:
            # Mark ball as having dropped cleanly into the interior of the circle
            if dist < self.ring_radius - self.ball_radius * 1.1:
                ball.metadata["has_entered"] = True
            return

        # Once inside and having bounced at least once, escaping out the top opening WINS!
        if ball.metadata["bounces_done"] >= 1 and dist > self.ring_radius + self.ball_radius * 0.65:
            self._trigger_win(ball)
            return

        # Safety guard: if a ball somehow loses momentum near the bottom, freeze it
        if ball.speed < 25.0:
            ball.metadata["idle_time"] += dt
            if ball.metadata["idle_time"] > 1.2:
                self._freeze_active_ball(ball.position)
        else:
            ball.metadata["idle_time"] = 0.0

    def draw(self, canvas: Canvas) -> None:
        # Draw crisp bounce-left number inside the active ball and index on frozen balls
        for frozen in self.frozen_balls:
            num = int(frozen.metadata["number"])
            canvas.draw_text(
                str(num),
                frozen.position,
                font_size=18,
                color="#B8C2D8",
                opacity=0.75,
            )

        if self.active_ball is not None and not self.active_ball.metadata.get("frozen"):
            allowed = int(self.active_ball.metadata["allowed_bounces"])
            done = int(self.active_ball.metadata["bounces_done"])
            remaining = max(0, allowed - done)
            label = "0" if allowed == 0 else str(remaining)
            canvas.draw_text(
                label,
                self.active_ball.position,
                font_size=22,
                color="#080810",
            )
