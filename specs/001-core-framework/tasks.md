# Task Breakdown — 001 Core Framework

Tasks are ordered by dependency across the 7 milestones. Each task is independently verifiable.

---

## Milestone 1 — Core Foundation

- [x] **T-101: Project Scaffolding & Tooling**
  - **Objective**: Create `pyproject.toml`, `.gitignore`, `LICENSE`, `presets/*.yaml`, package skeleton, and install dev/runtime dependencies.
  - **Affected**: `pyproject.toml`, `.gitignore`, `LICENSE`, `presets/`, `src/motionforge/__init__.py`
  - **Deps**: None
  - **Acceptance**: Editable install succeeds; `ruff`, `pyright`, `pytest` runnable.

- [x] **T-102: Core Clock, Exceptions, Events & EventBus**
  - **Objective**: Implement integer-tick `SimulationClock` with rational frame scheduling, `MotionForgeError` hierarchy, built-in typed events (`CollisionEvent`, etc.), and synchronous `EventBus`.
  - **Affected**: `src/motionforge/core/clock.py`, `exceptions.py`, `events.py`, `event_bus.py`
  - **Deps**: T-101
  - **Acceptance**: Clock tests pass for 240/60 and non-divisible 100/60 rates; event dispatch order & cleanup verified.

- [x] **T-103: Typed Configuration System & Presets**
  - **Objective**: Implement dataclass config (`VideoConfig`, `SimulationConfig`, `PhysicsConfig`, `RenderingConfig`, `AudioConfig`, `ExportConfig`, `Config`), YAML loading, 4-level precedence merge, and fail-fast validation.
  - **Affected**: `src/motionforge/core/config.py`, `presets/shorts.yaml`, `landscape.yaml`, `square.yaml`, `draft.yaml`
  - **Deps**: T-102
  - **Acceptance**: Invalid configs raise `ConfigurationError` naming exact fields; preset + scene + CLI override precedence passes tests.

- [x] **T-104: Entity, World, Scene, Loader & Extension Registry**
  - **Objective**: Implement `Entity` + shape primitives, `World` with deferred mutations and queries, `Scene` lifecycle, `SimulationContext`, `SceneLoader`, `AssetLoader`, and `ExtensionRegistry`.
  - **Affected**: `src/motionforge/core/context.py`, `src/motionforge/scene/*.py`, `src/motionforge/extensions/registry.py`
  - **Deps**: T-102, T-103
  - **Acceptance**: Entities add/remove safely inside event callbacks; scene loads cleanly from `.py` file.

---

## Milestone 2 — Physics & Rendering

- [x] **T-201: Physics Protocol, Shapes & Custom Physics Backend**
  - **Objective**: Implement `PhysicsBackend` protocol, `PhysicsBody`, collision geometry, and `CustomPhysicsBackend` (gravity, linear movement, reflection, circle-circle, circle-segment/line, circle-rect/polygon, circle-ring-with-gap, substeps, `begin`/`persist`/`end` phases).
  - **Affected**: `src/motionforge/physics/backend.py`, `body.py`, `shapes.py`, `geometry.py`, `collision.py`, `custom_backend.py`
  - **Deps**: T-104
  - **Acceptance**: Collision & reflection unit tests pass; high-speed ball does not tunnel through thin ring; collision deduplication verified.

- [x] **T-202: Renderer Protocol, Camera, Colors, Canvas & Pygame Renderer**
  - **Objective**: Implement `Camera` (single world<->screen authority, zoom, shake), `Color` helpers, `Canvas`, `Renderer` protocol, and `PygameRenderer` with layer ordering, anti-aliased primitives, gradients, text, and sprite caching.
  - **Affected**: `src/motionforge/rendering/backend.py`, `camera.py`, `colors.py`, `canvas.py`, `pygame_renderer.py`
  - **Deps**: T-104
  - **Acceptance**: Renders circles, rings with gaps, polygons, lines, text to off-screen Pygame surface cleanly without display server.

- [x] **T-203: Shared Simulation Engine & Preview Runtime**
  - **Objective**: Build `SimulationEngine` (deterministic tick pipeline) and `PreviewRunner` (interactive window, pause/step/restart/speed/debug/safe-area).
  - **Affected**: `src/motionforge/runtime/engine.py`, `preview.py`
  - **Deps**: T-201, T-202
  - **Acceptance**: Deterministic seeded simulation test passes; FPS independence test verifies identical positions at t=1.0s under 30 FPS vs 60 FPS.

---

## Milestone 3 — Audio Engine

- [x] **T-301: Procedural Sound Synthesis, Envelopes, Samples & Musical Scales**
  - **Objective**: Implement vectorized NumPy synthesis (14 sound generators + ADSR/exp envelopes), WAV sample loader/resampler, and `music.py` (`Scale`, `Melody`, chords, arpeggios, note/MIDI conversions).
  - **Affected**: `src/motionforge/audio/envelope.py`, `synthesizer.py`, `samples.py`, `music.py`
  - **Deps**: T-102
  - **Acceptance**: Every generator returns finite stereo/mono float arrays within `[-1, 1]` with click-free edges; melody/scale tests pass.

