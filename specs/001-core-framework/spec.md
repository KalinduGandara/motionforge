# Feature Specification 001: MotionForge Core Framework

## 1. Problem Statement

Creating high-polish, deterministic 2D physics animations with synchronized procedural or musical sound for vertical short-form video (Reels, TikTok, Shorts) and standard formats currently forces developers to stitch together ad-hoc Pygame loops, unstable wall-clock physics, external screen recorders, or heavyweight 3D/game engines. There is no lightweight, extensible Python framework where a developer or AI coding agent can author a new 2D animation concept in a single concise script, preview it interactively with sound, and export a deterministic 1080×1920 60 FPS H.264/AAC MP4 headlessly.

## 2. Objectives

1. Provide a clean, declarative-feeling Python scene authoring API (`motionforge`) requiring minimal boilerplate.
2. Guarantee deterministic fixed-timestep simulation decoupled from rendering speed, audio latency, and wall-clock time.
3. Deliver both an analytical/mathematical custom physics backend and an optional Pymunk rigid-body backend behind a clean protocol.
4. Provide first-class procedural, sample-based, and musical audio synthesis synchronized to exact simulation timestamps.
5. Render crisp, high-contrast neon/geometric visuals with reusable effects (glow, trails, particles, flashes, shockwaves) via Pygame CE.
6. Export MP4 (H.264/AAC) headlessly via FFmpeg streaming and resumable frame-sequence pipelines with hardware encoder probing and CPU fallback.
7. Ship a polished CLI, presets, environment diagnostics (`doctor`), benchmarking, documentation, and 7 diverse example scenes.

---

## 3. Functional Requirements

### Core & Configuration
- **FR-001 (Fixed-Timestep Clock)**: Authoritative integer tick counter with configurable `tick_rate` (default 240 Hz), `fps` (default 60), and `duration` (default 30 s). Rational frame scheduling supports non-divisible ratios (e.g., 100 Hz / 60 FPS) without cumulative floating-point drift.
- **FR-002 (Typed Configuration & Precedence)**: Dataclass-backed YAML configuration supporting 4-level precedence: Framework Defaults < Preset < Scene Config YAML < CLI Overrides. Fail-fast validation reports exact field names and actionable messages.
- **FR-003 (Deterministic Seeded RNG)**: Each scene receives an explicit seeded RNG derived from `simulation.seed` so identical configurations produce reproducible simulations and audio schedules.
- **FR-004 (Typed Synchronous Event Bus)**: Supports typed events (`CollisionEvent`, `EntitySpawnedEvent`, `EntityDestroyedEvent`, `BoundaryCrossedEvent`, `TimerEvent`, `AnimationCompletedEvent`, `SceneCompletedEvent`, and custom user subclasses), subscribe/unsubscribe, deterministic dispatch order, and cleanup.

### Scene & World Model
- **FR-005 (Scene Authoring Lifecycle)**: `Scene` base class provides `setup()`, `update(dt)`, `draw(canvas)`, and `teardown()` with sensible defaults, plus access to `world`, `clock`, `config`, `rng`, `events`, `audio`, `timeline`, `camera`, `assets`, and `finish()` for early completion.
- **FR-006 (Entity & World Model)**: Lightweight composed entities supporting Circles, Rings/Arcs (including rotating rings with gaps), Rectangles, Polygons, Lines, Text, Sprites, ParticleEmitters, and custom drawables. World provides `add`, `remove`, `get`, `find_by_tag`, `query`, `group`, and deferred safe mutations during physics/event callbacks.
- **FR-007 (Scene Loading)**: Load scenes from `.py` files, importable Python modules, built-in examples, or registered extension names. Document clearly that loading `.py` scene files executes arbitrary Python code.

