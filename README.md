# MotionForge

**Extensible 2D physics animation and deterministic video generation framework with synchronized procedural audio.**

MotionForge lets developers and AI coding agents build satisfying 2D physics animations, mathematical visualizations, and musical simulations in concise Python scripts—previewing interactively with real-time sound and exporting deterministic **1080×1920 60 FPS H.264/AAC MP4** videos headlessly.

---

## Key Capabilities

- **Concise Scene Authoring API**: Define complete animations in a single Python file (`from motionforge import Scene, Circle, Ring, Glow, Trail, Sound`).
- **Deterministic Fixed-Timestep Engine**: Integer tick clock (`240 Hz` default) with drift-free rational frame scheduling (`fractions.Fraction`), independent of wall-clock speed, FPS, or encoding latency.
- **Dual Physics Backends**:
  - `custom`: Analytical 2D collisions (circles, rotating rings with gaps & rim caps, segments, rectangles, polygons) with adaptive substepping to prevent tunneling.
  - `pymunk` *(optional)*: Full rigid-body physics (mass, friction, joints, segmented rotating rings).
- **First-Class Audio Engine**: 14 vectorized NumPy procedural sound synthesizers (`pop`, `pluck`, `glass`, `metallic`, `bell`, `bass`, `explosion`, `whoosh`, `laser`, waveforms, filtered noise), WAV sample playback, musical `Scale`/`Melody` sequencers, collision policies, and deterministic 48 kHz stereo offline mixing aligned to `round(event_time * sample_rate)` with soft peak limiting.
- **Crisp Neon Visuals (Pygame CE)**: Anti-aliased primitives, cached additive soft glow, fading motion trails, bounded particle bursts, impact flashes, shockwaves, color cycling, camera zoom/shake, and predictable layer ordering.
- **Animation Timelines**: Simulation-time tweens, keyframes, sequences, parallel groups, delayed/repeating timers, and standard easing curves.
- **Fast Headless FFmpeg Export**: Default raw-RGB streaming pipe (`O(1)` frame memory), verified hardware encoder probing (`h264_nvenc`, `h264_videotoolbox`, `h264_qsv`, `h264_amf`) with automatic `libx264` fallback, and atomic PNG frame sequences with deterministic replay-based `--resume`.

---

## Installation

Requires **Python 3.11+** and **FFmpeg** on `PATH`.

### Using `uv` (recommended)

```bash
uv sync
# With optional Pymunk rigid-body physics and dev tools:
uv sync --extra pymunk --extra dev
```

### Using `pip`

```bash
python -m venv .venv
# Windows: .venv\Scripts\activate  |  macOS/Linux: source .venv/bin/activate
pip install -e ".[pymunk,dev]"
```

### FFmpeg Setup

- **Windows**: `winget install Gyan.FFmpeg`
- **macOS**: `brew install ffmpeg`
- **Ubuntu/Debian**: `sudo apt update && sudo apt install ffmpeg`

Verify your environment at any time:

```bash
motionforge doctor
```

---

## Quick Start

### List Built-In Examples

```bash
motionforge list
```

### Preview Interactively (with Sound)

```bash
motionforge preview examples/bouncing_ball/scene.py
```

Preview controls: `Space` pause/resume, `R` restart, `.` / `Right` single-frame step, `,` single-tick step, `[` / `]` playback speed, `D` debug colliders & HUD, `G` 9:16 safe-area guide, `Esc` exit.

### Render Headlessly to MP4 (1080×1920, 60 FPS)

```bash
motionforge render examples/growing_ball/scene.py \
    --config examples/growing_ball/config.yaml \
    --output output/growing_ball.mp4
```

Override settings directly from the CLI:

```bash
motionforge render examples/escape_rings/scene.py \
    --preset shorts \
    --width 1080 --height 1920 --fps 60 --duration 20 --seed 42
```

### Resumable Frame-Sequence Export

