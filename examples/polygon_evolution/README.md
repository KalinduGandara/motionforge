# Polygon Evolution

A ball bounces under gravity inside a triangle. Each bounce adds one side, so the triangle becomes a
square, a pentagon, and so on. Each bounce plays a bell note one step higher. At `max_sides` the
label turns to **CIRCLE** and a chord plays.

How it works: on each bounce the polygon's `points` are replaced. The new polygon is rotated so an
edge faces the ball, and the ball is pulled in radially if it would sit outside the new wall.

| Key | Default | Meaning |
|---|---|---|
| `radius` | 430 | Polygon circumradius |
| `start_sides` | 3 | Starting shape |
| `max_sides` | 36 | Sides at which it counts as a circle |
| `ball_radius` | 22 | Ball radius |
| `ball_vx` | 380 | Initial horizontal speed |
