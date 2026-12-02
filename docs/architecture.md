# MotionForge Architecture

## System Overview

```mermaid
flowchart TD
    Scene["Scene (.py / Module / Example)"] --> Engine["SimulationEngine (Shared Fixed-Timestep Loop)"]
    Config["Config (Defaults < Preset < Scene YAML < CLI)"] --> Engine

    subgraph Tick["Deterministic Tick Pipeline (240 Hz default)"]
        Clock["SimulationClock (Integer Ticks + Rational Frames)"]
        TL["Timeline / Tweens"]
        World["World (Deferred Mutations)"]
        Phys["PhysicsBackend (Custom / Pymunk)"]
        Bus["Synchronous EventBus"]
        Clock --> TL --> World --> Phys --> Bus --> World
    end

    Engine --> Tick
    Bus --> AudioSched["AudioScheduler (Timestamped AudioEvents)"]
    AudioSched --> OfflineMix["AudioMixer (NumPy 48 kHz Stereo WAV)"]
    AudioSched -. Preview Only .-> PreviewMix["Pygame Mixer"]

    World --> Renderer["PygameRenderer (Read-Only View + Cached Effects)"]
    Renderer --> Exporter["FFmpeg Exporter (Streaming Pipe / Atomic PNG Sequence)"]
    OfflineMix --> Exporter
    Exporter --> MP4["H.264 + AAC MP4"]
```

## Layer Responsibilities

| Layer | Package | Responsibility |
|---|---|---|
| Core | `motionforge.core` | Integer-tick clock, typed YAML config, events, synchronous `EventBus`, `SimulationContext`, domain exceptions |
| Scene | `motionforge.scene` | Lightweight composed `Entity`, shape factories, `World` with deferred mutations, `Scene` lifecycle, loader, assets |
| Physics | `motionforge.physics` | `PhysicsBackend` protocol, analytical `CustomPhysicsBackend`, optional `PymunkBackend`, `ContactTracker` |
| Animation | `motionforge.animation` | Simulation-time `Timeline`, `Tween`, `KeyframeTrack`, `Sequence`, `Parallel`, easing curves |
| Rendering | `motionforge.rendering` | `Renderer` protocol, `Camera` (sole coordinate authority), `Canvas`, `PygameRenderer`, cached neon effects |
| Audio | `motionforge.audio` | Procedural NumPy synthesis, WAV sample cache, `Scale`/`Melody`, `AudioScheduler`, offline `AudioMixer` + soft limiter |
| Export | `motionforge.export` | FFmpeg discovery, live hardware encoder probing, `StreamingExporter`, `FrameSequenceExporter`, `CheckpointManager`, Rich progress |
| Runtime | `motionforge.runtime` | Shared `SimulationEngine`, interactive `PreviewRunner`, headless `OfflineRunner` |
| Extensions | `motionforge.extensions` | Explicit `ExtensionRegistry` for pluggable backends, effects, sounds, and exporters |
| CLI | `motionforge.cli` | `argparse` commands: `list`, `preview`, `render`, `new`, `validate`, `doctor`, `benchmark` |

## Key Invariants

1. **Simulation Independence**: Physics advances in fixed `1 / tick_rate` steps independent of rendering FPS, preview speed, or video encoding latency.
2. **Read-Only Renderer**: Rendering reads interpolated entity transforms and effect state without modifying physics bodies.
3. **Sample-Accurate Audio**: Offline audio places every event at `round(event.time * sample_rate)` without ever touching `pygame.mixer`.
4. **Safe Deferred Mutations**: Adding or removing entities inside `update()` or collision callbacks queues operations and commits them cleanly after dispatch.

See `docs/adr/` for detailed Architecture Decision Records.
