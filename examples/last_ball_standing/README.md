# Last Ball Standing

Eight coloured balls, each with HP shown on it, bounce in a ring that slowly shrinks. When two
balls collide, the one that was driving into the other harder (larger velocity component along
the contact line) is the attacker, and the other loses 1 HP. At 0 HP a ball explodes; the
attacker gains HP and grows, so a leader can snowball. Last one left wins.

Hook: "WHO WINS?" on screen invites a pick in the comments. Change `simulation.seed` for a new
fight with a different winner.

All balls keep a constant speed, and wall bounces get a small nudge toward the centre (a "rough" wall), so the fight never stalls. A typical fight lasts 19–23s.

| Key | Default | Meaning |
|---|---|---|
| `fighters` | 8 | Number of balls (max 8) |
| `hp` | 5 | Starting HP |
| `speed` | 600 | Cruising speed (px/s) |
| `kill_bonus` | 3 | HP gained per knockout |
| `grow_per_kill` | 6 | Radius gained per knockout |
| `ring_start` / `ring_end` | 470 / 175 | Ring radius at start / after `shrink_seconds` |