### Physics
- **FR-008 (Physics Backend Protocol)**: Pluggable interface (`add_body`, `remove_body`, `update_body`, `step`, `get_state`, `collect_events`, `query_region`, `clear`) decoupled from rendering and audio.
- **FR-009 (Custom Physics Backend)**: Supports linear integration, gravity, vector reflection, restitution, damping, circle-circle, circle-line/segment, circle-rectangle/polygon, and circular/ring-with-gap boundary collisions with substepped/swept tunneling prevention and `begin`/`persist`/`end` collision phases.
- **FR-010 (Optional Pymunk Backend)**: Supports dynamic/static/kinematic rigid bodies, mass, friction, restitution, collision filtering, constraints/joints, segmented rotating rings with openings, and collision callbacks when `pymunk` is installed.

### Animation & Timeline
- **FR-011 (Timeline & Tween System)**: Simulation-time scheduler supporting delayed/repeated callbacks, property tweens (position, rotation, radius, scale, color, opacity, custom numeric attributes), sequential/parallel groups, keyframes, and easing functions (linear, ease-in/out/in-out, sine, cubic, bounce, elastic).
- **FR-012 (Property Ownership Rule)**: Explicit ownership policy prevents silent fighting between physics integration and timeline tweens (kinematic/scripted overrides update the physics body cleanly).

### Rendering & Visual Effects
- **FR-013 (Renderer Protocol & Pygame CE Backend)**: Supports filled/outlined anti-aliased primitives, transparency, alpha blending, text, sprites, solid/gradient backgrounds, predictable layer ordering (Background, BackgroundEffects, WorldGeometry, Entities, Particles, ForegroundEffects, HUD, plus custom numeric layers), camera position/zoom/screen-shake, and safe-area guides (preview).
- **FR-014 (Reusable Visual Effects)**: Glow (cached multi-layer soft glow with additive blending), fading motion trails (bounded), particle bursts/emitters (bounded), impact flashes, expanding shockwaves, pulsating outlines, and color cycling.

### Audio Engine
- **FR-015 (Timestamped Audio Scheduler)**: Records `AudioEvent` instances with exact simulation timestamp/tick, sound definition, volume, pitch/note, stereo pan, and duration. Enforces collision policies: minimum impulse threshold, per-entity cooldown, contact deduplication, and max polyphony.
- **FR-016 (Procedural Sound Synthesis)**: Vectorized NumPy generators for sine, triangle, square, sawtooth (filtered/band-limited), filtered noise, soft pop, pluck, glass impact, metallic ping, bell, bass impact, explosion, whoosh, and laser, with ADSR / exponential decay envelopes and click-free attack/release ramps.
- **FR-017 (Sample-Based & Musical Audio)**: WAV sample loading with caching, resampling, pitch/volume/panning; musical notes/MIDI/frequencies, scales (major, minor, pentatonic, chromatic), chords, arpeggios, and `Melody` sequencers decoupled from synthesis.
- **FR-018 (Offline Stereo Mixer & WAV Export)**: 48 kHz stereo float internal mixing placing each sound at `round(event_time * sample_rate)`, with master volume, stereo panning, fade-in/out, optional simple reverb, soft peak limiting (no hard clipping), configurable tail handling beyond video duration, and 16-bit PCM WAV export.

### Runtime, Export & Resume
- **FR-019 (Preview Runtime)**: Interactive Pygame window with real-time playback, Pygame Mixer audio preview, pause/resume (`Space`), restart (`R`), single-tick/frame step (`.` / `Right`), playback speed (`[`/`]`), debug/collider overlay (`D`), safe-area overlay (`G`), and clean exit (`Esc`/close).
- **FR-020 (Headless Offline Runtime)**: Off-screen Pygame rendering (`SDL_VIDEODRIVER=dummy`, no audio device init), independent of wall clock, producing deterministic video and audio across Windows/macOS/Linux/headless environments.
- **FR-021 (FFmpeg Export Pipeline)**: Subprocess FFmpeg supporting MP4 (H.264 + AAC, `yuv420p`, default 1080×1920 60 FPS), separate WAV export, optional PNG / transparent PNG frame sequences. Supports **streaming mode** (default, raw RGB stdin pipe, non-blocking stderr drain, clean error/pipe handling) and **frame-sequence mode** (atomic numbered PNG writes).
- **FR-022 (Hardware Encoder Detection)**: Probes `h264_nvenc`, `h264_videotoolbox`, `h264_qsv`, `h264_amf` with an actual tiny FFmpeg test encode before selecting, always falling back to `libx264`.
- **FR-023 (Replay-Based Resume)**: In frame-sequence mode, persists a JSON checkpoint manifest (scene ID, source hash, config hash, seed, version, physics backend, render settings, completed frames). Resuming validates metadata (refusing mismatched source/config), locates the last contiguous valid PNG, replays simulation headlessly without drawing completed frames, renders remaining frames, synthesizes full audio, and muxes MP4. Also exposes a clean `StateCheckpointable` extension protocol for future state-based checkpointing (without `pickle`).

