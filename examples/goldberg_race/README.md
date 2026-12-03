# Goldberg Race

Four marbles race down a tall Rube-Goldberg-style machine (about 9000 world units). The camera scrolls down after the leading marble, with a live leaderboard, race clock, and a progress minimap on the right edge. A typical race runs 45–55 seconds.

Stages, top to bottom:

1. **Starting gate** — countdown, then a split trapdoor drops all four marbles.
2. **Zigzag** — alternating ramps.
3. **Spinners** — rotating kinematic crosses and pegs.
4. **Seesaws** — pivoted dynamic planks (Pymunk pivot joints) that tip under the marbles.
5. **Hopper doors** — a funnel with timed sliding doors that hold and release marbles in groups.
6. **Wheels** — four spinning six-arm wheels.
7. **Pegs** — peg field with three kicker bumpers.
8. **Drop** — steeper zigzag.
9. **Hammers** — stomping hammers over a sloped floor (they always leave a gap, so they never trap a marble).
10. **Finish** — narrow chute, finish line, collection bin.

Requires the Pymunk backend (`physics.backend: pymunk`) for the seesaw joints. If a marble stays still for 3 seconds, the machine gives it a small jolt; with the default config this never fires.

Tune timing and mechanisms under `scene:` in `config.yaml` (`hopper_period`, `hopper_open`, `spinner_speed`, `wheel_speed`, `bumper_kick`, `camera_lead`). Change `simulation.seed` for a different race result.

## Commands

```bash
motionforge preview examples/goldberg_race/scene.py --config examples/goldberg_race/config.yaml
motionforge render examples/goldberg_race/scene.py \
    --config examples/goldberg_race/config.yaml \
    --output output/goldberg_race.mp4
```
