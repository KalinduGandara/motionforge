# AGENTS.md — Instructions for AI Coding Agents

This file provides concise, authoritative rules for AI coding agents working in the **MotionForge** repository.

---

## 1. Architecture Boundaries

MotionForge enforces a strict layered DAG:

- `core/` has **zero** internal `motionforge` imports.
- `physics/` MUST NOT import `rendering`, `audio`, `export`, `runtime`, or `pygame`.
- `rendering/` MUST NOT mutate physics or simulation entity state.
- `audio/` consumes timestamped `AudioEvent`s only; it MUST NOT control simulation state. Offline audio MUST NOT depend on `pygame.mixer`.
- `export/` MUST NOT contain scene-specific logic.
- Framework code MUST NEVER import from `examples/`.
- Example and user scenes MUST import exclusively from the public API (`from motionforge import ...`).

Never introduce global mutable application state, deep inheritance hierarchies, full ECS rewrites, `pickle` serialization, or wall-clock timers (`time.time()`, `time.sleep()`) inside simulation logic.

---

## 2. Spec-Driven Workflow

Specifications under `specs/` are the source of truth:
- `specs/constitution.md` — non-negotiable architectural and determinism rules.
- `specs/001-core-framework/spec.md`, `plan.md`, `tasks.md` — requirements and design.
- `docs/adr/` — major design decisions.

When introducing new core capabilities or changing contracts, update the specification first before modifying architecture.

---

## 3. Creating New Scenes (Preferred Path)

Do **not** modify core framework modules to implement a new animation concept.

1. Create a folder (e.g., `examples/<name>/` or run `motionforge new <name>`).
2. Import only from `motionforge`: `Scene`, `Circle`, `Ring`, `Rectangle`, `Polygon`, `Line`, `Text`, `Glow`, `Trail`, `ParticleBurst`, `Flash`, `Shockwave`, `ColorCycle`, `Sound`, `Melody`, `Scale`, `CollisionEvent`, `CollisionPhase`, `BodyType`, `RenderLayer`.
3. Use `self.rng` / `self.py_rng` (never global `random` or `np.random`).
4. Use `self.clock.time` and `self.timeline` (never wall-clock timers).
5. Trigger sounds with `self.audio.play(..., at=event.time)` inside `CollisionPhase.BEGIN` handlers.
6. Put scene-tunable parameters in `config.yaml` under `scene:` and read via `self.params`.

---

## 4. Coding & Testing Conventions

- Python 3.11+, typed public APIs, `pathlib.Path`, domain exceptions (`MotionForgeError`), zero import side effects.
- Coordinate system: center origin `(0, 0)`, `+X` right, `+Y` down (1 world unit = 1 pixel at `zoom=1.0`). All coordinate transforms live in `Camera`.
- Testing philosophy: focus on high-value behavioral tests (determinism, clock, physics, audio timestamp sync/mixing, config validation, headless export, resume). Do not add brittle pixel-diff tests or trivial getter/setter tests.

---

## 5. Validation Commands

Run these before concluding any change:

```bash
# Lint and formatting check
ruff check src tests examples
ruff format --check src tests examples

# Static type checking
pyright

# Unit and integration tests
pytest -v

# Validate a scene
motionforge validate examples/bouncing_ball/scene.py

# Environment diagnostics
motionforge doctor
```
