# Doubling Bar

A bar a little shorter than the ring's diameter spins in the centre. One ball starts inside.
Every time the bar hits a ball, that ball splits in two. Both halves fly off the bar, so the
count grows exponentially until the ring is full (`max_balls`), then the caption reads **FULL!**.

```bash
motionforge render examples/doubling_bar/scene.py \
    --config examples/doubling_bar/config.yaml --output output/doubling_bar.mp4
```

## Parameters (`scene:`)

| Key | Default | Meaning |
|---|---|---|
| `ring_radius` | 430 | Ring radius |
| `ball_radius` | 22 | Ball radius |
| `max_balls` | 250 | Ball count that counts as "full" |
| `bar_gap` | 140 | Bar length = diameter − `bar_gap`. Each end gap (`bar_gap / 2`) must exceed a ball diameter so balls can pass around the bar |
| `bar_speed` | 2.0 | Bar angular speed (rad/s) |
| `split_speed` | 520 | Speed of both halves after a split |
| `split_cooldown` | 0.3 | Seconds before the same ball can split again |
