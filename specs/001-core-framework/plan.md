# Architecture & Implementation Plan — 001 Core Framework

## 1. High-Level System Architecture

```mermaid
flowchart TD
    SceneDef["Scene Definition (.py / Module / Example)"] --> Loader["Scene Loader & Config Resolver"]
    YAML["Defaults + Preset + Scene YAML + CLI"] --> Loader
    Loader --> Runtime["Runtime Engine (Preview / Offline)"]

    subgraph SimLoop["Deterministic Simulation Engine"]
        Clock["SimulationClock (Integer Ticks + Rational Frame Schedule)"]
        Timeline["Animation Timeline & Tweens"]
        World["World & Entities (Deferred Mutations)"]
        Physics["PhysicsBackend (Custom / Pymunk)"]
        Bus["Synchronous EventBus"]
        Clock --> Timeline --> World --> Physics --> Bus --> World
    end

    Runtime --> SimLoop
    Bus --> AudioSched["AudioScheduler (Timestamped AudioEvents)"]
    AudioSched --> AudioMix["AudioEngine & Stereo Mixer (NumPy)"]
    AudioMix --> WAV["48 kHz Stereo PCM WAV"]

    World --> Renderer["Renderer Protocol (PygameRenderer)"]
    Renderer --> Frames["Raw RGB Frames / PNG Sequence"]

    Frames --> Exporter["FFmpeg Exporter (Streaming / Frame Seq + Resume)"]
    WAV --> Exporter
    Exporter --> MP4["Final H.264 + AAC MP4"]
```

---

## 2. Module Responsibilities & Dependencies

| Package / Module | Responsibility | Allowed Internal Imports |
|---|---|---|
| `core/` | `SimulationClock`, typed `Config` + YAML loader/validator, `SimulationContext`, `Event` types, `EventBus`, `MotionForgeError` hierarchy | None |
| `physics/` | `PhysicsBackend` protocol, `PhysicsBody`, collision geometry (`CircleShape`, `SegmentShape`, `RingShape`, `PolygonShape`), `CustomPhysicsBackend`, optional `PymunkBackend` | `core` |
| `animation/` | `Easing` functions, `Tween`, `KeyframeTrack`, `Timeline` (sequential, parallel, delayed, repeated actions) | `core` |
| `scene/` | `Entity` & shape factories (`Circle`, `Ring`, `Arc`, `Rectangle`, `Polygon`, `Line`, `Text`, `Sprite`, `ParticleEmitter`), `World`, `Scene` base class, `SceneRegistry`, `SceneLoader`, `AssetLoader` | `core`, `physics`, `animation` |
| `rendering/` | `Renderer` protocol, `Camera`, `Color` utilities, `Canvas` drawing API, `PygameRenderer`, `effects/` (`Glow`, `Trail`, `Particles`, `Flash`, `Shockwave`, `ColorCycle`, `PulseOutline`) | `core`, `scene` |
| `audio/` | `AudioEvent`, `AudioPolicy`, `AudioScheduler`, NumPy `synthesizer` + `envelope`, WAV `samples`, `music` (`Scale`, `Melody`, notes), `mixer` & `effects` (soft limiter, fade, simple Schroeder reverb), `AudioEngine` (offline WAV + optional preview Pygame Mixer) | `core` |
| `export/` | `FFmpegEncoder` (hardware probe + `libx264` fallback), `StreamingExporter`, `FrameSequenceExporter`, `CheckpointManager` (replay-based resume), `RenderProgress` (Rich) | `core` |
| `runtime/` | `SimulationEngine` (shared deterministic loop), `PreviewRunner`, `OfflineRunner` | `core`, `scene`, `physics`, `animation`, `rendering`, `audio`, `export`, `extensions` |
| `extensions/` | `ExtensionRegistry` (explicit registration of scenes, physics backends, renderers, effects, sounds, exporters) | `core` |
| `cli/` | `argparse` CLI (`list`, `preview`, `render`, `new`, `validate`, `doctor`, `benchmark`) | `core`, `runtime`, `export`, `scene`, `extensions` |
| `api.py` & `__init__.py` | Curated, stable public API surface for scene authors | Re-exports public symbols |

---

## 3. Scene & Simulation Lifecycle

