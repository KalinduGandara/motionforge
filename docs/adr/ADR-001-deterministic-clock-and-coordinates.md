# ADR-001: Deterministic Integer Tick Clock and World Coordinates

## Status
Accepted

## Context
Physics animations exported to video must exhibit identical trajectories regardless of preview FPS, offline encoding speed, or non-divisible frame/tick ratios (e.g., 100 Hz simulation at 60 FPS). Floating-point time accumulation (`t += dt`) introduces cumulative rounding drift over 30–60 seconds. Additionally, 2D animations need a single intuitive coordinate convention without sign-flipping boilerplate.

## Decision
1. **Integer Tick Clock**: `SimulationClock` tracks an authoritative integer `tick` counter and integer `tick_rate` (default 240 Hz). Exact time is computed as `tick / tick_rate` (and `Fraction(tick, tick_rate)` internally).
2. **Rational Frame Scheduling**: Frame $f$ is due at exact time `Fraction(f, fps)`. The engine advances integer ticks until `Fraction(tick, tick_rate) >= Fraction(f, fps)` (or renders the frame with interpolation alpha `alpha = (target - prev) / dt` when `tick_rate` is not divisible by `fps`).
3. **World Coordinate System**: Origin `(0, 0)` is at the default camera center (screen center `(width/2, height/2)`). `+X` points right, `+Y` points down (matching `gravity = [0, 980]` and Pygame pixel axes), and 1 world unit equals 1 pixel at `zoom = 1.0`. All coordinate conversions live exclusively in `Camera`.

## Trade-offs
- **Pros**: Zero cumulative drift; arbitrary FPS/tick-rate combinations work cleanly; zero sign-inversion confusion between physics gravity and screen coordinates.
- **Cons**: Slight extra arithmetic using `fractions.Fraction` at frame boundaries (negligible cost: once per tick).