### CLI, Observability & Extensibility
- **FR-024 (CLI Commands)**: `motionforge list`, `preview`, `render`, `new`, `validate`, `doctor`, and `benchmark`.
- **FR-025 (Rich Progress & Metadata)**: Live multi-stage Rich progress display (scene, resolution, FPS, physics rate, renderer, encoder, frame count, %, render FPS, entities, collisions, audio events, elapsed/ETA, stages), quiet/normal/debug verbosity, resolved config persistence, and optional render metadata JSON.
- **FR-026 (Extension Registry)**: Explicit registry for scenes, physics backends, renderers, drawables, visual effects, sound generators, audio processors, and exporters.
- **FR-027 (Required Example Scenes)**: 7 working, reproducible scenes with configs and READMEs: `bouncing_ball`, `growing_ball`, `escape_rings`, `musical_bounce`, `mirror_reflections`, `chain_reaction`, and `marble_race`.

---

## 4. Non-Functional Requirements

- **NFR-001 (Determinism)**: Fixed seed + config yields identical tick states, collision counts/timestamps, and WAV sample arrays within the same runtime environment.
- **NFR-002 (Memory Efficiency)**: Streaming mode maintains $O(1)$ frame memory (does not buffer rendered frames in RAM).
- **NFR-003 (Performance)**: Vectorized audio synthesis and cached glow/font rendering allow fast headless rendering; actual throughput is measured and reported via `motionforge benchmark`.
- **NFR-004 (Headless Portability)**: Offline mode operates without an X11/Wayland/Windows display server or audio hardware.
- **NFR-005 (Code Quality)**: Passes `ruff check`, `ruff format --check`, `pyright`, and `pytest` with zero errors.
- **NFR-006 (Security Hygiene)**: No `pickle` deserialization; no shell injection in FFmpeg calls (list args, `shell=False`); explicit documentation warning that scene `.py` files execute arbitrary Python code.

---

## 5. Public Interfaces

Primary exports from `motionforge` (`motionforge.api`):
- **Core**: `Config`, `load_config`, `Event`, `CollisionEvent`, `EntitySpawnedEvent`, `EntityDestroyedEvent`, `BoundaryCrossedEvent`, `TimerEvent`, `AnimationCompletedEvent`, `SceneCompletedEvent`.
- **Scene & Entities**: `Scene`, `World`, `Entity`, `Circle`, `Ring`, `Arc`, `Rectangle`, `Polygon`, `Line`, `Text`, `Sprite`, `ParticleEmitter`, `RenderLayer`.
- **Physics**: `PhysicsBackend`, `BodyType`, `PhysicsBody`.
- **Animation**: `Timeline`, `Easing`, `Tween`.
- **Rendering & Effects**: `Canvas`, `Camera`, `Color`, `Glow`, `Trail`, `ParticleBurst`, `Flash`, `Shockwave`, `ColorCycle`, `PulseOutline`.
- **Audio**: `Sound`, `Melody`, `Scale`, `note_to_freq`, `midi_to_freq`, `AudioPolicy`.
- **Extensions**: `registry`, `ExtensionRegistry`.

---

## 6. Expected Behavior & Tick Execution Pipeline

