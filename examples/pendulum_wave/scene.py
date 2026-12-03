"""Pendulum Wave — pendulums with tuned periods drift from a line into waves, chaos, and back."""

from __future__ import annotations

import math

from motionforge import (
    NEON_PALETTE,
    BodyType,
    Circle,
    Glow,
    Line,
    Scale,
    Scene,
    Sound,
    Text,
    Trail,
)


class PendulumWave(Scene):
    name = "Pendulum Wave"

    def setup(self) -> None:
        self.count = int(self.params.get("pendulums", 15))
        self.cycle = float(self.params.get("cycle_seconds", 30.0))
        base_swings = int(self.params.get("base_swings", 20))
        self.amplitude = float(self.params.get("amplitude", 0.42))
        longest = float(self.params.get("longest_length", 1150.0))
        self.pivot = (0.0, float(self.params.get("pivot_y", -720.0)))

        notes = Scale.pentatonic("C3", octaves=3).notes
        # Pendulum k completes (base_swings + k) swings per cycle, so all line up again at
        # t = cycle. Length follows real physics: L ∝ 1 / f².
        self.freqs = [(base_swings + k) / self.cycle for k in range(self.count)]
        f0 = self.freqs[0]
        self.lengths = [longest * (f0 / f) ** 2 for f in self.freqs]
        self.notes = [notes[k % len(notes)] for k in range(self.count)]

        self.rods = []
        self.bobs = []
        for k in range(self.count):
            color = NEON_PALETTE[k % len(NEON_PALETTE)]
            rod = self.world.add(
                Line(
                    start=self.pivot,
                    end=self.pivot,
                    thickness=2.0,
                    color="#3A4066",
                    body_type=BodyType.NONE,
                )
            )
            bob = self.world.add(
                Circle(radius=18.0, position=self.pivot, color=color, body_type=BodyType.NONE)
            )
            bob.add_effect(Glow(radius=22.0, intensity=0.8, color=color))
            bob.add_effect(Trail(length=22, opacity=0.5, sample_every=2))
            self.rods.append(rod)
            self.bobs.append(bob)

        self.world.add(
            Circle(radius=10.0, position=self.pivot, color="#FFFFFF", body_type=BodyType.NONE)
        )
        self.timer = self.world.add(Text("", position=(0.0, -820.0), font_size=44, color="#9AA6D8"))
        self._place(0.0)

    def _angle(self, k: int, t: float) -> float:
        return self.amplitude * math.cos(math.tau * self.freqs[k] * t)

    def _place(self, t: float) -> None:
        px, py = self.pivot
        for k in range(self.count):
            th = self._angle(k, t)
            end = (px + self.lengths[k] * math.sin(th), py + self.lengths[k] * math.cos(th))
            self.rods[k].end = end
            self.bobs[k].position = end

    def update(self, dt: float) -> None:
        t1 = self.clock.time
        t0 = t1 - dt
        self._place(t1)
        self.timer.text = f"{t1 % self.cycle:4.1f}s"

        # One note each time a pendulum reaches its right-hand extreme (t = m / f).
        # Exact crossing times are computed, so audio is sample-accurate, not tick-quantised.
        for k, f in enumerate(self.freqs):
            m_end = math.floor(t1 * f)
            if m_end >= 1 and m_end > math.floor(t0 * f):
                at = m_end / f
                pan = max(-0.8, min(0.8, (k / (self.count - 1)) * 1.6 - 0.8))
                self.audio.play(
                    Sound.pluck(note=self.notes[k], duration=0.4),
                    at=at,
                    volume=0.22,
                    pan=pan,
                    force=True,
                )
