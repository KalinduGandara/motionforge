# ADR-002: Dual Physics Backends Behind a Minimal Protocol

## Status
Accepted

## Context
Satisfying 2D animations fall into two distinct categories:
1. Mathematical / stylized physics (perfectly elastic bouncing balls in rotating rings with gaps, growing circles, geometric mirror reflections, custom force fields) where rigid-body solvers introduce unwanted angular impulse, positional slop, or tunneling issues.
2. Multi-body rigid dynamics (marble races, stacked obstacles, friction, joints, spinning paddles) where a full impulse solver like Pymunk shines.

## Decision
Define a minimal `PhysicsBackend` protocol (`add_body`, `remove_body`, `update_body`, `step`, `get_state`, `collect_events`, `query_region`, `clear`) and provide two implementations:
1. **`CustomPhysicsBackend`** (built-in, zero extra deps): Analytical circle-circle, circle-segment, circle-polygon/rectangle, and circle-ring-with-gap collision resolution with automatic substepping to prevent tunneling, exact specular reflection, and deterministic `begin`/`persist`/`end` collision phase tracking.
2. **`PymunkBackend`** (optional extra `motionforge[pymunk]`, imported lazily): Wraps `pymunk.Space` for rigid bodies, mass, friction, collision filters, joints, and segmented-arc approximation of rotating rings with gaps.

## Trade-offs
- **Pros**: Core stays lightweight and mathematically crisp for stylized animations; rigid-body realism is one config switch (`physics.backend: pymunk`) away.
- **Cons**: The two backends do not have 100% identical capabilities (e.g., constraints/joints are Pymunk-only); differences are explicitly documented rather than emulated poorly.
