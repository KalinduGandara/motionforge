"""Example: Goldberg Race — four marbles race down a tall multi-stage machine.

The machine is about 9000 world units tall. The camera scrolls down, following the
leading marble. Stages, top to bottom:

1. Starting gate (trapdoor release after a countdown)
2. Zigzag ramps
3. Spinner field
4. Seesaw cascade
5. Timed hopper doors
6. Spinning wheels
7. Peg field with kicker bumpers
8. Steep zigzag
9. Hammer alley
10. Final chute and finish line
"""

from __future__ import annotations

import math

import numpy as np

from motionforge import (
    BodyType,
    Canvas,
    Circle,
    CollisionEvent,
    CollisionPhase,
    Color,
    Entity,
    Flash,
    Glow,
    Line,
    ParticleBurst,
    ParticleEmitter,
    Rectangle,
    RenderLayer,
    Scene,
    Shockwave,
    Sound,
    Text,
    Trail,
    registry,
)

HALF_W = 500.0
SCREEN_W = 1080.0
SCREEN_H = 1920.0

WALL_COL = "#36406A"
RAMP_COL = "#5A74C8"
MECH_COL = "#FF9F1C"
SEESAW_COL = "#C77DFF"
DOOR_COL = "#FF4D6D"
PEG_COL = "#8AA4FF"

RACERS = (
    ("CYAN", Color.CYAN),
    ("MAGENTA", Color.MAGENTA),
    ("LIME", Color.LIME),
    ("GOLD", Color.GOLD),
)


# material -> (base frequency Hz, max volume)
MATERIALS: dict[str, tuple[float, float]] = {
    "rail": (1150.0, 0.45),
    "wood": (240.0, 0.55),
    "metal": (1650.0, 0.4),
    "peg": (2100.0, 0.35),
    "glass": (3400.0, 0.5),
    "rubber": (130.0, 0.6),
}

# material -> (mode ratios, mode amplitudes, mode decay rates /s, click cutoff Hz, click level)
_MODES: dict[str, tuple[tuple[float, ...], tuple[float, ...], tuple[float, ...], float, float]] = {
    "rail": ((1.0, 2.4, 4.1), (0.5, 0.3, 0.15), (60.0, 85.0, 120.0), 5000.0, 0.6),
    "wood": ((1.0, 2.6, 4.3), (0.7, 0.3, 0.15), (35.0, 55.0, 80.0), 2500.0, 0.5),
    "metal": ((1.0, 1.52, 2.43, 3.6), (0.4, 0.3, 0.2, 0.1), (18.0, 24.0, 32.0, 45.0), 7000.0, 0.4),
    "peg": ((1.0, 2.9), (0.6, 0.25), (70.0, 110.0), 6000.0, 0.5),
    "glass": ((1.0, 2.2, 3.7), (0.5, 0.3, 0.15), (110.0, 150.0, 200.0), 9000.0, 0.7),
    "rubber": ((1.0,), (0.9,), (25.0,), 1200.0, 0.4),
}


def marble_impact(
    *, frequency: float, duration: float, sample_rate: int, material: str = "rail"
) -> np.ndarray:
    """Short modal impact: a filtered noise click plus a few fast-decaying resonances."""
    ratios, amps, decays, click_cutoff, click_level = _MODES.get(material, _MODES["rail"])
    n = max(8, int(duration * sample_rate))
    t = np.arange(n, dtype=np.float64) / sample_rate
    sig = np.zeros(n, dtype=np.float64)
    nyquist = sample_rate * 0.45
    # Rubber thumps glide down in pitch; hard materials hold pitch.
    glide = 1.0 + 0.6 * np.exp(-40.0 * t) if material == "rubber" else 1.0
    for ratio, amp, decay in zip(ratios, amps, decays, strict=True):
        f = frequency * ratio
        if f >= nyquist:
            continue
        phase = np.cumsum(math.tau * f * glide / sample_rate)
        sig += amp * np.sin(phase) * np.exp(-decay * t)
    # Deterministic noise burst (fixed seed per material), low-passed in the frequency domain.
    noise = np.random.default_rng(len(material) * 7919).standard_normal(n)
    freqs = np.fft.rfftfreq(n, d=1.0 / sample_rate)
    spectrum = np.fft.rfft(noise) / np.sqrt(1.0 + (freqs / click_cutoff) ** 4)
    click = np.fft.irfft(spectrum, n=n)
    click /= max(1e-9, float(np.max(np.abs(click))))
    sig += click_level * click * np.exp(-350.0 * t)
    sig /= max(1e-9, float(np.max(np.abs(sig))))
    return sig.astype(np.float32)