```bash
motionforge render examples/growing_ball/scene.py \
    --mode frames \
    --resume \
    --temp-dir .cache/growing_ball \
    --output output/growing_ball.mp4
```

### Create a New Scene

```bash
motionforge new my_animation
motionforge validate my_animation/scene.py
motionforge preview my_animation/scene.py
```

---

## Included Example Scenes

| Example | Path | Demonstrates |
|---|---|---|
| **Neon Bouncing Ball** | `examples/bouncing_ball/` | Basic physics, neon glow, trails, flashes, shockwaves, procedural audio |
| **Growing Ball** | `examples/growing_ball/` | Dynamic geometry growth, rising pitch, HSV color cycling, early `finish()` |
| **Escape the Rings** | `examples/escape_rings/` | Concentric rotating rings with gaps, radial shatter bursts, entity removal |
| **Musical Bounce** | `examples/musical_bounce/` | Multi-timbre collision melodies (`pluck`, `bell`, `glass`), stereo pan, reverb |
| **Mirror Reflections** | `examples/mirror_reflections/` | Custom analytical math (`BodyType.NONE`), luminous persistent geometry |
| **Chain Reaction** | `examples/chain_reaction/` | Ball activation, multiplication with entity caps, explosions, polyphony limits |
| **Marble Race** | `examples/marble_race/` | Pymunk rigid-body physics, baffles, spinning paddles, leader HUD, fanfare |
| **Escape or Freeze** | `examples/escape_freeze/` | Top-opening ring, progressive bounce limits, freeze/gray-out, Twinkle Star song, win/fail |

---

## Configuration Overview

Configurations resolve with 4-level precedence (higher overrides lower):

1. Framework defaults (`motionforge.core.config.Config`)
2. Selected preset (`--preset shorts | landscape | square | draft`)
3. Scene configuration YAML (`--config path/to/config.yaml`, auto-detected sibling `config.yaml`)
4. CLI overrides (`--width`, `--height`, `--fps`, `--duration`, `--seed`, `--backend`, etc.)

See [docs/configuration.md](docs/configuration.md) for full schema details.

---

## Measured Benchmark

Measured via `motionforge benchmark bouncing_ball --width 1080 --height 1920 --fps 60 --duration 5` on Windows 11 (20 CPUs, Python 3.13.2, Pygame CE 2.5.8, FFmpeg 9.1, `h264_qsv`):

- **Frames**: 300 frames (`1080×1920 @ 60 FPS`, `240 Hz` physics)
- **Physics**: `0.019 s` | **Frame Draw**: `1.709 s` | **Convert**: `1.318 s` | **Audio Mix**: `0.024 s` | **Encode/Mux**: `0.845 s`
- **Total Wall Time**: `5.092 s` (**58.9 FPS** effective end-to-end throughput)

---

## Documentation

- [Getting Started](docs/getting-started.md)
- [Creating Scenes](docs/creating-scenes.md)
- [Architecture Overview](docs/architecture.md)
- [Physics Backends](docs/physics.md)
- [Rendering & Effects](docs/rendering.md)
- [Audio Synthesis & Sync](docs/audio.md)
- [Configuration Reference](docs/configuration.md)
- [Extension Guide](docs/extension-guide.md)
- [Architecture Decision Records](docs/adr/)
- [AI Coding Agent Guide](AGENTS.md)

---

## Troubleshooting

- **FFmpeg not found**: Install FFmpeg and confirm `ffmpeg -version` works in your terminal.
- **Headless Linux / Colab**: Offline rendering automatically sets `SDL_VIDEODRIVER=dummy` and never initializes audio playback devices.
- **Pymunk unavailable**: Install the optional extra (`pip install -e ".[pymunk]"`), or switch to `--backend custom`.
- **Hardware encoder fails**: MotionForge automatically probes encoders before rendering; pass `--no-hw` or `--codec libx264` to force CPU encoding.
- **Security notice**: Loading a `.py` scene file executes arbitrary Python code. Only load trusted scene files.
