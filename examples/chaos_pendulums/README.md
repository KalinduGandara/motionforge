# Chaos Pendulums

100 double pendulums start 0.00001° apart, so for the first few seconds they look like one.
The gap grows about tenfold every second or two until they fan out into a rainbow. At
`rewind_at` the motion plays backwards at 2× and they all fold back into one pendulum.

Hook: "100 pendulums, 0.00001° apart — watch 0:10". The rewind gives the loop ending.

Physics: equal-mass double pendulum, RK4 at the tick rate (NumPy, vectorised). The rewind
replays recorded states, so it returns exactly to the start. Every 10th pendulum plucks a note
when its upper arm swings through the bottom: one chord while in sync, scattered notes in chaos.

| Key | Default | Meaning |
|---|---|---|
| `pendulums` | 100 | Number of pendulums |
| `spread_degrees` | 0.00001 | Starting angle gap between neighbours |
| `start_degrees` | 125 | Starting angle of both arms (110–160 is chaotic) |
| `arm_length` | 230 | Arm length (px) |
| `rewind_at` | 13 | Seconds before rewinding |
| `rewind_speed` | 2 | Rewind speed multiplier |
