# CLAUDE.md

Project rules (architecture boundaries, scene authoring, conventions, validation) live in AGENTS.md and apply in full:

@AGENTS.md

This file adds only setup and orientation notes not covered there.

## Project

MotionForge: Python 3.11+ framework for deterministic 2D physics animations, rendered with Pygame CE, synced procedural audio (NumPy), exported to MP4 via FFmpeg (default 1080×1920 @ 60 FPS).

## Environment setup

- Package manager: `uv` (lockfile `uv.lock`). Venv at `.venv/` (pyright is configured to use it).
- System `python3` on this machine is 3.10 — too old. Always use the venv (`uv run ...` or `source .venv/bin/activate`).
- Install: `uv sync --extra pymunk --extra dev`
- FFmpeg is required for `render`; it's installed via Homebrew. Encoders available: `h264_videotoolbox`, `libx264`.
- SciPy extra is optional and not installed.

## Common commands

Prefix with `uv run` if the venv is not activated.

```bash
uv run pytest -v                                   # ~20s, 18 tests
uv run ruff check src tests examples
uv run ruff format --check src tests examples
uv run pyright                                     # checks src/motionforge only
uv run motionforge list                            # list example scenes
uv run motionforge validate examples/<name>/scene.py
uv run motionforge preview examples/<name>/scene.py   # opens a window with sound
uv run motionforge render examples/<name>/scene.py \
    --config examples/<name>/config.yaml --output output/<name>.mp4
uv run motionforge new <name>                      # scaffold scene + config
uv run motionforge doctor | benchmark
```

`preview` needs a display and audio device; prefer `validate` or a short `render` for headless verification. Outputs go to `output/` (gitignored, as are `*.mp4` and `*.wav`).

## Code map

| Path | Purpose |
|---|---|
| `src/motionforge/api.py`, `__init__.py` | Public API surface; scenes import only from here |
| `core/` | Clock, config, event bus, events, exceptions (no internal imports) |
| `physics/` | `custom_backend.py` (analytic collisions) and `pymunk_backend.py` |
| `rendering/` | Pygame renderer, camera (all coord transforms), canvas, effects |
| `audio/` | Synthesizers, scheduler, offline mixer, music (`Scale`, `Melody`) |
| `animation/` | Tweens, easing, timelines |
| `scene/` | `Scene` base class (`setup/update/draw/teardown`), `World`, entities, loader |
| `runtime/` | `engine.py`, `offline.py` (headless), `preview.py` (interactive) |
| `export/` | FFmpeg pipe, PNG frame writer, checkpoint/resume |
| `cli/` | `motionforge` entry point |
| `examples/<name>/` | `scene.py` + `config.yaml` + `README.md` per scene |
| `presets/` | Config presets: `shorts`, `landscape`, `square`, `draft` |
| `specs/`, `docs/adr/` | Source of truth for requirements and design decisions |
| `docs/` | Guides: architecture, physics, audio, rendering, configuration, creating scenes |

## Config shape

`config.yaml` top-level sections: `video`, `simulation` (`tick_rate`, `seed`), `physics` (`backend`, `gravity`, `restitution`), `audio`, `rendering`, `export`, and free-form `scene:` (read via `self.params`). See `docs/configuration.md` and `examples/bouncing_ball/config.yaml`.

## Notes

- Never commit or push without asking.
- For scene work, read an existing example first (`examples/bouncing_ball` is the simplest).