For each simulation tick $k = 0, 1, \dots, N-1$:
1. **Advance Timeline / Scheduled Actions**: Execute due timeline callbacks and tween updates for tick $k$.
2. **Scene Update**: Call `scene.update(dt)`. Apply any queued entity additions/removals so newly spawned bodies enter physics immediately.
3. **Physics Step**: Sync kinematic/scripted entity properties to physics backend; call `physics.step(dt)`; sync dynamic body states back to entities.
4. **Collect & Deduplicate Collisions**: Gather `CollisionEvent`s with `begin`/`persist`/`end` phases in deterministic order.
5. **Dispatch Events**: Publish collected events synchronously through `EventBus` in stable order. Scene listeners may play sounds (`audio.play(..., at=event.time)`), spawn effects, or queue entity mutations.
6. **Apply Queued Entity Mutations**: Execute deferred `world.add` / `world.remove` operations cleanly, removing associated physics bodies, subscriptions, and effects.
7. **Update Simulation-Dependent Effects**: Step trails, particles, flashes, shockwaves, color cycles, and camera shake by `dt`.
8. **Capture Frame (if due)**: Whenever rational frame schedule indicates frame $f$ falls at/before tick $k+1$, render scene (with optional state interpolation alpha when tick rate is not an exact integer multiple of FPS) and emit frame to preview window or exporter.
9. **Termination Check**: Stop early if `scene.is_finished` is set (emitting `SceneCompletedEvent`) or when total video frames / duration is reached.

---

## 7. Acceptance Criteria

1. Fresh install via `pyproject.toml` (`uv sync` or `pip install -e .`) succeeds and `motionforge doctor` reports environment status accurately.
2. Single-file custom scene executes in both `motionforge preview` and `motionforge render`.
3. Headless render produces a valid 1080×1920, 60 FPS, H.264/AAC MP4 with synchronized 48 kHz stereo audio.
4. Collision audio events align to `round(event.time * sample_rate)` with zero wall-clock dependency.
5. Dense overlapping sounds mix cleanly with peak output bounded strictly within `[-1.0, 1.0]`.
6. Changing FPS (e.g., 30 vs 60) does not alter entity trajectories at equivalent timestamps.
7. Interrupting a frame-sequence render and running with `--resume` produces identical final frame set and audio track, and refuses to resume if config or scene source changed.
8. All 7 example scenes validate and render cleanly headlessly.
9. `pytest`, `ruff check`, and `pyright` pass cleanly.

---

## 8. Edge Cases

- **Non-divisible rates**: e.g., `tick_rate=100, fps=60` -> exact rational scheduling ensures total frames == `round(duration * fps)` and zero drift.
- **High-speed tunneling**: Fast small ball hitting thin ring or wall -> substeps / continuous circle-ring & circle-segment checks prevent pass-through.
- **Sustained contact spam**: Ball resting on floor -> `CollisionPhase.BEGIN` fires once; `PERSIST` does not re-trigger default audio; cooldown & impulse threshold filter micro-bounces.
- **Zero-duration or early-finished scene**: Scene calling `self.finish()` at `t=3.5s` cleanly finalizes video/audio at `3.5s` (minimum 1 frame).
- **Audio tail past video end**: Configurable policy (`clip_fade` default: short fade-out at video end; or `extend_video` / `hard_cut`).
- **Missing FFmpeg or broken pipe**: Raises `ExportError` with clear diagnostic stderr and terminates subprocess cleanly.
- **Missing optional Pymunk**: Raises `BackendUnavailableError` with install hint (`pip install motionforge[pymunk]`); `doctor` reports it cleanly.
- **Entity removed during collision callback**: Deferred mutation prevents mid-iteration crash and unregisters physics body & effects cleanly.
- **Resume mismatch**: Modified scene `.py` or `config.yaml` fails fast with `ResumeMismatchError` explaining what changed.

---

## 9. Explicitly Excluded Functionality

Web dashboards, desktop GUI editors, AI scene generators, social media uploaders, user auth, cloud/distributed rendering, 3D rendering, custom GPU shader pipelines, full DAWs, node editors, and plugin marketplaces.