- [x] **T-302: Audio Scheduler, Policies, Offline Mixer & Preview Audio**
  - **Objective**: Implement `AudioScheduler` (exact timestamps, cooldowns, min impulse, dedup, polyphony), `AudioMixer` (48 kHz stereo, panning, optional reverb, soft limiter, WAV writer), and `AudioEngine` (headless offline + optional Pygame Mixer preview).
  - **Affected**: `src/motionforge/audio/scheduler.py`, `mixer.py`, `effects.py`, `engine.py`
  - **Deps**: T-301
  - **Acceptance**: Timestamp-to-sample test verifies `round(t * 48000)` exact alignment; overlapping bursts mix without hard clipping; WAV exports cleanly.

---

## Milestone 4 — Offline Video Generation & CLI

- [x] **T-401: FFmpeg Encoder Probe, Streaming Exporter & Offline Runner**
  - **Objective**: Implement FFmpeg executable detection, hardware encoder validation (`nvenc`/`videotoolbox`/`qsv`/`amf` + `libx264` fallback), `StreamingExporter` (raw RGB stdin pipe + non-blocking stderr drain + audio mux), Rich progress reporter, and `OfflineRunner` (headless SDL).
  - **Affected**: `src/motionforge/export/ffmpeg.py`, `exporter.py`, `progress.py`, `src/motionforge/runtime/offline.py`
  - **Deps**: T-203, T-302
  - **Acceptance**: Headless end-to-end test exports valid MP4 (H.264 + AAC) verified via `ffprobe`; resolved config & metadata JSON saved.

- [x] **T-402: Public API & CLI (`list`, `preview`, `render`, `new`, `validate`, `doctor`, `benchmark`)**
  - **Objective**: Finalize `motionforge.api`, `__init__.py`, `__main__.py`, and full CLI commands.
  - **Affected**: `src/motionforge/api.py`, `__init__.py`, `__main__.py`, `src/motionforge/cli/main.py`, `commands.py`
  - **Deps**: T-401
  - **Acceptance**: All CLI commands run cleanly; `motionforge doctor` reports Python, Pygame, FFmpeg, usable encoders, Pymunk, and audio status.

---

## Milestone 5 — Animation & Visual Effects

- [x] **T-501: Timeline, Tweens, Keyframes & Easing**
  - **Objective**: Implement easing curves (linear, ease-in/out/in-out, sine, cubic, bounce, elastic), property tweens (scalar, tuple, Color), sequential/parallel timelines, delayed/repeated actions, and clear physics property ownership sync.
  - **Affected**: `src/motionforge/animation/easing.py`, `tween.py`, `timeline.py`
  - **Deps**: T-104
  - **Acceptance**: Timeline advances strictly on simulation ticks; tweens interpolate cleanly and emit `AnimationCompletedEvent`.

- [x] **T-502: Neon Visual Effects Suite**
  - **Objective**: Implement `Glow` (cached soft additive surfaces), `Trail` (bounded fading trail), `ParticleBurst`/`ParticleEmitter` (bounded), `Flash`, `Shockwave`, `ColorCycle`, `PulseOutline`.
  - **Affected**: `src/motionforge/rendering/effects/*.py`
  - **Deps**: T-202
  - **Acceptance**: Effects attach cleanly via `entity.add_effect(...)` without altering simulation core; zero per-pixel Python loops.

---

## Milestone 6 — Extended Physics & Required Examples

- [x] **T-601: Optional Pymunk Physics Backend**
  - **Objective**: Implement `PymunkBackend` supporting dynamic/static/kinematic bodies, mass, friction, restitution, filters, joints, segmented rotating rings, and collision callbacks, loaded lazily.
  - **Affected**: `src/motionforge/physics/pymunk_backend.py`
  - **Deps**: T-201
  - **Acceptance**: Works when `pymunk` is installed; cleanly raises `BackendUnavailableError` if absent.

- [x] **T-602: Deliver All 7 Example Scenes**
  - **Objective**: Author `bouncing_ball`, `growing_ball`, `escape_rings`, `musical_bounce`, `mirror_reflections`, `chain_reaction`, and `marble_race`, each with `scene.py`, `config.yaml`, `README.md`, and reproducible seed, using ONLY the public `motionforge` API.
  - **Affected**: `examples/*`
  - **Deps**: T-402, T-501, T-502, T-601
  - **Acceptance**: All 7 scenes pass `motionforge validate` and render headless short clips cleanly.

---

## Milestone 7 — Reliability, Resume, Benchmarks & Documentation

- [x] **T-701: Frame Sequence Export & Deterministic Replay-Based Resume**
  - **Objective**: Implement atomic PNG `FrameSequenceExporter` (including optional transparent PNG), `CheckpointManager` with source/config fingerprinting, replay-based resume in `OfflineRunner`, and `StateCheckpointable` extension protocol.
  - **Affected**: `src/motionforge/export/frame_writer.py`, `checkpoint.py`, `src/motionforge/runtime/offline.py`
  - **Deps**: T-401
  - **Acceptance**: Simulated mid-render interruption + `--resume` yields identical frames/WAV to uninterrupted run; modified config raises `ResumeMismatchError`.

- [x] **T-702: Documentation, ADRs, AGENTS.md & Benchmarking**
  - **Objective**: Write `README.md`, `AGENTS.md`, `docs/*.md`, `docs/adr/*.md`, run actual benchmarks, and verify all tests/lint/type checks.
  - **Affected**: `README.md`, `AGENTS.md`, `docs/**`
  - **Deps**: T-602, T-701
  - **Acceptance**: `pytest`, `ruff check`, `ruff format --check`, `pyright`, and end-to-end 1080×1920 60 FPS MP4 export all pass; benchmark numbers recorded.
