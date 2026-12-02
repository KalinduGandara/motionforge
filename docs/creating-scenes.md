# Creating Scenes

This guide walks through building a complete 2D physics animation with synchronized audio in a single Python file.

> **Coordinate System**: `(0, 0)` is the center of the canvas. `+X` points right, `+Y` points down (matching gravity `[0, 980]`), and 1 world unit equals 1 pixel at `camera.zoom == 1.0`.

---

## 1. Create a Scene Subclass

Import everything you need from the top-level `motionforge` package:

```python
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
    Trail,
)


class NeonBounce(Scene):
    name = "Neon Bounce"

    def setup(self) -> None:
        ...
```

## 2. Add Objects to the World

```python
        self.ring = self.world.add(
            Ring(radius=420, thickness=6, color=Color.WHITE, restitution=1.0)
        )
        self.ball = self.world.add(
            Circle(
                radius=22,
                position=(0, -80),
                velocity=(300, -160),
                color=Color.CYAN,
                restitution=1.0,
            )
        )
```

Available factories: `Circle`, `Ring`, `Arc`, `Rectangle`, `Polygon`, `Line`, `Text`, `Sprite`, `ParticleEmitter`, and `CustomDrawable`.

## 3. Configure Physics

Configure gravity, restitution, and backend (`custom` or `pymunk`) in a sibling `config.yaml`:

```yaml
physics:
  backend: custom
  gravity: [0, 980]
  restitution: 1.0
```

For custom non-physics mathematical motion, pass `body_type=BodyType.NONE` and update `entity.position` directly in `update(dt)`.

## 4. Handle Collisions Safely

Subscribe to `CollisionEvent` in `setup()` and filter on `CollisionPhase.BEGIN` so sustained contact does not spam audio or particles:

```python
        self.melody = Melody(["C4", "E4", "G4", "B4", "C5"], loop=True)
        self.events.subscribe(CollisionEvent, self.on_collision)

    def on_collision(self, event: CollisionEvent) -> None:
        if event.phase != CollisionPhase.BEGIN or not event.involves(self.ball):
            return
        self.ball.radius = min(self.ball.radius + 4, 340)
```

Adding or removing entities inside `on_collision` is queued safely and applied deterministically right after event dispatch.

## 5. Add Visual Effects

Attach reusable neon effects directly to entities:

```python
        self.ball.add_effect(Glow(radius=28, intensity=0.9))
        self.ball.add_effect(Trail(length=32, opacity=0.7))
        self.flash = Flash(duration=0.14)
        self.ball.add_effect(self.flash)

        fx = self.world.add(ParticleEmitter(layer=RenderLayer.PARTICLES))
        self.sparks = ParticleBurst(max_particles=400)
        self.waves = Shockwave(max_radius=130)
        fx.add_effect(self.sparks)
        fx.add_effect(self.waves)
```

Trigger them inside `on_collision`:

```python
        self.flash.trigger()
        self.waves.trigger(event.position, color=self.ball.color)
        self.sparks.emit(event.position, count=16, color=self.ball.color, rng=self.rng)
```

## 6. Generate Synchronized Sound

Pass `at=event.time` so offline rendering places the sound at the exact sample `round(event.time * sample_rate)`:

```python
        pan = self.audio.pan_from_x(event.position[0], self.config.video.width * 0.5)
        self.audio.play(
            Sound.pluck(note=self.melody.next(), duration=0.4),
            at=event.time,
            volume=0.8,
            pan=pan,
            entity_id=self.ball.id,
        )
```

## 7. Schedule Animations and Early Completion

Use `self.timeline` (driven strictly by simulation time, never wall-clock timers):

```python
        self.timeline.tween(self.ring, "thickness", 14.0, duration=1.5, easing="ease_in_out")
        self.timeline.after(20.0, lambda: self.finish("done"))
```

## 8. Export the Final Video

```bash
motionforge preview neon_bounce/scene.py
motionforge render neon_bounce/scene.py --output output/neon_bounce.mp4
```
