# Rendering & Visual Effects

## Rendering Backend

The default backend is `PygameRenderer` powered by **Pygame Community Edition** (`pygame-ce`).

- **Software Rendering**: Pygame CE renders on the CPU. MotionForge does **not** claim GPU shader acceleration on the Pygame backend. Instead, visual speed and polish come from vectorized NumPy radial glow generation, bounded LRU surface caching, font caching, gradient caching, and polygon-strip anti-aliased rings.
- **Future GPU Backends**: `Renderer` (`motionforge.rendering.backend.Renderer`) establishes a narrow boundary so a future `ModernGL` or headless GPU backend can be plugged in via `registry.register_renderer(...)` without modifying scene code.

## Layer Ordering

Entities render deterministically in `(entity.layer, entity.id)` order:

| `RenderLayer` | Value | Typical Use |
|---|---:|---|
| `BACKGROUND` | 0 | Backdrop art |
| `BACKGROUND_EFFECTS` | 10 | Ambient glow / grids |
| `WORLD_GEOMETRY` | 20 | Rings, walls, baffles, pegs |
| `ENTITIES` | 30 | Balls, marbles, polygons |
| `PARTICLES` | 40 | Sparks, confetti, emitters |
| `FOREGROUND_EFFECTS` | 50 | Shockwaves, foreground flashes |
| `HUD` | 60 | Score counters, winner banners |

Any integer layer value is accepted for fine-grained ordering.

## Built-In Neon Effects

- `Glow(radius=24, intensity=0.75, layers=3, color=None)`: Cached additive soft radial/ring glow.
- `Trail(length=30, width=None, color=None, opacity=0.65, sample_every=2, taper=True)`: Bounded fading motion trail.
- `ParticleBurst(max_particles=500, default_count=20, ...)`: Bounded deterministic spark/confetti pool (`emit(pos, count=..., color=..., rng=self.rng, ring_radius=...)`).
- `Flash(duration=0.16, color="#FFFFFF", intensity=0.85)`: Quadratic-decay impact flash (`flash.trigger()`).
- `Shockwave(start_radius=10, max_radius=140, duration=0.35)`: Expanding fading impact rings (`wave.trigger(pos, color=...)`).
- `ColorCycle(speed=0.2)`: Smooth HSV hue cycling driven by simulation `dt`.
- `PulseOutline(speed=4.0, amplitude=5.0)`: Oscillating halo ring.

## Camera & Safe Areas

All world-to-screen coordinate conversion lives exclusively in `Camera` (`self.camera`). Adjust `self.camera.position`, `self.camera.zoom`, or trigger deterministic `self.camera.shake(intensity=8.0, duration=0.18)`. Press `G` during `motionforge preview` to display vertical 9:16 social safe-area guides (never rendered into exported videos).
