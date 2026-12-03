# Territory War

Two balls fight over a 14×14 tile grid. Cyan starts on the left, pink on the right. A ball passes
through its own tiles and bounces off enemy tiles, converting each one it hits. The bar and score
at the top track the split. After 27s the leader is declared the winner.

How it works: each tile's `collision_group` is its owner's team bit, and each ball's
`collision_mask` holds only the walls and the enemy bit. Flipping a tile changes its color and
`collision_group`. Ball speed is held constant in `update()` so the fight never slows down.

| Key | Default | Meaning |
|---|---|---|
| `grid` | 14 | Tiles per side |
| `cell_size` | 60 | Tile size (px) |
| `ball_radius` | 14 | Ball radius |
| `ball_speed` | 900 | Constant ball speed |
| `board_y` | 80 | Vertical centre of the board |
