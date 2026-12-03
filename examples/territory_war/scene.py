"""Territory War — two balls fight over a tile grid; each ball converts enemy tiles it hits."""

from __future__ import annotations

import math

from motionforge import (
    BodyType,
    Circle,
    CollisionEvent,
    CollisionPhase,
    Entity,
    Glow,
    Line,
    ParticleBurst,
    ParticleEmitter,
    Rectangle,
    RenderLayer,
    Scale,
    Scene,
    Sound,
    Text,
    Trail,
)

WALL = 1
TEAMS = {
    "cyan": {"bit": 2, "ball": "#E9FDFF", "tile": "#13C8E8", "dark": "#0A5566"},
    "pink": {"bit": 4, "ball": "#FFF0F7", "tile": "#FF3D8B", "dark": "#6E1A3E"},
}


class TerritoryWar(Scene):
    name = "Territory War"

    def setup(self) -> None:
        self.grid = int(self.params.get("grid", 14))
        self.cell = float(self.params.get("cell_size", 60.0))
        self.speed = float(self.params.get("ball_speed", 900.0))
        ball_radius = float(self.params.get("ball_radius", 14.0))
        self.board_y = float(self.params.get("board_y", 80.0))

        half = self.grid * self.cell * 0.5
        top, bottom = self.board_y - half, self.board_y + half
        self.notes = {
            "cyan": Scale.pentatonic("C5", octaves=2).notes,
            "pink": Scale.pentatonic("C3", octaves=2).notes,
        }

        # Outer walls collide with every ball.
        corners = [(-half, top), (half, top), (half, bottom), (-half, bottom)]
        for i in range(4):
            self.world.add(
                Line(
                    start=corners[i],
                    end=corners[(i + 1) % 4],
                    thickness=6.0,
                    color="#FFFFFF",
                    restitution=1.0,
                    collision_group=WALL,
                )
            )

        # Tiles: left half cyan, right half pink. A tile's collision_group is its owner's bit,
        # and each ball's mask excludes its own team, so it only bounces off enemy tiles.
        self.counts = {"cyan": 0, "pink": 0}
        for row in range(self.grid):
            for col in range(self.grid):
                team = "cyan" if col < self.grid // 2 else "pink"
                x = -half + (col + 0.5) * self.cell
                y = top + (row + 0.5) * self.cell
                tile = self.world.add(
                    Rectangle(
                        width=self.cell - 2.0,
                        height=self.cell - 2.0,
                        position=(x, y),
                        color=TEAMS[team]["tile"],
                        body_type=BodyType.STATIC,
                        restitution=1.0,
                        friction=0.0,
                        layer=RenderLayer.BACKGROUND,
                        collision_group=TEAMS[team]["bit"],
                        tags={"tile"},
                    )
                )
                tile.metadata["team"] = team
                self.counts[team] += 1

        # Each ball starts inside its own territory, heading toward the enemy.
        self.balls: dict[str, Entity] = {}
        starts = {
            "cyan": (-half * 0.5, self.board_y - 90.0),
            "pink": (half * 0.5, self.board_y + 90.0),
        }
        angles = {"cyan": 0.37, "pink": math.pi + 0.37}
        for team, pos in starts.items():
            enemy = "pink" if team == "cyan" else "cyan"
            ang = angles[team]
            ball = self.world.add(
                Circle(
                    radius=ball_radius,
                    position=pos,
                    velocity=(math.cos(ang) * self.speed, math.sin(ang) * self.speed),
                    color=TEAMS[enemy]["tile"],
                    outline_color=TEAMS[team]["ball"],
                    outline_width=4.0,
                    restitution=1.0,
                    gravity_scale=0.0,
                    collision_group=TEAMS[team]["bit"],
                    collision_mask=WALL | TEAMS[enemy]["bit"],
                    layer=RenderLayer.ENTITIES,
                    tags={"ball"},
                )
            )
            ball.metadata["team"] = team
            ball.add_effect(Glow(radius=18.0, intensity=0.8, color=TEAMS[team]["ball"]))
            ball.add_effect(Trail(length=14, opacity=0.45, sample_every=2))
            self.balls[team] = ball

        self.fx = self.world.add(ParticleEmitter(layer=RenderLayer.PARTICLES))
        self.particles = ParticleBurst(max_particles=600, default_count=8)
        self.fx.add_effect(self.particles)

        # Score bar above the board (visual only, no physics).
        self.bar_y = top - 110.0
        self.bar_w = self.grid * self.cell
        self.bar_cyan = self.world.add(
            Rectangle(
                width=1.0,
                height=34.0,
                position=(0.0, self.bar_y),
                color=TEAMS["cyan"]["tile"],
                body_type=BodyType.NONE,
            )
        )
        self.bar_pink = self.world.add(
            Rectangle(
                width=1.0,
                height=34.0,
                position=(0.0, self.bar_y),
                color=TEAMS["pink"]["tile"],
                body_type=BodyType.NONE,
            )
        )
        self.score = self.world.add(
            Text("", position=(0.0, self.bar_y - 70.0), font_size=56, color="#FFFFFF")
        )
        self.title = self.world.add(
            Text("TERRITORY WAR", position=(0.0, top - 330.0), font_size=64, color="#FFFFFF")
        )
        self.result = self.world.add(
            Text("", position=(0.0, bottom + 140.0), font_size=72, color="#FFFFFF")
        )
        self.flips = 0
        self.finished = False
        self._refresh_hud()

        self.events.subscribe(CollisionEvent, self.on_collision)

    def _refresh_hud(self) -> None:
        total = self.counts["cyan"] + self.counts["pink"]
        w_c = self.bar_w * self.counts["cyan"] / total
        w_p = self.bar_w - w_c
        left = -self.bar_w * 0.5
        self.bar_cyan.width = max(1.0, w_c)
        self.bar_cyan.position = (left + w_c * 0.5, self.bar_y)
        self.bar_pink.width = max(1.0, w_p)
        self.bar_pink.position = (left + w_c + w_p * 0.5, self.bar_y)
        self.score.text = f"{self.counts['cyan']}  vs  {self.counts['pink']}"

    def update(self, dt: float) -> None:
        # Keep both balls at a constant speed so the fight never stalls.
        for ball in self.balls.values():
            vx, vy = ball.velocity
            s = math.hypot(vx, vy)
            if s > 1e-6 and abs(s - self.speed) > 1.0:
                ball.velocity = (vx / s * self.speed, vy / s * self.speed)

        if not self.finished and self.clock.time >= self.config.video.duration - 3.0:
            self.finished = True
            c, p = self.counts["cyan"], self.counts["pink"]
            if c == p:
                self.result.text = "DRAW!"
            else:
                winner = "cyan" if c > p else "pink"
                self.result.text = f"{winner.upper()} WINS!"
                self.result.color = TEAMS[winner]["tile"]
            self.camera.shake(intensity=8.0, duration=0.3)
            for i, note in enumerate(("C4", "G4", "C5", "E5")):
                self.audio.play(
                    Sound.bell(note=note, duration=1.4),
                    at=self.clock.time + i * 0.07,
                    volume=0.45,
                    force=True,
                )

    def on_collision(self, event: CollisionEvent) -> None:
        if event.phase != CollisionPhase.BEGIN:
            return
        a, b = event.entity_a, event.entity_b
        if a is None or b is None:
            return
        if a.has_tag("ball") and b.has_tag("tile"):
            ball, tile = a, b
        elif b.has_tag("ball") and a.has_tag("tile"):
            ball, tile = b, a
        else:
            return

        team = ball.metadata["team"]
        if tile.metadata["team"] == team:
            return
        enemy = tile.metadata["team"]
        tile.metadata["team"] = team
        tile.color = TEAMS[team]["tile"]
        tile.collision_group = TEAMS[team]["bit"]
        self.counts[team] += 1
        self.counts[enemy] -= 1
        self.flips += 1
        self._refresh_hud()

        self.particles.emit(tile.position, count=8, color=TEAMS[team]["tile"], rng=self.rng)
        notes = self.notes[team]
        note = notes[self.counts[team] % len(notes)]
        pan = self.audio.pan_from_x(event.position[0], self.config.video.width * 0.5)
        if team == "cyan":
            sound = Sound.pluck(note=note, duration=0.25)
        else:
            sound = Sound.pop(note=note, duration=0.12)
        self.audio.play(sound, at=event.time, volume=0.35, pan=pan, entity_id=ball.id)
