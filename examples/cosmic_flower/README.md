# Cosmic Flower

Earth and Venus orbit the Sun at their real periods. Every 3 days a line is drawn between them.
After 8 years the lines form a five-petal rose, because 8 Earth years ≈ 13 Venus years and Venus
laps Earth 5 times in that span. Each lap (inferior conjunction) rings a bell as its petal forms.

Hook: "Draw a line between Earth and Venus every 3 days for 8 years". Try `inner: mercury` or
`outer: mars` (with `inner: earth`) for other patterns.

Orbits are circular and coplanar (mean distances), which is close enough to show the pattern.

| Key | Default | Meaning |
|---|---|---|
| `outer` / `inner` | earth / venus | Planets (earth, venus, mars, mercury, jupiter) |
| `years` | 8 | Earth years to draw |
| `line_every_days` | 3 | Days between lines |
| `draw_seconds` | 18 | Video seconds for the full span |
| `outer_orbit_px` | 450 | Outer orbit radius (px) |
