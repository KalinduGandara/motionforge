# Galton Board

320 balls drop through 12 rows of pegs. At every peg a ball goes left or right with a 50/50
coin flip (`self.py_rng`). The bins fill into a binomial distribution, then the expected bell
curve is drawn over the stacks.

Hook: "Every bounce is random... but together". Each landing plucks a note by bin (root in
the centre, higher toward the edges), so the shape is audible too.

Motion is analytic (hops between pegs, then free fall), not rigid-body physics, so 300+ balls
stay cheap. Landing notes are scheduled at the exact landing time.

| Key | Default | Meaning |
|---|---|---|
| `rows` | 12 | Peg rows (bins = rows + 1) |
| `balls` | 320 | Balls dropped |
| `drop_every` | 0.055 | Seconds between drops |
| `hop_time` | 0.085 | Seconds per peg row |
| `peg_spacing` | 66 | Horizontal peg gap (px), also bin width |
| `balls_per_stack_row` | 3 | Balls side by side in a bin |
