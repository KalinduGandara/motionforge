# ADR-005: Lightweight Composed Entities and Deferred World Mutations

## Status
Accepted

## Context
Full Entity-Component-System (ECS) architectures add heavy boilerplate for scene authors, while deep OOP inheritance hierarchies become rigid when combining shapes, physics bodies, and visual effects. Additionally, removing or spawning entities during physics collision callbacks corrupts active iterators and physics spaces.

## Decision
1. **Composed `Entity` + Convenience Factories**: `Entity` is a single lightweight class holding transform properties (`position`, `velocity`, `rotation`, `scale`), visual properties (`color`, `opacity`, `layer`, `shape`), an optional `PhysicsBody`, attached `effects`, `tags`, and `metadata`. Ergonomic factory constructors (`Circle`, `Ring`, `Arc`, `Rectangle`, `Polygon`, `Line`, `Text`, `Sprite`, `ParticleEmitter`) build configured `Entity` instances cleanly.
2. **Deferred Mutations**: `World` exposes `begin_deferred()` / `flush()` used automatically during physics steps and event dispatch. Calling `world.add(...)` or `world.remove(...)` inside `on_collision` queues the operation safely and applies it deterministically right after event dispatch, cleaning up physics bodies, event subscriptions, and effects.
3. **Curated Public API**: `motionforge.api` re-exports all scene-authoring symbols so users write `from motionforge import Scene, Circle, Ring, Glow, Trail, Sound`.

## Trade-offs
- **Pros**: Concise, readable scenes in 30–60 lines of Python; safe mutation semantics; easy to extend with custom shapes or effects without subclass explosion.
- **Cons**: Less cache-oriented than a data-oriented Archetype ECS for 100,000+ entities (well beyond the target scale of 1–2,000 entities + bounded particle systems).
