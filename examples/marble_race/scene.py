"""Example 7: Marble Race — multi-marble physics race, obstacles, leader HUD, winner fanfare."""

from __future__ import annotations

import math

from motionforge import (
    BodyType,
    BoundaryCrossedEvent,
    Circle,
    CollisionEvent,
    CollisionPhase,
    Color,
    Entity,
    Glow,
    Line,
    ParticleBurst,
    ParticleEmitter,
    Rectangle,
    RenderLayer,
    Scale,
    Scene,
    Shockwave,
    Sound,
    Text,
    Trail,
)


class MarbleRace(Scene):
    name = "Marble Race"

    def setup(self) -> None:
        self.finish_y = float(self.params.get("finish_y", 740.0))
        track_half_w = float(self.params.get("track_half_width", 430.0))

        self.marbles: list[Entity] = []
        self.finished_order: list[Entity] = []
        self.winner_announced = False
        self.peg_notes = Scale.pentatonic("C4", octaves=2).notes
        self.peg_hits = 0

        # Side walls & top funnel
        wall_col = "#3C4668"
        self.world.add(
            Line(
                start=(-track_half_w, -820.0),
                end=(-track_half_w, 820.0),
                thickness=8.0,
                color=wall_col,
            )
        )
        self.world.add(
            Line(
                start=(track_half_w, -820.0),
                end=(track_half_w, 820.0),
                thickness=8.0,
                color=wall_col,
            )
        )
        self.world.add(
            Line(
                start=(-track_half_w, 820.0),
                end=(track_half_w, 820.0),
                thickness=10.0,
                color=wall_col,
            )
        )

        # Slanted baffles creating alternating zig-zag lanes
        baffles = [
            ((-160.0, -470.0), 360.0, 18.0, math.radians(17.0)),
            ((160.0, -240.0), 360.0, 18.0, math.radians(-17.0)),
            ((-150.0, 20.0), 340.0, 18.0, math.radians(16.0)),
            ((150.0, 250.0), 340.0, 18.0, math.radians(-16.0)),
        ]
        for pos, w, h, rot in baffles:
            baffle = self.world.add(
                Rectangle(
                    width=w,
                    height=h,
                    position=pos,
                    rotation=rot,
                    color="#4D6298",
                    restitution=0.72,
                    friction=0.08,
                    tags={"obstacle"},
                )
            )
            baffle.add_effect(Glow(radius=8.0, intensity=0.25, color="#6A85D8"))

        # Two spinning kinematic paddles in the middle section
        for px, py, w_vel in ((0.0, -110.0, 2.2), (0.0, 380.0, -2.5)):
            spinner = self.world.add(
                Rectangle(
                    width=220.0,
                    height=16.0,
                    position=(px, py),
                    angular_velocity=w_vel,
                    color="#FF9F1C",
                    body_type=BodyType.KINEMATIC,
                    restitution=0.95,
                    tags={"spinner"},
                )
            )
            spinner.add_effect(Glow(radius=12.0, intensity=0.4, color="#FF9F1C"))

        # Staggered Pachinko-style pegs
        peg_rows = [
            (-590.0, 5),
            (-355.0, 6),
            (135.0, 6),
            (530.0, 7),
            (620.0, 6),
        ]
        for row_y, count in peg_rows:
            span = track_half_w * 1.55
            for i in range(count):
                frac = (i + 0.5) / count - 0.5
                px = frac * span
                self.world.add(
                    Circle(
                        radius=12.0,
                        position=(px, row_y),
                        color="#8AA4FF",
                        body_type=BodyType.STATIC,
                        restitution=0.85,
                        tags={"peg"},
                    )
                )

        # Glowing finish line (visual + logical crossing trigger)
        finish_line = self.world.add(
            Line(
                start=(-track_half_w + 10.0, self.finish_y),
                end=(track_half_w - 10.0, self.finish_y),
                thickness=6.0,
                color=Color.LIME,
                body_type=BodyType.NONE,
                layer=RenderLayer.WORLD_GEOMETRY,
            )
        )
        finish_line.add_effect(Glow(radius=10.0, intensity=0.35, color=Color.LIME))
        self.world.add(
            Text("FINISH", position=(0.0, self.finish_y + 32.0), font_size=26, color=Color.LIME)
        )

        # Spawn 6 named competing marbles with slight seeded X/velocity jitter
        racers = [
            ("CYAN", Color.CYAN),
            ("MAGENTA", Color.MAGENTA),
            ("LIME", Color.LIME),
            ("GOLD", Color.GOLD),
            ("VIOLET", Color.VIOLET),
            ("CORAL", Color.CORAL),
        ]
        for idx, (racer_name, col) in enumerate(racers):
            base_x = -250.0 + idx * 100.0 + float(self.rng.uniform(-14.0, 14.0))
            vx = float(self.rng.uniform(-55.0, 55.0))
            marble = self.world.add(
                Circle(
                    radius=20.0,
                    position=(base_x, -740.0),
                    velocity=(vx, 0.0),
                    color=col,
                    mass=1.0,
                    restitution=0.78,
                    friction=0.05,
                    tags={"marble"},
                    metadata={"racer": racer_name, "finished": False},
                )
            )
            marble.add_effect(Glow(radius=18.0, intensity=0.7, color=col))
            marble.add_effect(Trail(length=22, opacity=0.55, sample_every=2))
            self.marbles.append(marble)

        self.fx = self.world.add(ParticleEmitter(layer=RenderLayer.PARTICLES))
        self.confetti = ParticleBurst(
            max_particles=800,
            default_count=60,
            speed_range=(120.0, 480.0),
            life_range=(0.5, 1.3),
        )
        self.waves = Shockwave(start_radius=12.0, max_radius=180.0, duration=0.45)
        self.fx.add_effect(self.confetti)
        self.fx.add_effect(self.waves)

        self.leader_hud = self.world.add(
            Text("LEADER: —", position=(0.0, -860.0), font_size=40, color="#FFFFFF")
        )
        self.banner = self.world.add(
            Text("", position=(0.0, -70.0), font_size=64, color=Color.GOLD, visible=False)
        )

        self.events.subscribe(CollisionEvent, self.on_collision)

    def on_collision(self, event: CollisionEvent) -> None:
        if event.phase != CollisionPhase.BEGIN:
            return
        if not (event.involves("marble") and (event.involves("peg") or event.involves("spinner"))):
            return
        if event.impulse < 35.0:
            return

        self.peg_hits += 1
        note = self.peg_notes[self.peg_hits % len(self.peg_notes)]
        pan = self.audio.pan_from_x(event.position[0], self.config.video.width * 0.5)
        vol = self.audio.volume_from_impulse(
            event.impulse, ref_impulse=500.0, min_vol=0.16, max_vol=0.55
        )
        self.audio.play(
            Sound.pluck(note=note, duration=0.22),
            at=event.time,
            volume=vol,
            pan=pan,
            entity_id=getattr(event.entity_a, "id", None),
            impulse=event.impulse,
        )

    def update(self, dt: float) -> None:
        # Track real-time race leader (highest Y = furthest down the track)
        ranked = sorted(self.marbles, key=lambda m: m.position[1], reverse=True)
        if ranked and not self.winner_announced:
            lead = ranked[0]
            self.leader_hud.text = f"LEADER: {lead.metadata['racer']}"
            self.leader_hud.color = lead.color

        for marble in self.marbles:
            if marble.metadata["finished"]:
                continue
            if marble.position[1] + marble.radius >= self.finish_y:
                marble.metadata["finished"] = True
                self.finished_order.append(marble)
                self.events.publish(
                    BoundaryCrossedEvent(
                        time=self.clock.time,
                        tick=self.clock.tick,
                        entity=marble,
                        boundary="finish_line",
                        position=marble.position,
                        direction="downward",
                    )
                )

                if not self.winner_announced:
                    self.winner_announced = True
                    winner_name = marble.metadata["racer"]
                    self.leader_hud.text = f"WINNER: {winner_name}!"
                    self.leader_hud.color = marble.color
                    self.banner.text = f"{winner_name} WINS!"
                    self.banner.color = marble.color
                    self.banner.visible = True

                    self.confetti.emit(marble.position, count=85, color=marble.color, rng=self.rng)
                    self.waves.trigger(marble.position, color=marble.color)
                    self.camera.shake(intensity=9.0, duration=0.22)

                    # Victory arpeggio fanfare
                    for idx, note in enumerate(("C5", "E5", "G5", "C6")):
                        self.audio.play(
                            Sound.bell(note=note, duration=0.7),
                            at=self.clock.time + idx * 0.08,
                            volume=0.85,
                            force=True,
                        )
                    self.timeline.after(2.2, lambda name=winner_name: self.finish(f"winner:{name}"))
