"""Optional Pymunk rigid-body physics backend (lazily imported)."""

from __future__ import annotations

import math
from typing import Any

from motionforge.core.config import PhysicsConfig
from motionforge.core.events import CollisionEvent
from motionforge.core.exceptions import BackendUnavailableError
from motionforge.physics.backend import BodyState
from motionforge.physics.collision import ContactRecord, ContactTracker
from motionforge.scene.entity import BodyType, Entity, ShapeKind


def is_pymunk_available() -> bool:
    """Return True if the optional ``pymunk`` package can be imported."""
    try:
        import pymunk  # noqa: F401
    except ImportError:
        return False
    return True


class PymunkBackend:
    """Rigid-body physics backend powered by Pymunk.

    Supports dynamic, static, and kinematic bodies, mass, friction, restitution,
    collision filtering, constraints/joints, and segmented-arc rotating rings
    with openings.
    """

    def __init__(
        self,
        config: PhysicsConfig | None = None,
        *,
        substeps: int = 2,
    ) -> None:
        try:
            import pymunk
        except ImportError as exc:
            raise BackendUnavailableError(
                "The 'pymunk' physics backend requires the optional pymunk package. "
                "Install it with: pip install motionforge[pymunk]"
            ) from exc

        self._pymunk: Any = pymunk
        cfg = config or PhysicsConfig()
        self.gravity: tuple[float, float] = (float(cfg.gravity[0]), float(cfg.gravity[1]))
        self.base_substeps: int = max(1, int(substeps))

        self._space: Any = pymunk.Space()
        self._space.gravity = self.gravity
        self._space.iterations = int(cfg.iterations)
        if cfg.damping > 0.0:
            self._space.damping = max(0.01, min(1.0, 1.0 - cfg.damping * 0.1))

        self._entities: dict[str, Entity] = {}
        self._bodies: dict[str, Any] = {}
        self._shapes: dict[str, list[Any]] = {}
        self._shape_to_id: dict[int, str] = {}
        self._tracker = ContactTracker()
        self._events: list[CollisionEvent] = []

        self._install_collision_handler()

    def _install_collision_handler(self) -> None:
        """Install default collision callback compatible with Pymunk 6.x and 7.x."""

        def _post_solve(arbiter: Any, _space: Any, _data: Any = None) -> None:
            shape_a, shape_b = arbiter.shapes
            id_a = self._shape_to_id.get(id(shape_a))
            id_b = self._shape_to_id.get(id(shape_b))
            if id_a is None or id_b is None or id_a == id_b:
                return
            ent_a = self._entities.get(id_a)
            ent_b = self._entities.get(id_b)
            if ent_a is None or ent_b is None:
                return
            cps = arbiter.contact_point_set
            if cps.points:
                pt = cps.points[0].point_a
                pos = (float(pt.x), float(pt.y))
            else:
                pos = ent_a.position
            n = cps.normal
            normal = (float(n.x), float(n.y))
            imp = arbiter.total_impulse
            impulse_mag = float(math.hypot(imp.x, imp.y))
            rel_v = (
                ent_a.velocity[0] - ent_b.velocity[0],
                ent_a.velocity[1] - ent_b.velocity[1],
            )
            rel_speed = float(math.hypot(rel_v[0], rel_v[1]))
            self._tracker.record(
                ContactRecord(
                    entity_a=ent_a,
                    entity_b=ent_b,
                    position=pos,
                    normal=normal,
                    relative_speed=rel_speed,
                    impulse=impulse_mag,
                )
            )

        def _begin_sensor(arbiter: Any, _space: Any, _data: Any = None) -> bool:
            shape_a, shape_b = arbiter.shapes
            if shape_a.sensor or shape_b.sensor:
                _post_solve(arbiter, _space, _data)
            return True

        if hasattr(self._space, "on_collision"):
            # Pymunk 7+ API
            self._space.on_collision(begin=_begin_sensor, post_solve=_post_solve)
        else:
            # Pymunk 6.x API
            handler = self._space.add_default_collision_handler()
            handler.begin = _begin_sensor
            handler.post_solve = _post_solve

    @property
    def space(self) -> Any:
        """Access underlying ``pymunk.Space`` for advanced constraints."""
        return self._space

    def _build_shapes(self, body: Any, entity: Entity) -> list[Any]:
        pm = self._pymunk
        shapes: list[Any] = []

        if entity.shape == ShapeKind.CIRCLE:
            shapes.append(pm.Circle(body, max(1.0, entity.radius)))
        elif entity.shape == ShapeKind.RECTANGLE:
            shapes.append(
                pm.Poly.create_box(body, (max(1.0, entity.width), max(1.0, entity.height)))
            )
        elif entity.shape == ShapeKind.POLYGON and len(entity.points) >= 3:
            shapes.append(pm.Poly(body, entity.points))
        elif entity.shape == ShapeKind.LINE:
            cx, cy = entity.position
            a = (entity.start[0] - cx, entity.start[1] - cy)
            b = (entity.end[0] - cx, entity.end[1] - cy)
            shapes.append(pm.Segment(body, a, b, max(1.0, entity.thickness * 0.5)))
        elif entity.shape == ShapeKind.RING:
            # Represent hollow ring (optionally with an opening) as thin segments.
            num_segments = max(24, min(96, int(entity.radius * 0.25)))
            gap = max(0.0, min(math.tau - 0.05, entity.gap_angle))
            solid_span = math.tau - gap
            start_a = gap * 0.5
            seg_step = solid_span / num_segments
            half_thick = max(1.0, entity.thickness * 0.5)
            r = max(2.0, entity.radius)
            for i in range(num_segments):
                a0 = start_a + i * seg_step
                a1 = start_a + (i + 1) * seg_step
                p0 = (math.cos(a0) * r, math.sin(a0) * r)
                p1 = (math.cos(a1) * r, math.sin(a1) * r)
                shapes.append(pm.Segment(body, p0, p1, half_thick))
        else:
            shapes.append(pm.Circle(body, max(1.0, entity.radius)))

        shape_filter = pm.ShapeFilter(
            categories=entity.collision_group,
            mask=entity.collision_mask,
        )
        for s in shapes:
            s.elasticity = max(0.0, min(1.5, float(entity.restitution)))
            s.friction = max(0.0, float(entity.friction))
            s.sensor = bool(entity.is_sensor)
            s.filter = shape_filter
        return shapes

    def add_entity(self, entity: Entity) -> None:
        if entity.body_type == BodyType.NONE:
            return
        if entity.id in self._bodies:
            self.remove_body(entity.id)

        pm = self._pymunk
        if entity.body_type == BodyType.DYNAMIC:
            mass = max(1e-3, float(entity.mass))
            if entity.shape == ShapeKind.CIRCLE:
                moment = pm.moment_for_circle(mass, 0.0, max(1.0, entity.radius))
            elif entity.shape == ShapeKind.RECTANGLE:
                moment = pm.moment_for_box(mass, (max(1.0, entity.width), max(1.0, entity.height)))
            else:
                moment = pm.moment_for_circle(mass, 0.0, max(1.0, entity.radius))
            body = pm.Body(mass, moment, body_type=pm.Body.DYNAMIC)
        elif entity.body_type == BodyType.KINEMATIC:
            body = pm.Body(body_type=pm.Body.KINEMATIC)
        else:
            body = pm.Body(body_type=pm.Body.STATIC)

        body.position = entity.position
        body.velocity = entity.velocity
        body.angle = entity.rotation
        body.angular_velocity = entity.angular_velocity

        shapes = self._build_shapes(body, entity)
        self._space.add(body, *shapes)

        self._entities[entity.id] = entity
        self._bodies[entity.id] = body
        self._shapes[entity.id] = shapes
        for s in shapes:
            self._shape_to_id[id(s)] = entity.id

    def add_body(self, body: Any) -> None:
        if hasattr(body, "entity"):
            self.add_entity(body.entity)

    def remove_body(self, body_id: str) -> None:
        body = self._bodies.pop(body_id, None)
        shapes = self._shapes.pop(body_id, [])
        self._entities.pop(body_id, None)
        for s in shapes:
            self._shape_to_id.pop(id(s), None)
            if s in self._space.shapes:
                self._space.remove(s)
        if body is not None and body in self._space.bodies:
            self._space.remove(body)
        self._tracker.remove_entity(body_id)

    def update_body(self, entity: Entity) -> None:
        if entity.body_type == BodyType.NONE:
            self.remove_body(entity.id)
            return
        body = self._bodies.get(entity.id)
        if body is None:
            self.add_entity(entity)
            return

        # Rebuild shapes if geometry properties changed
        geom_dirty = bool(
            entity._physics_dirty_fields
            & {
                "radius",
                "width",
                "height",
                "thickness",
                "gap_angle",
                "points",
                "start",
                "end",
                "body_type",
            }
        )
        if geom_dirty:
            self.add_entity(entity)
            return

        body.position = entity.position
        body.velocity = entity.velocity
        body.angle = entity.rotation
        body.angular_velocity = entity.angular_velocity
        for s in self._shapes.get(entity.id, []):
            s.elasticity = max(0.0, min(1.5, float(entity.restitution)))
            s.friction = max(0.0, float(entity.friction))
            s.sensor = bool(entity.is_sensor)

    def add_pin_joint(
        self,
        entity_a: Entity,
        entity_b: Entity,
        anchor_a: tuple[float, float] = (0.0, 0.0),
        anchor_b: tuple[float, float] = (0.0, 0.0),
    ) -> Any:
        """Connect two entities with a Pymunk PinJoint constraint."""
        body_a = self._bodies[entity_a.id]
        body_b = self._bodies[entity_b.id]
        joint = self._pymunk.PinJoint(body_a, body_b, anchor_a, anchor_b)
        self._space.add(joint)
        return joint

    def add_pivot_joint(
        self, entity_a: Entity, entity_b: Entity, pivot: tuple[float, float]
    ) -> Any:
        """Connect two entities with a Pymunk PivotJoint at a world point."""
        body_a = self._bodies[entity_a.id]
        body_b = self._bodies[entity_b.id]
        joint = self._pymunk.PivotJoint(body_a, body_b, pivot)
        self._space.add(joint)
        return joint

    def step(self, dt: float, *, time: float = 0.0, tick: int = 0) -> None:
        self._space.gravity = self.gravity
        sub_dt = dt / self.base_substeps
        for _ in range(self.base_substeps):
            self._space.step(sub_dt)
        self._events = self._tracker.finalize_tick(time=time, tick=tick)

    def get_state(self, body_id: str) -> BodyState | None:
        body = self._bodies.get(body_id)
        if body is None:
            return None
        return BodyState(
            position=(float(body.position.x), float(body.position.y)),
            velocity=(float(body.velocity.x), float(body.velocity.y)),
            rotation=float(body.angle),
            angular_velocity=float(body.angular_velocity),
        )

    def sync_to_entities(self) -> None:
        for body_id, body in self._bodies.items():
            ent = self._entities.get(body_id)
            if ent is None:
                continue
            ent._apply_physics_state(
                (float(body.position.x), float(body.position.y)),
                (float(body.velocity.x), float(body.velocity.y)),
                float(body.angle),
                float(body.angular_velocity),
            )

    def collect_events(self) -> list[CollisionEvent]:
        events = self._events
        self._events = []
        return events

    def query_region(self, min_x: float, min_y: float, max_x: float, max_y: float) -> list[str]:
        bb = self._pymunk.BB(min_x, min_y, max_x, max_y)
        hits = self._space.bb_query(bb, self._pymunk.ShapeFilter())
        seen: set[str] = set()
        result: list[str] = []
        for shape in hits:
            eid = self._shape_to_id.get(id(shape))
            if eid is not None and eid not in seen:
                seen.add(eid)
                result.append(eid)
        return result

    def clear(self) -> None:
        for body_id in list(self._bodies.keys()):
            self.remove_body(body_id)
        self._tracker.clear()
        self._events.clear()
