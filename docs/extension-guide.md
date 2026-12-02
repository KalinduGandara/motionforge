# Extension Guide

MotionForge exposes clean protocols and an explicit `ExtensionRegistry` (`from motionforge import registry`) so you can add new capabilities without modifying the framework core.

---

## 1. Custom Visual Effect

Implement `update(entity, dt, rng)` and optional `render_pre(canvas, entity, alpha)` / `render_post(canvas, entity, alpha)`:

```python
from motionforge import registry

class CrosshairEffect:
    def update(self, entity, dt, rng=None):
        pass

    def render_post(self, canvas, entity, alpha=1.0):
        x, y = entity.interpolated_position(alpha)
        canvas.draw_line((x - 16, y), (x + 16, y), color="#FFFFFF", thickness=1.5)
        canvas.draw_line((x, y - 16), (x, y + 16), color="#FFFFFF", thickness=1.5)

registry.register_effect("crosshair", CrosshairEffect)
```

Attach it directly in any scene: `ball.add_effect(CrosshairEffect())`.

---

## 2. Custom Sound Generator

Register a vectorized NumPy generator returning a 1D `float32` array in `[-1.0, 1.0]`:

```python
import numpy as np
from motionforge import Sound, registry

def glass_bell_synth(*, frequency: float, duration: float, sample_rate: int, shimmer: float = 1.0):
    n = round(duration * sample_rate)
    t = np.arange(n, dtype=np.float32) / sample_rate
    sig = 0.6 * np.sin(2 * np.pi * frequency * t) + 0.3 * shimmer * np.sin(2 * np.pi * frequency * 2.76 * t)
    return (sig * np.exp(-6.0 * t)).astype(np.float32)

registry.register_sound("glass_bell", glass_bell_synth)

# Use in any scene without changing AudioScheduler:
self.audio.play(Sound.custom("glass_bell", frequency=520.0, duration=0.5, shimmer=0.8), at=event.time)
```

---

## 3. Custom Drawable Object

Use `CustomDrawable(draw_fn)` directly in a scene:

```python
from motionforge import CustomDrawable, RenderLayer

def draw_star(canvas, entity):
    canvas.draw_circle(entity.position, 14, color=entity.color)

self.world.add(CustomDrawable(draw_star, position=(0, 0), layer=RenderLayer.ENTITIES))
```

---

## 4. Custom Event Type

Subclass `Event`:

```python
from dataclasses import dataclass
from motionforge import Event

@dataclass(slots=True)
class RingShatteredEvent(Event):
    ring_index: int = 0
```

Publish with `self.events.publish(RingShatteredEvent(time=self.clock.time, tick=self.clock.tick, ring_index=2))` and subscribe via `self.events.subscribe(RingShatteredEvent, handler)`.

---

## 5. Custom Physics Backend

Implement the `PhysicsBackend` protocol (`add_entity`, `add_body`, `remove_body`, `update_body`, `step`, `get_state`, `sync_to_entities`, `collect_events`, `query_region`, `clear`) and register it:

```python
registry.register_physics("my_physics", lambda cfg, substeps=2: MyPhysicsBackend(cfg))
```

Then select `physics.backend: my_physics` in YAML or `--backend my_physics`.

---

## 6. Custom Renderer (e.g., Future ModernGL)

Implement the `Renderer` protocol (`begin_frame`, `render_world`, `get_canvas`, `end_frame`, `get_frame_rgb`, `get_frame_rgba`, `save_png`, `close`) and register it:

```python
registry.register_renderer("moderngl", lambda v_cfg, r_cfg, headless=True: ModernGLRenderer(v_cfg, r_cfg))
```

---

## 7. Custom Video Exporter & State Checkpointing

- Implement `VideoExporter` (`start`, `write_frame`, `finalize`, `abort`) and register via `registry.register_exporter("prores", ...)`.
- For future pickle-free state-based checkpointing, implement the `StateCheckpointable` protocol (`export_state() -> dict`, `restore_state(state: dict)`).