class GoldbergRace(Scene):
    name = "Goldberg Race"

    # ------------------------------------------------------------------ setup

    def setup(self) -> None:
        p = self.params
        self.ball_radius = float(p.get("ball_radius", 18.0))
        self.release_time = float(p.get("release_time", 2.0))
        self.hopper_period = float(p.get("hopper_period", 3.2))
        self.hopper_open = float(p.get("hopper_open", 1.0))
        self.spinner_speed = float(p.get("spinner_speed", 2.2))
        self.wheel_speed = float(p.get("wheel_speed", 1.7))
        self.bumper_kick = float(p.get("bumper_kick", 520.0))
        self.camera_lead = float(p.get("camera_lead", 380.0))

        registry.register_sound("marble_impact", marble_impact)

        # Sliding doors: (entity, closed_x, open_x, group)
        self.doors: list[tuple[Entity, float, float, str]] = []
        # Vertical hammers: (entity, x, mid_y, amplitude, omega, phase)
        self.hammers: list[tuple[Entity, float, float, float, float, float]] = []
        self.door_open: dict[str, bool] = {"start": False, "hopper": False}

        self._build_walls()
        self._build_start_gate(y=300.0)
        self._zigzag(y_top=430.0, count=4, length=860.0, angle_deg=14.0, spacing=290.0)
        self._build_spinners()
        self._funnel(y_top=2420.0, y_bottom=2700.0, gap=60.0)
        self._build_seesaws()
        self._funnel(y_top=3600.0, y_bottom=3900.0, gap=70.0)
        self._build_hopper_doors(y=3915.0)
        self._build_wheels()
        self._build_peg_field()
        self._funnel(y_top=5920.0, y_bottom=6180.0, gap=60.0)
        self._zigzag(y_top=6300.0, count=4, length=820.0, angle_deg=18.0, spacing=280.0)
        self._build_hammer_alley()
        self._build_finish()

        self.world_bottom = 9060.0
        self.camera.position = (0.0, SCREEN_H * 0.5)
        self.cam_y = SCREEN_H * 0.5

        self._spawn_racers(y=300.0 - 8.0 - self.ball_radius - 1.0)

        self.fx = self.world.add(ParticleEmitter(layer=RenderLayer.PARTICLES))
        self.sparks = ParticleBurst(
            max_particles=900,
            default_count=14,
            speed_range=(90.0, 380.0),
            life_range=(0.25, 0.8),
        )
        self.waves = Shockwave(start_radius=10.0, max_radius=150.0, duration=0.4)
        self.fx.add_effect(self.sparks)
        self.fx.add_effect(self.waves)

        self.countdown = self.world.add(
            Text("", position=(0.0, 140.0), font_size=110, color="#FFFFFF")
        )
        for i, label in enumerate(("3", "2", "1")):
            self.timeline.after(
                self.release_time - 1.5 + i * 0.5,
                lambda s=label: self._countdown_tick(s, final=False),
            )
        self.timeline.after(self.release_time, lambda: self._countdown_tick("GO!", final=True))

        self.events.subscribe(CollisionEvent, self.on_collision)

    # --------------------------------------------------------------- builders

    def _wall(
        self,
        start: tuple[float, float],
        end: tuple[float, float],
        *,
        thickness: float = 14.0,
        color: str = RAMP_COL,
    ) -> Entity:
        return self.world.add(
            Line(
                start=start,
                end=end,
                thickness=thickness,
                color=color,
                restitution=0.4,
                friction=0.12,
                tags={"track"},
            )
        )

    def _build_walls(self) -> None:
        for x in (-HALF_W, HALF_W):
            self._wall((x, -60.0), (x, 9060.0), thickness=12.0, color=WALL_COL)

    def _build_start_gate(self, y: float) -> None:
        self._wall((-210.0, y - 130.0), (-210.0, y + 6.0), thickness=10.0, color=WALL_COL)
        self._wall((210.0, y - 130.0), (210.0, y + 6.0), thickness=10.0, color=WALL_COL)
        for closed_x, open_x in ((-102.0, -330.0), (102.0, 330.0)):
            door = self.world.add(
                Rectangle(
                    width=200.0,
                    height=16.0,
                    position=(closed_x, y),
                    color=DOOR_COL,
                    body_type=BodyType.KINEMATIC,
                    restitution=0.2,
                    friction=0.0,
                    tags={"door"},
                )
            )
            door.add_effect(Glow(radius=10.0, intensity=0.35, color=DOOR_COL))
            self.doors.append((door, closed_x, open_x, "start"))
        self.world.add(
            Text("GOLDBERG GRAND PRIX", position=(0.0, 385.0), font_size=50, color=Color.GOLD)
        )

    def _zigzag(
        self, *, y_top: float, count: int, length: float, angle_deg: float, spacing: float
    ) -> None:
        """Alternating ramps; each one starts flush against a side wall and drops off the other."""
        theta = math.radians(angle_deg)
        dx = length * math.cos(theta)
        dy = length * math.sin(theta)
        for i in range(count):
            y = y_top + i * spacing
            if i % 2 == 0:
                start, end = (-HALF_W, y), (-HALF_W + dx, y + dy)
            else:
                start, end = (HALF_W, y), (HALF_W - dx, y + dy)
            self._wall(start, end, thickness=16.0)

    def _funnel(self, *, y_top: float, y_bottom: float, gap: float) -> None:
        self._wall((-HALF_W, y_top), (-gap, y_bottom))
        self._wall((HALF_W, y_top), (gap, y_bottom))

    def _spinner(self, center: tuple[float, float], radius: float, omega: float, arms: int) -> None:
        for k in range(arms):
            bar = self.world.add(
                Rectangle(
                    width=radius * 2.0,
                    height=14.0,
                    position=center,
                    rotation=k * math.pi / arms,
                    angular_velocity=omega,
                    color=MECH_COL,
                    body_type=BodyType.KINEMATIC,
                    restitution=0.6,
                    friction=0.2,
                    tags={"spinner"},
                )
            )
            bar.add_effect(Glow(radius=10.0, intensity=0.3, color=MECH_COL))
        self.world.add(
            Circle(radius=14.0, position=center, color="#FFFFFF", body_type=BodyType.NONE)
        )

    def _build_spinners(self) -> None:
        w = self.spinner_speed
        self._spinner((-300.0, 1700.0), 130.0, w, 2)
        self._spinner((120.0, 1900.0), 140.0, -w, 2)
        self._spinner((-180.0, 2150.0), 130.0, w, 2)
        self._spinner((270.0, 2300.0), 120.0, -w, 2)
        for x, y in ((330.0, 1720.0), (-120.0, 1820.0), (400.0, 2060.0), (-400.0, 2000.0)):
            self._peg(x, y, 12.0)

    def _seesaw(self, center: tuple[float, float], length: float, tilt: float) -> None:
        cx, cy = center
        plank = self.world.add(
            Rectangle(
                width=length,
                height=16.0,
                position=center,
                rotation=tilt,
                color=SEESAW_COL,
                body_type=BodyType.DYNAMIC,
                mass=4.0,
                restitution=0.2,
                friction=0.6,
                tags={"seesaw"},
            )
        )
        plank.add_effect(Glow(radius=10.0, intensity=0.3, color=SEESAW_COL))
        pivot = self.world.add(
            Circle(
                radius=10.0,
                position=center,
                color="#FFFFFF",
                body_type=BodyType.STATIC,
                is_sensor=True,
                tags={"pivot"},
            )
        )
        add_pivot = getattr(self.physics, "add_pivot_joint", None)
        if add_pivot is not None:
            add_pivot(plank, pivot, center)
        # End stoppers limit the tilt to roughly 14 degrees.
        stop_dx = length * 0.5 - 30.0
        for sx in (-stop_dx, stop_dx):
            self._peg(cx + sx, cy + 8.0 + stop_dx * 0.25 + 12.0, 9.0, tag="stopper")

    def _build_seesaws(self) -> None:
        self._seesaw((0.0, 2900.0), 380.0, float(self.rng.uniform(-0.08, 0.08)))
        self._seesaw((-290.0, 3200.0), 300.0, 0.12)
        self._seesaw((290.0, 3200.0), 300.0, -0.12)
        self._seesaw((0.0, 3470.0), 360.0, float(self.rng.uniform(-0.08, 0.08)))

    def _build_hopper_doors(self, y: float) -> None:
        for closed_x, open_x in ((-52.0, -180.0), (52.0, 180.0)):
            door = self.world.add(
                Rectangle(
                    width=104.0,
                    height=14.0,
                    position=(closed_x, y),
                    color=DOOR_COL,
                    body_type=BodyType.KINEMATIC,
                    restitution=0.2,
                    friction=0.0,
                    tags={"door"},
                )
            )
            door.add_effect(Glow(radius=10.0, intensity=0.4, color=DOOR_COL))
            self.doors.append((door, closed_x, open_x, "hopper"))

    def _build_wheels(self) -> None:
        w = self.wheel_speed
        self._spinner((0.0, 4150.0), 150.0, w, 3)
        self._spinner((-260.0, 4460.0), 150.0, -w, 3)
        self._spinner((260.0, 4460.0), 150.0, w, 3)
        self._spinner((0.0, 4780.0), 170.0, -w, 3)

    def _peg(self, x: float, y: float, r: float, tag: str = "peg") -> Entity:
        return self.world.add(
            Circle(
                radius=r,
                position=(x, y),
                color=PEG_COL,
                body_type=BodyType.STATIC,
                restitution=0.7,
                friction=0.05,
                tags={tag},
            )
        )

    def _build_peg_field(self) -> None:
        bumpers = [(-240.0, 5250.0), (240.0, 5250.0), (0.0, 5560.0)]
        for bx, by in bumpers:
            bumper = self.world.add(
                Circle(
                    radius=36.0,
                    position=(bx, by),
                    color="#FF5C8A",
                    body_type=BodyType.STATIC,
                    restitution=0.9,
                    tags={"bumper"},
                )
            )
            bumper.add_effect(Glow(radius=22.0, intensity=0.6, color="#FF5C8A"))
            flash = Flash(duration=0.15)
            bumper.add_effect(flash)
            bumper.metadata["flash"] = flash
        for row in range(9):
            y = 5000.0 + row * 105.0
            offset = 60.0 if row % 2 else 0.0
            x = -420.0 + offset
            while x <= 420.0:
                if all(math.hypot(x - bx, y - by) > 85.0 for bx, by in bumpers):
                    self._peg(x, y, 10.0)
                x += 120.0

    def _build_hammer_alley(self) -> None:
        slope = 0.3
        y0 = 7520.0

        def floor_y(x: float) -> float:
            return y0 + slope * (x + HALF_W)

        self._wall((-HALF_W, y0), (380.0, floor_y(380.0)), thickness=16.0)
        amp = 90.0
        for i, hx in enumerate((-220.0, 40.0, 280.0)):
            # Lowest hammer face stays 55 units above the floor so marbles always pass under.
            lowest_bottom = floor_y(hx + 35.0) - 8.0 - 55.0
            mid_y = lowest_bottom - 60.0 - amp
            omega = 3.2
            phase = i * 2.1
            hammer = self.world.add(
                Rectangle(
                    width=70.0,
                    height=120.0,
                    position=(hx, mid_y + amp * math.sin(phase)),
                    color=MECH_COL,
                    body_type=BodyType.KINEMATIC,
                    restitution=0.5,
                    tags={"hammer"},
                )
            )
            hammer.add_effect(Glow(radius=12.0, intensity=0.35, color=MECH_COL))
            self.hammers.append((hammer, hx, mid_y, amp, omega, phase))
        # Final long ramp back to the left.
        theta = math.radians(14.0)
        self._wall((HALF_W, 7900.0), (-380.0, 7900.0 + 880.0 * math.tan(theta)), thickness=16.0)

    def _build_finish(self) -> None:
        self._funnel(y_top=8200.0, y_bottom=8470.0, gap=55.0)
        self._wall((-55.0, 8470.0), (-55.0, 8780.0), thickness=12.0)
        self._wall((55.0, 8470.0), (55.0, 8780.0), thickness=12.0)
        self.finish_y = 8700.0
        line = self.world.add(
            Line(
                start=(-48.0, self.finish_y),
                end=(48.0, self.finish_y),
                thickness=6.0,
                color=Color.LIME,
                body_type=BodyType.NONE,
            )
        )
        line.add_effect(Glow(radius=10.0, intensity=0.5, color=Color.LIME))
        self.world.add(
            Text("FINISH", position=(-120.0, self.finish_y), font_size=34, color=Color.LIME)
        )
        self._wall((-HALF_W, 8900.0), (0.0, 9000.0), thickness=16.0, color=WALL_COL)
        self._wall((HALF_W, 8900.0), (0.0, 9000.0), thickness=16.0, color=WALL_COL)

    def _spawn_racers(self, y: float) -> None:
        self.balls: list[Entity] = []
        self.finish_order: list[Entity] = []
        for idx, (racer, col) in enumerate(RACERS):
            x = -135.0 + idx * 90.0 + float(self.rng.uniform(-6.0, 6.0))
            ball = self.world.add(
                Circle(
                    radius=self.ball_radius,
                    position=(x, y),
                    color=col,
                    body_type=BodyType.DYNAMIC,
                    mass=1.0,
                    restitution=0.45,
                    friction=0.15,
                    tags={"ball"},
                    metadata={
                        "racer": racer,
                        "finished": False,
                        "finish_time": 0.0,
                        "anchor": (x, y),
                        "anchor_time": 0.0,
                    },
                )
            )
            ball.add_effect(Glow(radius=18.0, intensity=0.75, color=col))
            ball.add_effect(Trail(length=24, opacity=0.55, sample_every=2))
            self.balls.append(ball)

    # ---------------------------------------------------------------- events

    def _countdown_tick(self, label: str, *, final: bool) -> None:
        self.countdown.text = label
        if final:
            self.countdown.color = Color.LIME
            self.door_open["start"] = True
            self.timeline.after(1.0, lambda: setattr(self.countdown, "visible", False))

    def on_collision(self, event: CollisionEvent) -> None:
        if event.phase != CollisionPhase.BEGIN or not event.involves("ball"):
            return
        a, b = event.entity_a, event.entity_b
        ball = a if a is not None and "ball" in a.tags else b
        other = b if ball is a else a
        if ball is None or other is None:
            return
        tags = other.tags
        pan = self.audio.pan_from_x(event.position[0], SCREEN_W * 0.5)

        if "bumper" in tags:
            nx = ball.position[0] - other.position[0]
            ny = ball.position[1] - other.position[1]
            d = math.hypot(nx, ny) or 1.0
            vx, vy = ball.velocity
            ball.velocity = (vx + nx / d * self.bumper_kick, vy + ny / d * self.bumper_kick)
            flash = other.metadata.get("flash")
            if flash is not None:
                flash.trigger()
            self.waves.trigger(event.position, color=other.color)
            self.sparks.emit(event.position, count=18, color=ball.color, rng=self.rng)
            self._play_impact("rubber", event, ball, pan, min_impulse=0.0)
            return

        if "pivot" in tags:
            return
        if "spinner" in tags or "hammer" in tags:
            material = "metal"
            if event.impulse > 150.0:
                self.sparks.emit(event.position, count=8, color=ball.color, rng=self.rng)
        elif "seesaw" in tags or "door" in tags:
            material = "wood"
        elif "peg" in tags or "stopper" in tags:
            material = "peg"
        elif "ball" in tags:
            material = "glass"
        else:
            material = "rail"
        self._play_impact(material, event, ball, pan)

    def _play_impact(
        self,
        material: str,
        event: CollisionEvent,
        ball: Entity,
        pan: float,
        *,
        min_impulse: float = 45.0,
    ) -> None:
        """Play a short physical impact; loudness follows how hard the marble hit."""
        impulse = max(event.impulse, 0.0)
        if impulse < min_impulse and material != "rubber":
            return
        base_freq, max_vol = MATERIALS[material]
        strength = min(1.0, (impulse / 900.0) ** 0.7) if material != "rubber" else 0.8
        # Small pitch variation (quantized so synthesized waveforms are cached).
        jitter = 1.0 + 0.035 * int(self.rng.integers(-2, 3))
        self.audio.play(
            Sound.custom(
                "marble_impact",
                frequency=base_freq * jitter,
                duration=0.3,
                material=material,
            ),
            at=event.time,
            volume=max(0.04, max_vol * strength),
            pan=pan * 0.7,
            entity_id=ball.id,
            impulse=impulse,
        )

    # ---------------------------------------------------------------- update

    def update(self, dt: float) -> None:
        t = self.clock.time
        self._update_hopper(t)
        self._update_doors()
        self._update_hammers(t)
        self._update_balls(t)
        self._update_camera(dt)

    def _update_hopper(self, t: float) -> None:
        if t < self.release_time:
            return
        phase = (t - self.release_time) % self.hopper_period
        is_open = phase >= self.hopper_period - self.hopper_open
        self.door_open["hopper"] = is_open

    def _update_doors(self) -> None:
        for door, closed_x, open_x, group in self.doors:
            target = open_x if self.door_open[group] else closed_x
            vx = max(-900.0, min(900.0, (target - door.position[0]) * 14.0))
            if abs(vx) < 1.0:
                vx = 0.0
            if door.velocity != (vx, 0.0):
                door.velocity = (vx, 0.0)

    def _update_hammers(self, t: float) -> None:
        for hammer, _hx, mid_y, amp, omega, phase in self.hammers:
            arg = omega * t + phase
            target = mid_y + amp * math.sin(arg)
            vy = amp * omega * math.cos(arg) + (target - hammer.position[1]) * 8.0
            hammer.velocity = (0.0, vy)

    def _update_balls(self, t: float) -> None:
        for ball in self.balls:
            meta = ball.metadata
            if meta["finished"]:
                continue
            if ball.position[1] >= self.finish_y:
                self._on_finish(ball, t)
                continue
            # Anti-stall: if a marble barely moves for 3 s, the machine gives it a jolt.
            ax, ay = meta["anchor"]
            if math.hypot(ball.position[0] - ax, ball.position[1] - ay) > 40.0:
                meta["anchor"] = ball.position
                meta["anchor_time"] = t
            elif t > self.release_time + 1.0 and t - meta["anchor_time"] > 3.0:
                ball.velocity = (float(self.rng.uniform(-220.0, 220.0)), -260.0)
                self.sparks.emit(ball.position, count=20, color=ball.color, rng=self.rng)
                meta["anchor_time"] = t

    def _on_finish(self, ball: Entity, t: float) -> None:
        ball.metadata["finished"] = True
        ball.metadata["finish_time"] = t - self.release_time
        self.finish_order.append(ball)
        place = len(self.finish_order)
        self.waves.trigger(ball.position, color=ball.color)
        self.sparks.emit(
            ball.position, count=60 if place == 1 else 25, color=ball.color, rng=self.rng
        )
        if place == 1:
            self.camera.shake(intensity=8.0, duration=0.25)
        if place == len(self.balls):
            self.timeline.after(3.5, lambda: self.finish("race_complete"))

    def _update_camera(self, dt: float) -> None:
        racing = [b for b in self.balls if not b.metadata["finished"]] or self.balls
        lead_y = max(b.position[1] for b in racing)
        lo = SCREEN_H * 0.5
        hi = self.world_bottom - SCREEN_H * 0.5
        target = max(lo, min(hi, lead_y - self.camera_lead))
        smoothed = self.cam_y + (target - self.cam_y) * (1.0 - math.exp(-3.0 * dt))
        self.cam_y = max(self.cam_y, smoothed)  # Never scroll back up.
        self.camera.position = (0.0, self.cam_y)

    # ------------------------------------------------------------------ HUD

    def _ranking(self) -> list[Entity]:
        racing = sorted(
            (b for b in self.balls if not b.metadata["finished"]),
            key=lambda b: b.position[1],
            reverse=True,
        )
        return self.finish_order + racing

    def draw(self, canvas: Canvas) -> None:
        cx, cy = self.camera.position
        left = cx - SCREEN_W * 0.5
        top = cy - SCREEN_H * 0.5

        def at(sx: float, sy: float) -> tuple[float, float]:
            return (left + sx, top + sy)

        # Leaderboard panel (top-left).
        canvas.draw_rect(at(175.0, 175.0), 320.0, 270.0, color="#05060D", opacity=0.72)
        canvas.draw_text("RACE", at(40.0, 60.0), font_size=34, color="#FFFFFF", align="left")
        for i, ball in enumerate(self._ranking()):
            meta = ball.metadata
            suffix = f"  {meta['finish_time']:.2f}s" if meta["finished"] else ""
            canvas.draw_text(
                f"{i + 1}. {meta['racer']}{suffix}",
                at(40.0, 115.0 + i * 50.0),
                font_size=32,
                color=ball.color,
                align="left",
            )

        # Race clock (top-right).
        race_t = max(0.0, self.clock.time - self.release_time)
        canvas.draw_text(
            f"{race_t:5.1f}s",
            at(SCREEN_W - 40.0, 60.0),
            font_size=40,
            color="#FFFFFF",
            align="right",
        )

        # Progress minimap (right edge).
        bar_x, bar_top, bar_bot = SCREEN_W - 30.0, 140.0, SCREEN_H - 140.0
        canvas.draw_line(at(bar_x, bar_top), at(bar_x, bar_bot), color="#2A3050", thickness=6.0)
        span = bar_bot - bar_top

        def to_bar(world_y: float) -> float:
            frac = max(0.0, min(1.0, world_y / self.finish_y))
            return bar_top + frac * span

        canvas.draw_line(
            at(bar_x - 14.0, bar_bot), at(bar_x + 14.0, bar_bot), color=Color.LIME, thickness=4.0
        )
        view_top, view_bot = to_bar(top), to_bar(top + SCREEN_H)
        canvas.draw_line(
            at(bar_x, view_top), at(bar_x, view_bot), color="#6A7AB8", thickness=10.0, opacity=0.6
        )
        for ball in self.balls:
            canvas.draw_circle(at(bar_x, to_bar(ball.position[1])), 9.0, color=ball.color)

        if len(self.finish_order) == len(self.balls):
            winner = self.finish_order[0]
            canvas.draw_text(
                f"{winner.metadata['racer']} WINS!",
                at(SCREEN_W * 0.5, 560.0),
                font_size=84,
                color=winner.color,
            )
