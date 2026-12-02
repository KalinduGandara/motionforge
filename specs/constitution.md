# MotionForge Constitution

This document defines the non-negotiable architectural principles, dependency boundaries, coding standards, determinism rules, and quality criteria for **MotionForge**. All specifications, designs, and implementations must comply with this constitution.

---

## 1. Architectural Principles

1. **Separation of Concerns**: Simulation, physics, animation, rendering, audio synthesis, export, and CLI are strictly separated layers with narrow, explicit contracts.
2. **Composition Over Inheritance**: Entities are lightweight data-and-behavior containers composed of visual shapes, optional physics bodies, and attached effects—not deep class hierarchies or a full ECS.
3. **Explicit Dependency Injection**: Subsystems receive their dependencies explicitly via constructors or `SimulationContext`. Global mutable application state is forbidden.
4. **Small Focused Interfaces**: Use Python `Protocol` or minimal ABCs only at genuine extension boundaries (physics backends, renderers, effects, sound generators, exporters).
5. **Synchronous Event-Driven Communication**: Domain events flow through a deterministic, synchronous, typed `EventBus`. Stringly-typed event names and async loops inside the simulation tick are forbidden.
6. **Configuration-Driven Behavior**: Every simulation, visual, audio, and export parameter has typed dataclass defaults, YAML overrides, and fail-fast validation before execution begins.
7. **Progressive Extensibility & Simplicity (KISS / YAGNI)**: Prefer straightforward, readable Python over speculative frameworks, DI containers, repositories, or enterprise patterns.
8. **Zero Unneeded Dependencies**: Core runtime depends only on Python 3.11+, `pygame-ce`, `numpy`, `pyyaml`, and `rich`. Optional backends (`pymunk`, `scipy`, future `moderngl` / `fluidsynth`) are imported lazily and degrade gracefully.

---

## 2. Dependency Boundaries

Layers form a strict Directed Acyclic Graph (DAG):

```
cli ──► runtime ──► export
              ├──► rendering
              ├──► audio
              └──► scene ──► physics, animation
                      └──► core (zero internal dependencies)
extensions ──► core, protocols only
examples   ──► motionforge (public API ONLY)
```

**Hard Rules:**
- `core` imports nothing from any other `motionforge` subpackage.
- `physics` MUST NOT import `rendering`, `audio`, `export`, `runtime`, or `pygame`.
- `rendering` MUST NOT mutate physics or simulation entity state (read-only view of world state, except effect-local visual caches/particles owned by effects).
- `audio` MUST NOT control or mutate simulation state; it only consumes timestamped events and renders audio buffers.
- `export` MUST NOT contain scene-specific logic.
- Framework code MUST NEVER import from `examples/`.
- Example scenes MUST import exclusively from the public API (`motionforge` or `motionforge.api`).

---

## 3. Deterministic Simulation Rules

1. **Authoritative Integer Tick Clock**: Simulation time is defined strictly by integer tick count $k$ and tick rate $f_{\text{sim}}$ (default 240 Hz), with exact simulation time $t = k / f_{\text{sim}}$.
2. **Drift-Free Frame Scheduling**: Mapping between simulation ticks and video frames ($f_{\text{video}}$, default 60 FPS) uses exact rational/integer arithmetic (`fractions.Fraction` / integer ratios), supporting arbitrary non-divisible rates (e.g., 240 Hz sim at 30/60/24/50 FPS or 100 Hz sim at 60 FPS).
3. **Wall-Clock Independence**: Simulation physics, timelines, and audio timestamps MUST NEVER consult `time.time()`, `time.monotonic()`, or `time.sleep()`.
4. **Explicit Seeded Randomness**: Every scene receives a dedicated `numpy.random.Generator` (and/or `random.Random`) seeded from `config.simulation.seed`. Uncontrolled calls to global `random.*` or `np.random.*` are forbidden in engine and example code.
5. **Stable Ordering**: Entity iteration, collision event dispatch, and event subscriber invocation follow deterministic insertion/ID ordering.
6. **Deferred Structural Mutations**: Entity additions and removals triggered during physics steps or event callbacks are queued and applied at a deterministic phase of the tick pipeline.
7. **Reproducibility Scope**: Identical scene source, configuration, seed, Python/NumPy/backend versions, and OS produce equivalent simulation trajectories, collision sequences, and rendered audio tracks. Cross-platform bit-for-bit identity across floating-point runtimes is explicitly not promised.

