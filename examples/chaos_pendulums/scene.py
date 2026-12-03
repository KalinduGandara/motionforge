"""Chaos Pendulums — 100 double pendulums start 0.00001° apart, fly apart, then rewind."""

from __future__ import annotations

import math

import numpy as np

from motionforge import Canvas, Color, Scale, Scene, Sound, Text

G = 9.81


def _derivs(state: np.ndarray) -> np.ndarray:
    """Equal-mass, equal-length double pendulum (unit mass, unit length).

    state rows: theta1, theta2, omega1, omega2. Angles are measured from straight down.
    """
    t1, t2, w1, w2 = state
    d = t1 - t2
    den = 3.0 - np.cos(2.0 * d)
    a1 = (
        -3.0 * G * np.sin(t1)
        - G * np.sin(t1 - 2.0 * t2)
        - 2.0 * np.sin(d) * (w2 * w2 + w1 * w1 * np.cos(d))
    ) / den
    a2 = (2.0 * np.sin(d) * (2.0 * w1 * w1 + 2.0 * G * np.cos(t1) + w2 * w2 * np.cos(d))) / den
    return np.stack([w1, w2, a1, a2])


class ChaosPendulums(Scene):
    name = "Chaos Pendulums"

    def setup(self) -> None:
        self.count = int(self.params.get("pendulums", 100))
        spread_deg = float(self.params.get("spread_degrees", 1e-5))
        start_deg = float(self.params.get("start_degrees", 125.0))
        self.arm_px = float(self.params.get("arm_length", 230.0))
        self.speed = float(self.params.get("time_scale", 1.0))
        self.rewind_at = float(self.params.get("rewind_at", 13.0))
        self.rewind_speed = int(self.params.get("rewind_speed", 2))
        self.pivot = (0.0, float(self.params.get("pivot_y", -120.0)))
        self.trail_len = int(self.params.get("trail_length", 14))

        start = math.radians(start_deg)
        offsets = np.arange(self.count) * math.radians(spread_deg)
        self.state = np.zeros((4, self.count))
        self.state[0] = start + offsets
        self.state[1] = start

        self.colors = [Color.from_hsv(k / self.count, 0.85, 1.0) for k in range(self.count)]
        # One voice per 10th pendulum: in sync they ring as one chord, in chaos they scatter.
        notes = Scale.pentatonic("C4", octaves=2).notes
        self.voices = {k: notes[i % len(notes)] for i, k in enumerate(range(0, self.count, 10))}

        self.history: list[np.ndarray] = [self.state[:2].copy()]
        self.tips: list[np.ndarray] = []
        self.mode = "forward"
        self.rewind_index = 0
        self.milestone = 0

        self.title = self.world.add(
            Text(f"{self.count} PENDULUMS", position=(0.0, -800.0), font_size=64, color="#FFFFFF")
        )
        self.sub = self.world.add(
            Text(
                f"each {spread_deg:.5f}° apart",
                position=(0.0, -730.0),
                font_size=38,
                color="#9AA6D8",
            )
        )
        self.status = self.world.add(Text("", position=(0.0, 720.0), font_size=48, color="#FFD166"))

    # --- simulation -------------------------------------------------------------------------

    def _rk4(self, h: float) -> None:
        s = self.state
        k1 = _derivs(s)
        k2 = _derivs(s + 0.5 * h * k1)
        k3 = _derivs(s + 0.5 * h * k2)
        k4 = _derivs(s + h * k3)
        self.state = s + (h / 6.0) * (k1 + 2.0 * k2 + 2.0 * k3 + k4)

    def _spread_deg(self, angles: np.ndarray) -> float:
        """Largest disagreement, in degrees, between any two pendulums on either arm."""
        return float(math.degrees(np.max(np.ptp(angles, axis=1))))

    def update(self, dt: float) -> None:
        prev = self.history[-1] if self.mode == "forward" else self._rewind_frame()

        if self.mode == "forward":
            self._rk4(dt * self.speed)
            angles = self.state[:2].copy()
            self.history.append(angles)
            if self.clock.time >= self.rewind_at:
                self.mode = "rewind"
                self.rewind_index = len(self.history) - 1
                self.status.text = "<< REWINDING"
                self.status.color = "#00F5FF"
                self.audio.play(Sound.whoosh(duration=0.6), at=self.clock.time, volume=0.6)
        elif self.mode == "rewind":
            self.rewind_index = max(0, self.rewind_index - self.rewind_speed)
            angles = self._rewind_frame()
            if self.rewind_index == 0:
                self.mode = "done"
                self.status.text = "BACK TO ONE"
                self.status.color = "#B8FF00"
                for note in ("C4", "E4", "G4", "C5"):
                    self.audio.play(Sound.bell(note=note, duration=1.6), volume=0.35, force=True)
        else:
            angles = self.history[0]

        self._record_tips(angles)
        self._play_crossings(prev, angles)
        self._update_status(angles)

    def _rewind_frame(self) -> np.ndarray:
        return self.history[self.rewind_index]

    def _update_status(self, angles: np.ndarray) -> None:
        if self.mode != "forward":
            return
        spread = self._spread_deg(angles)
        # Announce each tenfold growth in disagreement between the outermost pendulums.
        while spread > 1e-3 * (10.0**self.milestone) and self.milestone < 4:
            self.milestone += 1
            if self.milestone >= 1:
                self.status.text = f"spread: {spread:.3g}°"
                self.audio.play(
                    Sound.glass(note=60 + self.milestone * 2, duration=0.4),
                    volume=0.3,
                    force=True,
                )
        if spread > 90.0:
            self.status.text = "CHAOS"
            self.status.color = "#FF2A85"

    def _record_tips(self, angles: np.ndarray) -> None:
        if self.clock.tick % 4 != 0:
            return
        self.tips.append(self._points(angles)[1])
        if len(self.tips) > self.trail_len:
            self.tips.pop(0)

    def _play_crossings(self, prev: np.ndarray, cur: np.ndarray) -> None:
        # A voice plucks when its upper arm swings through straight down.
        for k, note in self.voices.items():
            a0 = math.remainder(float(prev[0, k]), math.tau)
            a1 = math.remainder(float(cur[0, k]), math.tau)
            if a0 * a1 < 0.0 and abs(a0 - a1) < math.pi:
                pan = max(-0.8, min(0.8, math.sin(a1) * 4.0))
                self.audio.play(
                    Sound.pluck(note=note, duration=0.35),
                    volume=0.14,
                    pan=pan,
                    force=True,
                )

    # --- drawing ----------------------------------------------------------------------------

    def _points(self, angles: np.ndarray) -> tuple[np.ndarray, np.ndarray]:
        px, py = self.pivot
        L = self.arm_px
        x1 = px + L * np.sin(angles[0])
        y1 = py + L * np.cos(angles[0])
        x2 = x1 + L * np.sin(angles[1])
        y2 = y1 + L * np.cos(angles[1])
        return np.stack([x1, y1]), np.stack([x2, y2])

    def draw(self, canvas: Canvas) -> None:
        if self.mode == "forward":
            angles = self.history[-1]
        elif self.mode == "rewind":
            angles = self._rewind_frame()
        else:
            angles = self.history[0]
        (x1, y1), (x2, y2) = self._points(angles)

        n_tips = len(self.tips)
        for k in range(self.count):
            col = self.colors[k]
            if n_tips > 1:
                pts = [(float(t[0, k]), float(t[1, k])) for t in self.tips]
                canvas.draw_polyline(pts, color=col, thickness=2.0, opacity=0.35)
            p1 = (float(x1[k]), float(y1[k]))
            p2 = (float(x2[k]), float(y2[k]))
            canvas.draw_line(self.pivot, p1, color=col, thickness=2.0, opacity=0.55)
            canvas.draw_line(p1, p2, color=col, thickness=2.0, opacity=0.55)
            canvas.draw_circle(p2, 7.0, color=col, opacity=0.9)
        canvas.draw_circle(self.pivot, 9.0, color="#FFFFFF")
