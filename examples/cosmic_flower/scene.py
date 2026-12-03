"""Cosmic Flower — a line between Earth and Venus every few days draws a five-petal rose."""

from __future__ import annotations

import math

from motionforge import BodyType, Canvas, Circle, Color, Glow, Ring, Scene, Sound, Text, Trail

# Real orbital periods (days) and mean distances (AU).
PLANETS = {
    "earth": (365.256, 1.000, "#3FA9FF"),
    "venus": (224.701, 0.723, "#FFC857"),
    "mars": (686.980, 1.524, "#FF5A3C"),
    "mercury": (87.969, 0.387, "#B9B9C8"),
    "jupiter": (4332.59, 5.203, "#E3A86B"),
}


class CosmicFlower(Scene):
    name = "Cosmic Flower"

    def setup(self) -> None:
        outer_name = str(self.params.get("outer", "earth"))
        inner_name = str(self.params.get("inner", "venus"))
        self.years = float(self.params.get("years", 8.0))
        self.line_every = float(self.params.get("line_every_days", 3.0))
        intro = float(self.params.get("intro_seconds", 2.0))
        draw_seconds = float(self.params.get("draw_seconds", 18.0))
        orbit_px = float(self.params.get("outer_orbit_px", 450.0))

        self.p_out, a_out, c_out = PLANETS[outer_name]
        self.p_in, a_in, c_in = PLANETS[inner_name]
        self.r_out = orbit_px
        self.r_in = orbit_px * a_in / a_out
        self.intro = intro
        self.total_days = self.years * 365.256
        self.days_per_sec = self.total_days / draw_seconds
        # Inner planet laps the outer one once per synodic period: one "kiss" per petal.
        self.synodic = 1.0 / (1.0 / self.p_in - 1.0 / self.p_out)

        for r in (self.r_out, self.r_in):
            self.world.add(Ring(radius=r, thickness=1.5, color="#2A2F52", body_type=BodyType.NONE))
        sun = self.world.add(Circle(radius=22.0, color="#FFF4C2", body_type=BodyType.NONE))
        sun.add_effect(Glow(radius=60.0, intensity=0.9, color="#FFB347"))

        self.outer = self.world.add(Circle(radius=16.0, color=c_out, body_type=BodyType.NONE))
        self.outer.add_effect(Glow(radius=26.0, intensity=0.8, color=c_out))
        self.outer.add_effect(Trail(length=30, opacity=0.5, sample_every=2))
        self.inner = self.world.add(Circle(radius=13.0, color=c_in, body_type=BodyType.NONE))
        self.inner.add_effect(Glow(radius=24.0, intensity=0.8, color=c_in))
        self.inner.add_effect(Trail(length=30, opacity=0.5, sample_every=2))

        self.lines: list[tuple[tuple[float, float], tuple[float, float], str]] = []
        self.next_line_day = 0.0
        self.next_kiss_day = self.synodic * 0.5  # start at opposition, first kiss half a lap in
        self.kisses = 0
        self.done = False

        title = f"{outer_name.upper()} + {inner_name.upper()}"
        self.world.add(Text(title, position=(0.0, -820.0), font_size=64, color="#FFFFFF"))
        self.caption = self.world.add(
            Text(
                f"a line every {self.line_every:g} days",
                position=(0.0, -745.0),
                font_size=38,
                color="#9AA6D8",
            )
        )
        self.clock_text = self.world.add(
            Text("YEAR 0.0", position=(0.0, 700.0), font_size=48, color="#D8E2FF")
        )
        self.petals = self.world.add(Text("", position=(0.0, 770.0), font_size=40, color=c_in))
        self._place(0.0)

    def _angle(self, period: float, day: float, phase: float) -> float:
        # Planets orbit counter-clockwise on screen (screen +Y is down, so negate).
        return -(math.tau * day / period + phase)

    def _place(self, day: float) -> tuple[tuple[float, float], tuple[float, float]]:
        # Start at opposition so the first petal grows in from the edge.
        ao = self._angle(self.p_out, day, 0.0)
        ai = self._angle(self.p_in, day, math.pi)
        po = (math.cos(ao) * self.r_out, math.sin(ao) * self.r_out)
        pi = (math.cos(ai) * self.r_in, math.sin(ai) * self.r_in)
        self.outer.position = po
        self.inner.position = pi
        return po, pi

    def update(self, dt: float) -> None:
        t = self.clock.time - self.intro
        if t < 0.0 or self.done:
            return
        day = min(self.total_days, t * self.days_per_sec)

        while self.next_line_day <= day:
            d = self.next_line_day
            po, pi = self._place(d)
            hue = 0.55 + 0.45 * d / self.total_days
            self.lines.append((po, pi, Color.from_hsv(hue, 0.65, 1.0)))
            self.next_line_day += self.line_every

        while self.next_kiss_day <= day:
            # Exact simulation time of this conjunction, so the chime lands on the petal tip.
            at = self.intro + self.next_kiss_day / self.days_per_sec
            self.kisses += 1
            self.petals.text = f"PETAL {self.kisses}"
            note = ("E4", "G4", "A4", "C5", "D5", "E5", "G5", "A5")[(self.kisses - 1) % 8]
            self.audio.play(Sound.bell(note=note, duration=1.4), at=at, volume=0.45, force=True)
            self.next_kiss_day += self.synodic

        self._place(day)
        self.clock_text.text = f"YEAR {day / 365.256:4.1f}"

        if day >= self.total_days:
            self.done = True
            self.caption.text = f"{self.years:g} years later..."
            for note in ("A3", "E4", "A4", "C#5", "E5"):
                self.audio.play(Sound.glass(note=note, duration=2.5), volume=0.3, force=True)

    def draw(self, canvas: Canvas) -> None:
        for p0, p1, col in self.lines:
            canvas.draw_line(p0, p1, color=col, thickness=1.4, opacity=0.55)
        if not self.done and self.clock.time >= self.intro:
            canvas.draw_line(
                self.outer.position, self.inner.position, color="#FFFFFF", thickness=2.5
            )