```mermaid
sequenceDiagram
    participant R as Runtime (Preview / Offline)
    participant S as Scene
    participant T as Timeline
    participant W as World
    participant P as PhysicsBackend
    participant B as EventBus
    participant A as AudioScheduler
    participant V as Renderer

    R->>S: bind(context) & setup()
    S->>W: add entities / subscribe events
    W->>P: register bodies

    loop For each simulation tick k
        R->>T: advance(dt, tick)
        R->>S: update(dt)
        R->>W: flush_pending_mutations()
        R->>P: sync_kinematic & step(dt)
        P-->>W: update dynamic transforms
        P-->>R: collect CollisionEvents (begin/persist/end)
        R->>B: dispatch(events)
        B-->>S: callbacks (e.g. on_collision)
        S-->>A: audio.play(sound, at=event.time)
        R->>W: flush_pending_mutations()
        R->>W: update_effects(dt)
        opt Frame f due at tick k
            R->>V: begin_frame() -> render(world, camera) -> scene.draw(canvas) -> end_frame()
        end
    end

    R->>S: teardown()
```

---

## 4. Rendering Pipeline

1. **Background Pass**: Fill solid color or cached vertical/radial gradient surface.
2. **Layer Sort**: Group visible entities by `(entity.layer, entity.id)` for deterministic painter's order across standard layers:
   `BACKGROUND (0) < BACKGROUND_EFFECTS (10) < WORLD_GEOMETRY (20) < ENTITIES (30) < PARTICLES (40) < FOREGROUND_EFFECTS (50) < HUD (60)`.
3. **Camera Transform**: Single `Camera.world_to_screen(x, y)` (applying position, zoom, and active screen-shake offset) maps world coordinates to pixel coordinates.
4. **Effect Pre/Post Passes**:
   - Pre-entity effects: `Trail` (fading polyline/circles), `Glow` (cached soft radial/shape surface blitted with `BLEND_RGB_ADD`), `Shockwave`.
   - Entity primitive draw: anti-aliased Pygame/gfxdraw shapes, smooth ring arcs, polygons, cached text/sprites.
   - Post-entity effects: `Flash` (impact highlight), `PulseOutline`, `ParticleBurst`.
5. **Custom Scene Draw**: `scene.draw(canvas)` runs after world entities so authors can add custom procedural geometry or overlays effortlessly.
6. **Preview-Only Overlays**: Debug HUD, FPS/tick stats, physics colliders, and 9:16 safe-area guides render ONLY in `PreviewRunner` and never enter offline video frames.

---

## 5. Audio Processing Pipeline

```mermaid
flowchart LR
    Col["Collision / Scene Event (exact sim time t)"] --> Policy["AudioPolicy (cooldown, min impulse, dedup, polyphony)"]
    Policy --> Sched["AudioScheduler (list of AudioEvents)"]
    Sched --> Preview["Preview: Pygame Mixer (real-time trigger)"]
    Sched --> Offline["Offline Mixer (float32 stereo buffer, 48 kHz)"]
    Offline --> Synth["NumPy Procedural Synth / Cached WAV Sample"]
    Synth --> Pan["Constant-Power Stereo Pan + Gain"]
    Pan --> Place["Accumulate at sample_index = round(t * sample_rate)"]
    Place --> FX["Optional Simple Reverb + Fade In/Out + Soft Peak Limiter (tanh knee)"]
    FX --> WAV["16-bit PCM Stereo WAV"]
```

- **Exact Timing**: `sample_index = round(event.time * sample_rate)` derived solely from the integer simulation clock.
- **No Clipping**: Soft knee limiter keeps output strictly within `[-0.99, 0.99]` without harsh digital clipping.
- **Headless Isolation**: Offline mode never imports or initializes `pygame.mixer`.

---

## 6. Extension Mechanisms

`ExtensionRegistry` holds named factories for:
- `scenes`: `name -> Scene subclass`
- `physics`: `name -> Callable[[PhysicsConfig], PhysicsBackend]`
- `renderers`: `name -> Callable[[VideoConfig, RenderingConfig], Renderer]`
- `effects`: `name -> Callable[..., Effect]`
- `sounds`: `name -> Callable[..., Sound]`
- `exporters`: `name -> Callable[..., Exporter]`

Built-in implementations register at initialization via a clean `register_builtins(registry)` function (no hidden import-time side effects).

---

## 7. Major Design Decisions & Trade-offs

Recorded in `docs/adr/`:
- `ADR-001`: Authoritative integer tick clock, rational frame scheduling, and Y-down center-origin world coordinates.
- `ADR-002`: Dual physics backends (`CustomPhysicsBackend` analytical/substepped + optional `PymunkBackend`).
- `ADR-003`: Offline NumPy timestamped audio rendering decoupled from Pygame Mixer.
- `ADR-004`: Subprocess FFmpeg streaming pipe + validated hardware encoder probing + replay-based resume.
- `ADR-005`: Lightweight entity composition and deferred world mutations over full ECS.
