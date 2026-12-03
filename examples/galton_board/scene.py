"""Galton Board — hundreds of random balls bounce through pegs and stack into a bell curve."""

from __future__ import annotations

import math
from dataclasses import dataclass

from motionforge import NEON_PALETTE, Canvas, Color, Scale, Scene, Sound, Text


@dataclass
class Ball:
    spawn: float
    steps: list[int]  # 0 = left, 1 = right at each peg row
    bin: int
    slot: int
    color: str
    land_time: float = 0.0
    landed: bool = False


class GaltonBoard(Scene):
    name = "Galton Board"

    def setup(self) -> None:
        self.rows = int(self.params.get("rows", 12))
        self.total = int(self.params.get("balls", 320))
        self.drop_every = float(self.params.get("drop_every", 0.055))
        self.hop_time = float(self.params.get("hop_time", 0.085))
        self.spacing = float(self.params.get("peg_spacing", 66.0))
        self.row_h = float(self.params.get("row_height", 50.0))
        self.ball_r = float(self.params.get("ball_radius", 8.5))
        self.top_y = float(self.params.get("top_y", -640.0))
        self.floor_y = float(self.params.get("floor_y", 820.0))
        self.per_row = int(self.params.get("balls_per_stack_row", 3))
        self.gravity = 2400.0

        self.bins = self.rows + 1
        self.bin_counts = [0] * self.bins
        self.landed_counts = [0] * self.bins
        notes = Scale.pentatonic("A3", octaves=3).notes
        mid = self.bins // 2
        # Centre bin plays the root; notes rise toward both edges so the curve is audible.
        self.bin_notes = [notes[min(len(notes) - 1, abs(b - mid) * 2)] for b in range(self.bins)]

        self.pegs: list[tuple[float, float]] = []
        for r in range(self.rows):
            for c in range(r + 1):
                self.pegs.append(self._peg_pos(r, c))
        self.peg_flash = [0.0] * len(self.pegs)

        self.balls: list[Ball] = []
        self.spawned = 0
        self.landed = 0
        self.curve_t = -1.0

        self.counter = self.world.add(
            Text(f"0 / {self.total}", position=(0.0, -780.0), font_size=44, color="#9AA6D8")
        )
        self.title = self.world.add(
            Text("EVERY BOUNCE IS 50/50", position=(0.0, -850.0), font_size=54, color="#FFFFFF")
        )
        self.verdict = self.world.add(
            Text("", position=(0.0, 880.0), font_size=56, color="#FFD166")
        )

    # --- geometry ---------------------------------------------------------------------------

    def _peg_pos(self, r: int, c: int) -> tuple[float, float]:
        return ((c - r / 2.0) * self.spacing, self.top_y + r * self.row_h)

    def _bin_x(self, b: int) -> float:
        return (b - self.rows / 2.0) * self.spacing

    def _slot_pos(self, b: int, slot: int) -> tuple[float, float]:
        d = self.ball_r * 2.0
        row, col = divmod(slot, self.per_row)
        stagger = (row % 2) * self.ball_r * 0.5
        x = self._bin_x(b) + (col - (self.per_row - 1) / 2.0) * d + stagger - self.ball_r * 0.25
        y = self.floor_y - self.ball_r - row * d * 0.92
        return x, y

    def _ball_pos(self, ball: Ball, t: float) -> tuple[float, float]:
        local = t - ball.spawn
        hop = self.hop_time
        # Drop from above the first peg.
        if local < hop:
            s = local / hop
            x, y = self._peg_pos(0, 0)
            return x, y - self.row_h * (1.0 - s * s) - self.ball_r
        local -= hop
        k = int(local // hop)
        if k < self.rows:
            s = (local - k * hop) / hop
            col = sum(ball.steps[:k])
            x0, y0 = self._peg_pos(k, col)
            nxt = col + ball.steps[k]
            if k + 1 < self.rows:
                x1, y1 = self._peg_pos(k + 1, nxt)
            else:
                x1, y1 = self._bin_x(nxt), y0 + self.row_h
            # A small hop off each peg, then down to the next one.
            x = x0 + (x1 - x0) * s
            y = y0 + (y1 - y0) * s * s - 4.0 * 14.0 * s * (1.0 - s)
            return x, y - self.ball_r
        # Free fall into the bin.
        local -= self.rows * hop
        sx, sy = self._bin_x(ball.bin), self.top_y + self.rows * self.row_h - self.ball_r
        tx, ty = self._slot_pos(ball.bin, ball.slot)
        y = min(ty, sy + 0.5 * self.gravity * local * local)
        frac = min(1.0, (y - sy) / max(1.0, ty - sy))
        return sx + (tx - sx) * frac, y

    # --- simulation -------------------------------------------------------------------------

    def _spawn(self, at: float) -> None:
        steps = [int(self.py_rng.random() < 0.5) for _ in range(self.rows)]
        b = sum(steps)
        slot = self.bin_counts[b]
        self.bin_counts[b] += 1
        ball = Ball(at, steps, b, slot, NEON_PALETTE[self.spawned % len(NEON_PALETTE)])
        fall_from = self.top_y + self.rows * self.row_h - self.ball_r
        fall_h = max(0.0, self._slot_pos(b, slot)[1] - fall_from)
        ball.land_time = (
            at + (self.rows + 1) * self.hop_time + math.sqrt(2.0 * fall_h / self.gravity)
        )
        self.balls.append(ball)
        self.spawned += 1

    def update(self, dt: float) -> None:
        t = self.clock.time
        while self.spawned < self.total and self.spawned * self.drop_every <= t:
            self._spawn(self.spawned * self.drop_every)

        for i in range(len(self.peg_flash)):
            self.peg_flash[i] = max(0.0, self.peg_flash[i] - dt * 5.0)

        for ball in self.balls:
            if ball.landed:
                continue
            local = t - ball.spawn - self.hop_time
            k = int(local // self.hop_time) if local >= 0 else -1
            prev_k = int((local - dt) // self.hop_time) if local - dt >= 0 else -1
            if 0 <= k < self.rows and k != prev_k:
                col = sum(ball.steps[:k])
                self.peg_flash[k * (k + 1) // 2 + col] = 1.0
            if t >= ball.land_time:
                ball.landed = True
                self.landed += 1
                self.landed_counts[ball.bin] += 1
                pan = max(-0.8, min(0.8, self._bin_x(ball.bin) / 450.0))
                self.audio.play(
                    Sound.pluck(note=self.bin_notes[ball.bin], duration=0.3),
                    at=ball.land_time,
                    volume=0.16,
                    pan=pan,
                    force=True,
                )

        self.counter.text = f"{self.landed} / {self.total}"
        if self.landed == self.total and self.curve_t < 0.0:
            self.curve_t = t
            self.title.text = "...BUT TOGETHER"
            self.verdict.text = "A PERFECT BELL CURVE"
            for note in ("A3", "C#4", "E4", "A4"):
                self.audio.play(Sound.bell(note=note, duration=2.0), at=t, volume=0.3, force=True)
        if self.curve_t >= 0.0 and t - self.curve_t > 3.5:
            self.finish("curve_shown")

    # --- drawing ----------------------------------------------------------------------------

    def _expected_curve(self) -> list[tuple[float, float]]:
        n = self.rows
        mean, sd = n / 2.0, math.sqrt(n) / 2.0
        d = self.ball_r * 2.0 * 0.92
        pts = []
        steps = 120
        for i in range(steps + 1):
            b = -0.5 + (n + 1) * i / steps
            dens = math.exp(-0.5 * ((b - mean) / sd) ** 2) / (sd * math.sqrt(math.tau))
            height = dens * self.total / self.per_row * d
            pts.append((self._bin_x(0) + b * self.spacing, self.floor_y - height))
        return pts

    def draw(self, canvas: Canvas) -> None:
        t = self.clock.time
        half = self.spacing / 2.0
        wall_top = self.top_y + self.rows * self.row_h + 10.0
        for b in range(self.bins + 1):
            x = self._bin_x(b) - half
            canvas.draw_line((x, wall_top), (x, self.floor_y), color="#2B3157", thickness=2.0)
        left, right = self._bin_x(0) - half, self._bin_x(self.rows) + half
        canvas.draw_line(
            (left, self.floor_y), (right, self.floor_y), color="#4A5280", thickness=3.0
        )

        for (px, py), f in zip(self.pegs, self.peg_flash, strict=True):
            if f > 0.0:
                canvas.draw_glow_circle(
                    (px, py), 6.0, "#00F5FF", glow_radius=18.0, intensity=0.6 * f
                )
            canvas.draw_circle((px, py), 5.0, color=Color.lerp("#5A6390", "#FFFFFF", f))

        for ball in self.balls:
            landed = ball.landed
            pos = self._slot_pos(ball.bin, ball.slot) if landed else self._ball_pos(ball, t)
            canvas.draw_circle(pos, self.ball_r, color=ball.color)

        if self.curve_t >= 0.0:
            reveal = min(1.0, (t - self.curve_t) / 1.2)
            pts = self._expected_curve()
            shown = pts[: max(2, int(len(pts) * reveal))]
            canvas.draw_polyline(shown, color="#FFFFFF", thickness=9.0, opacity=0.25)
            canvas.draw_polyline(shown, color="#FFD166", thickness=4.0, opacity=0.95)
