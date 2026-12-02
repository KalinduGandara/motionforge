# Configuration Reference

MotionForge uses typed Python dataclasses (`motionforge.core.config`) backed by YAML files with **fail-fast validation** before simulation or encoding begins.

## Precedence Order (Lowest to Highest)

1. Framework defaults (`Config()`)
2. Selected preset (`--preset shorts | landscape | square | draft` or path to YAML)
3. Scene configuration YAML (`--config path/to/config.yaml`, or auto-loaded sibling `config.yaml`)
4. CLI / programmatic overrides (`--width`, `--height`, `--fps`, `--duration`, `--seed`, etc.)

## Complete Schema Example

```yaml
video:
  width: 1080                  # Even positive integer (H.264 yuv420p)
  height: 1920                 # Even positive integer
  fps: 60                      # 1..240
  duration: 30.0               # Seconds (> 0)
  background: "#080810"        # #RRGGBB or #RRGGBBAA
  background_gradient: null    # Optional ["#TOPHEX", "#BOTHEX"]
  transparent: false           # Transparent PNG output in frames mode

simulation:
  tick_rate: 240               # Authoritative integer physics Hz
  seed: 42                     # Deterministic RNG seed
  substeps: 2                  # Substeps per tick (1..32)

physics:
  backend: custom              # "custom" or "pymunk"
  gravity: [0, 980]            # [gx, gy] in world units/s^2
  restitution: 0.98            # 0.0..2.0
  damping: 0.0                 # 0.0..10.0
  iterations: 10               # Solver iterations (Pymunk)

rendering:
  backend: pygame
  antialiasing: true
  glow: true
  trails: true
  particles: true
  render_scale: 1.0
  max_particles: 2500

audio:
  enabled: true
  sample_rate: 48000           # 22050, 44100, 48000, or 96000
  channels: 2                  # 1 or 2
  master_volume: 0.8           # 0.0..2.0
  max_polyphony: 32
  reverb: 0.0                  # 0.0..1.0 wet mix
  fade_in: 0.01                # Seconds
  fade_out: 0.05               # Seconds
  tail_policy: clip_fade       # clip_fade | hard_cut | extend_audio
  min_collision_impulse: 5.0
  collision_cooldown: 0.02

export:
  mode: streaming              # streaming | frames
  codec: auto                  # auto | libx264 | h264_nvenc | h264_videotoolbox | h264_qsv | h264_amf
  quality: 20                  # 0..51 (lower = higher quality)
  hardware_encoding: true
  resume: false                # Only valid when mode == "frames"
  output_dir: output
  temporary_dir: .cache
  save_wav: false
  save_metadata: true
  pixel_format: yuv420p

scene:
  # Arbitrary scene-specific parameters read via self.params
  ring_radius: 420
```

Every completed render automatically saves `<output>.config.yaml` (the resolved configuration) and optionally `<output>.metadata.json` alongside the output MP4.