---

## 4. Coordinate System & Units

- **World Origin**: `(0.0, 0.0)` lies at the center of the default camera view (maps to `(width / 2, height / 2)` in screen pixels).
- **Axes**: `+X` points right, `+Y` points down (consistent with gravity `[0, 980]` and standard 2D rendering).
- **Units**: 1 world unit equals 1 pixel at `camera.zoom == 1.0` and `render_scale == 1.0`. Velocities are in world units/second; accelerations in world units/second².
- **Angles**: Radians, clockwise-positive from the `+X` axis.
- **Single Conversion Authority**: World-to-screen and screen-to-world coordinate transforms live exclusively in `rendering.camera.Camera`.

---

## 5. Coding Standards

- **Python Version**: 3.11+ with modern typing (`list[T]`, `X | Y`, `Self`, `Protocol`, `dataclass`).
- **Formatting & Linting**: `ruff format` and `ruff check` must pass cleanly.
- **Type Checking**: `pyright` must pass cleanly across `src/motionforge`. Avoid gratuitous `Any`.
- **Naming**: `snake_case` modules/functions/variables, `PascalCase` classes, `UPPER_CASE` constants.
- **Filesystem**: Use `pathlib.Path` exclusively.
- **Resource Safety**: Use context managers for FFmpeg pipes, surfaces, audio files, and temporary directories; never leave zombie subprocesses.
- **No Import Side Effects**: Importing `motionforge` or any submodule MUST NOT initialize Pygame display/mixer, open windows, create directories, or spawn subprocesses.
- **Error Handling**: Raise domain-specific exceptions (`MotionForgeError` hierarchy) with actionable messages. Validate all external inputs and configurations at system boundaries.

---

## 6. Performance Requirements

- Hot simulation and audio synthesis loops use vectorized NumPy operations; avoid per-pixel or per-sample Python loops.
- Cache glow surfaces, rendered fonts, and decoded audio samples.
- Enforce configurable upper bounds on particle counts, trail lengths, and audio polyphony.
- Default video export streams raw RGB frames directly into FFmpeg via stdin pipe without holding all frames in memory or writing temporary PNGs.
- Optimize based on profiling; do not introduce speculative multiprocessing or GPU abstractions prematurely.

---

## 7. Extensibility & Public API Conventions

- Scene authors import from `motionforge` (re-exported from `motionforge.api`). Private module paths are internal and may change.
- Extension points are registered explicitly via `ExtensionRegistry` (physics backends, renderers, effects, sound generators, exporters) using simple factory callables and `Protocol` types.
- Backend-specific features or limitations must be explicitly documented rather than silently faked.

---

## 8. Testing Philosophy

- Use `pytest` for a focused, high-signal test suite covering critical invariants:
  1. Fixed-timestep clock & rational frame scheduling (including non-divisible rates).
  2. Deterministic seeded simulation reproducibility.
  3. Collision detection, swept/substepped tunneling protection, and reflection physics.
  4. Collision phase tracking (`begin`/`persist`/`end`) and event deduplication.
  5. Exact audio timestamp-to-sample alignment.
  6. Overlapping stereo audio mixing and clipping protection.
  7. Fail-fast configuration loading, precedence, and validation.
  8. Short headless end-to-end MP4 export (skipped cleanly if FFmpeg is missing).
  9. Deterministic replay-based frame-sequence resume consistency.
- Do not write low-value tests for trivial dataclasses, getters/setters, or fragile pixel-perfect screenshot diffs.
