# Pendulum Wave

15 pendulums hang from one pivot. Pendulum *k* makes `base_swings + k` swings per
`cycle_seconds`, so they start in a line, form travelling waves, split into two rows at half
time, scatter, and line up again exactly at the end of the cycle. Each pendulum plucks its own
pentatonic note at its right-hand extreme, so the rhythm follows the pattern.

No physics: motion is analytic (θ = A·cos(2πft)), and rod lengths follow real pendulums
(L ∝ 1/f²). Note times are computed exactly, not rounded to the tick.

| Key | Default | Meaning |
|---|---|---|
| `pendulums` | 15 | Number of pendulums |
| `cycle_seconds` | 30 | Time until they realign (match `video.duration`) |
| `base_swings` | 20 | Swings per cycle for the longest pendulum |
| `amplitude` | 0.42 | Swing amplitude (rad) |
| `longest_length` | 1150 | Longest rod length (px) |
| `pivot_y` | -720 | Pivot height |
