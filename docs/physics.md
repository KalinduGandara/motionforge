# Physics Backends

MotionForge separates simulation logic from any single physics library through `PhysicsBackend` (`motionforge.physics.backend`).

## Coordinate & Property Ownership Rules

- **Gravity**: Default `[0, 980]` in world units/s² (`+Y` is down).
- **Ownership**: Mutating `entity.position`, `entity.velocity`, `entity.rotation`, `entity.radius`, or `entity.gap_angle` from scene code or `Timeline` marks the entity dirty and syncs cleanly to the physics backend before the next tick step.
- **Collision Lifecycle**: Both backends use `ContactTracker` to emit deterministic `CollisionPhase.BEGIN`, `PERSIST`, and `END` events, deduplicating multi-substep hits within a single tick.

## Backend Comparison & Documented Limitations

| Capability | `custom` (Built-In) | `pymunk` (Optional Extra) |
|---|---|---|
| Dynamic circles | Yes | Yes |
| Dynamic boxes / polygons with rotational inertia | No (circles only as dynamic) | Yes |
| Static / kinematic rings with rotating gaps | Exact analytical + rim caps | Multi-segment hollow ring approximation |
| Static / kinematic rectangles, lines, polygons | Yes (exact OBB + edge tests) | Yes |
| Adaptive substep tunneling protection | Yes (up to 16 substeps) | Fixed substeps (`simulation.substeps`) |
| Rigid-body joints / constraints | Not supported | Yes (`add_pin_joint`, `add_pivot_joint`, `space`) |
| Friction & tangential torque | Linear friction only (no angular spin transfer) | Full rigid-body friction & rotational impulse |
| Zero extra dependencies | Yes | Requires `pip install motionforge[pymunk]` |

Choose `custom` for crisp stylized animations (bouncing/growing balls, rotating escape rings, mirror reflections, chain reactions). Choose `pymunk` for multi-body rigid simulations with stacking, paddles, or joints (such as `examples/marble_race/`).
