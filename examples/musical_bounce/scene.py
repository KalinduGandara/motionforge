"""Example 4: Musical Bounce — collision-triggered melodies, multi-instrument profiles, stereo reverb."""

from __future__ import annotations

from motionforge import (
    Circle,
    CollisionEvent,
    CollisionPhase,
    Color,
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


class MusicalBounce(Scene):
    name = "Musical Bounce"

    def setup(self) -> None:
        default_notes = [
            "C4",
            "E4",
            "G4",
            "B4",
            "C5",
            "B4",
            "G4",
            "E4",
            "A3",
            "C4",
            "E4",
            "A4",
            "B4",
            "A4",
            "E4",
            "C4",
            "F3",
            "A3",
            "C4",
            "E4",
            "G4",
            "E4",
            "C4",
            "A3",
            "G3",
            "B3",
            "D4",
            "G4",
            "A4",
            "G4",
            "D4",
            "B3",
        ]
        notes = self.params.get("notes", default_notes)
        self.melody = Melody(notes, loop=True)
        self.bass_melody = Melody(["C3", "A2", "F2", "G2"], loop=True)
        self.note_hits = 0

        self.chamber = self.world.add(
            Ring(
                radius=435.0,
                thickness=6.0,
                color="#6C7BFF",
                restitution=1.0,
            )
        )
        self.chamber.add_effect(Glow(radius=22.0, intensity=0.55, color="#5060FF"))

        # Three balls with distinct musical timbres (pluck, bell, glass)
        specs = [
            ("lead", (-120.0, -140.0), (260.0, -190.0), 20.0, Color.CYAN, "pluck"),
            ("chime", (110.0, -80.0), (-240.0, -210.0), 18.0, Color.MAGENTA, "bell"),
            ("sparkle", (0.0, 90.0), (190.0, -310.0), 15.0, Color.GOLD, "glass"),
        ]
        self.balls = {}
        self.flashes = {}
        for tag, pos, vel, rad, col, profile in specs:
            b = self.world.add(
                Circle(
                    radius=rad,
                    position=pos,
                    velocity=vel,
                    color=col,
                    restitution=1.0,
                    tags={"musical_ball", tag},
                    metadata={"profile": profile},
                )
            )
            b.add_effect(Glow(radius=24.0, intensity=0.85))
            b.add_effect(Trail(length=28, opacity=0.62, sample_every=2))
            fl = Flash(duration=0.14, color=Color.WHITE, intensity=0.85)
            b.add_effect(fl)
            self.balls[b.id] = b
            self.flashes[b.id] = fl

        self.fx = self.world.add(ParticleEmitter(layer=RenderLayer.PARTICLES))
        self.sparks = ParticleBurst(max_particles=500, default_count=12)
        self.waves = Shockwave(start_radius=8.0, max_radius=120.0, duration=0.4)
        self.fx.add_effect(self.sparks)
        self.fx.add_effect(self.waves)

        self.now_playing = self.world.add(
            Text("NOTE: —", position=(0.0, -590.0), font_size=46, color="#E2E8FF")
        )

        self.events.subscribe(CollisionEvent, self.on_collision)

    def on_collision(self, event: CollisionEvent) -> None:
        if event.phase != CollisionPhase.BEGIN:
            return

        # Identify which musical ball triggered the event
        ball = None
        if event.entity_a is not None and event.entity_a.id in self.balls:
            ball = event.entity_a
        elif event.entity_b is not None and event.entity_b.id in self.balls:
            ball = event.entity_b
        if ball is None:
            return

        self.note_hits += 1
        note = self.melody.next()
        profile = ball.metadata.get("profile", "pluck")
        pan = self.audio.pan_from_x(event.position[0], self.config.video.width * 0.5)
        vol = self.audio.volume_from_impulse(
            event.impulse, ref_impulse=650.0, min_vol=0.32, max_vol=0.85
        )

        if profile == "bell":
            snd = Sound.bell(note=note, duration=0.65)
        elif profile == "glass":
            snd = Sound.glass(note=note, duration=0.45)
        else:
            snd = Sound.pluck(note=note, duration=0.42)

        scheduled = self.audio.play(
            snd,
            at=event.time,
            volume=vol,
            pan=pan,
            entity_id=ball.id,
            impulse=event.impulse,
        )
        if scheduled is not None:
            self.now_playing.text = f"NOTE: {note}  ({profile.upper()})"
            self.flashes[ball.id].trigger()
            self.waves.trigger(event.position, color=ball.color)
            self.sparks.emit(event.position, count=10, color=ball.color, rng=self.rng)

            # Deep bass harmonic anchor every 8 notes
            if self.note_hits % 8 == 1:
                bass_note = self.bass_melody.next()
                self.audio.play(
                    Sound.bass(note=bass_note, duration=0.35),
                    at=event.time,
                    volume=0.55,
                    pan=0.0,
                    force=True,
                )
