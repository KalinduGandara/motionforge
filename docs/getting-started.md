# Getting Started

## 1. Install Prerequisites

- **Python 3.11+**
- **FFmpeg** on `PATH` (for MP4 encoding)

Install MotionForge in editable mode with optional Pymunk and development tools:

```bash
python -m venv .venv
# Windows PowerShell:
.venv\Scripts\Activate.ps1
# macOS / Linux:
source .venv/bin/activate

pip install -e ".[pymunk,dev]"
```

## 2. Check Your Environment

```bash
motionforge doctor
```

This verifies Python, NumPy, Pygame CE, FFmpeg, actually usable H.264 hardware/CPU encoders, Pymunk, and preview audio availability.

## 3. Run Your First Preview & Render

```bash
# List included example scenes
motionforge list

# Open an interactive preview window with live audio
motionforge preview bouncing_ball

# Render a fast draft MP4 headlessly
motionforge render bouncing_ball --preset draft --output output/bouncing_draft.mp4

# Render a full vertical 1080x1920 60 FPS MP4
motionforge render bouncing_ball --preset shorts --output output/bouncing_hd.mp4
```

## 4. Scaffold Your Own Scene

```bash
motionforge new my_first_scene
motionforge preview my_first_scene/scene.py
motionforge render my_first_scene/scene.py --output output/my_first_scene.mp4
```

Next, read [Creating Scenes](creating-scenes.md) for a step-by-step authoring walkthrough.
