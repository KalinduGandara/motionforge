"""Built-in analytical 2D physics backend with substepped tunneling prevention."""

from __future__ import annotations

import math

from motionforge.core.config import PhysicsConfig
from motionforge.core.events import CollisionEvent
from motionforge.physics.backend import BodyState
from motionforge.physics.body import PhysicsBody
from motionforge.physics.collision import ContactRecord, ContactTracker
from motionforge.physics.geometry import (
    angle_in_gap,
    closest_point_on_segment,
    normalize_angle,
    rectangle_world_vertices,
    transform_points,
    vec_dot,
)
from motionforge.scene.entity import BodyType, Entity, ShapeKind


class CustomPhysicsBackend:
    """Deterministic analytical physics engine ideal for stylized 2D animations.

    Supports:
    - Linear integration with gravity, acceleration, and damping
    - Circle-circle elastic/inelastic collisions with mass ratios
    - Circle-ring collisions (interior, exterior, rotating gaps, and gap rim caps)
    - Circle-line segment, circle-rectangle, and circle-polygon collisions
    - Sensor triggers (events without impulse resolution)
    - Adaptive substepping to prevent high-speed tunneling
    """

    def __init__(
        self,
        config: PhysicsConfig | None = None,
        *,
        substeps: int = 2,
    ) -> None:
        cfg = config or PhysicsConfig()
        self.gravity: tuple[float, float] = (float(cfg.gravity[0]), float(cfg.gravity[1]))
        self.default_restitution: float = float(cfg.restitution)
        self.default_damping: float = float(cfg.damping)
        self.base_substeps: int = max(1, int(substeps))

        self._bodies: dict[str, PhysicsBody] = {}
        self._tracker = ContactTracker()
        self._events: list[CollisionEvent] = []

    def add_entity(self, entity: Entity) -> None:
        if entity.body_type == BodyType.NONE:
            return
        self._bodies[entity.id] = PhysicsBody.from_entity(entity)

    def add_body(self, body: PhysicsBody) -> None:
        self._bodies[body.id] = body

    def remove_body(self, body_id: str) -> None:
        self._bodies.pop(body_id, None)
        self._tracker.remove_entity(body_id)

    def update_body(self, entity: Entity) -> None:
        body = self._bodies.get(entity.id)
        if body is None:
            if entity.body_type != BodyType.NONE:
                self.add_entity(entity)
            return
        if entity.body_type == BodyType.NONE:
            self.remove_body(entity.id)
            return
        body.sync_from_entity(entity)

    def get_state(self, body_id: str) -> BodyState | None:
        body = self._bodies.get(body_id)
        if body is None:
            return None
        return BodyState(
            position=body.position,
            velocity=body.velocity,
            rotation=body.rotation,
            angular_velocity=body.angular_velocity,
        )

    def sync_to_entities(self) -> None:
        for body in self._bodies.values():
            body.entity._apply_physics_state(
                body.position,
                body.velocity,
                body.rotation,
                body.angular_velocity,
            )

    def collect_events(self) -> list[CollisionEvent]:
        events = self._events
        self._events = []
        return events

    def query_region(self, min_x: float, min_y: float, max_x: float, max_y: float) -> list[str]:
        hits: list[str] = []
        for body_id, body in self._bodies.items():
            bmin_x, bmin_y, bmax_x, bmax_y = body.aabb()
            if bmax_x >= min_x and bmin_x <= max_x and bmax_y >= min_y and bmin_y <= max_y:
                hits.append(body_id)
        return hits

    def clear(self) -> None:
        self._bodies.clear()
        self._tracker.clear()
        self._events.clear()

    def _compute_substeps(self, dt: float) -> int:
        """Increase substeps automatically if a fast circle would move >40% of its radius."""
        substeps = self.base_substeps
        for body in self._bodies.values():
            if body.body_type == BodyType.DYNAMIC and body.shape == ShapeKind.CIRCLE:
                speed = math.hypot(body.velocity[0], body.velocity[1])
                safe_step = max(2.0, body.radius * 0.4)
                needed = math.ceil((speed * dt) / safe_step)
                if needed > substeps:
                    substeps = min(16, needed)
        return substeps

    def step(self, dt: float, *, time: float = 0.0, tick: int = 0) -> None:
        substeps = self._compute_substeps(dt)
        sub_dt = dt / substeps
        gx, gy = self.gravity

        bodies = list(self._bodies.values())
        dynamic_circles = [
            b for b in bodies if b.body_type == BodyType.DYNAMIC and b.shape == ShapeKind.CIRCLE
        ]
        static_or_kin = [b for b in bodies if b.body_type != BodyType.DYNAMIC]

        for _ in range(substeps):
            # 1. Integrate kinematic and dynamic bodies.
            for body in bodies:
                if body.body_type == BodyType.DYNAMIC:
                    ax = gx * body.gravity_scale + body.acceleration[0]
                    ay = gy * body.gravity_scale + body.acceleration[1]
                    vx = body.velocity[0] + ax * sub_dt
                    vy = body.velocity[1] + ay * sub_dt
                    damp = body.damping if body.damping > 0.0 else self.default_damping
                    if damp > 0.0:
                        factor = max(0.0, 1.0 - damp * sub_dt)
                        vx *= factor
                        vy *= factor
                    body.velocity = (vx, vy)
                    body.position = (
                        body.position[0] + vx * sub_dt,
                        body.position[1] + vy * sub_dt,
                    )
                    if body.angular_velocity != 0.0:
                        body.rotation = normalize_angle(
                            body.rotation + body.angular_velocity * sub_dt
                        )
                elif body.body_type == BodyType.KINEMATIC:
                    if body.velocity[0] != 0.0 or body.velocity[1] != 0.0:
                        body.position = (
                            body.position[0] + body.velocity[0] * sub_dt,
                            body.position[1] + body.velocity[1] * sub_dt,
                        )
                    if body.angular_velocity != 0.0:
                        body.rotation = normalize_angle(
                            body.rotation + body.angular_velocity * sub_dt
                        )

            # 2. Dynamic circle vs dynamic circle collisions.
            n_dyn = len(dynamic_circles)
            for i in range(n_dyn):
                a = dynamic_circles[i]
                for j in range(i + 1, n_dyn):
                    b = dynamic_circles[j]
                    if a.can_collide_with(b):
                        self._resolve_circle_circle(a, b)

            # 3. Dynamic circle vs static/kinematic geometry.
            for circle in dynamic_circles:
                for other in static_or_kin:
                    if not circle.can_collide_with(other):
                        continue
                    if other.shape == ShapeKind.RING:
                        self._resolve_circle_ring(circle, other)
                    elif other.shape == ShapeKind.CIRCLE:
                        self._resolve_circle_circle(circle, other)
                    elif other.shape == ShapeKind.LINE:
                        self._resolve_circle_segment(
                            circle, other, other.start, other.end, other.thickness * 0.5
                        )
                    elif other.shape == ShapeKind.RECTANGLE:
                        self._resolve_circle_rectangle(circle, other)
                    elif other.shape == ShapeKind.POLYGON:
                        self._resolve_circle_polygon(circle, other)

        self._events = self._tracker.finalize_tick(time=time, tick=tick)

    def _resolve_circle_circle(self, a: PhysicsBody, b: PhysicsBody) -> None:
        dx = b.position[0] - a.position[0]
        dy = b.position[1] - a.position[1]
        min_dist = a.radius + b.radius
        dist_sq = dx * dx + dy * dy
        if dist_sq >= min_dist * min_dist:
            return

        dist = math.sqrt(dist_sq)
        if dist > 1e-9:
            nx, ny = dx / dist, dy / dist
        else:
            nx, ny = 1.0, 0.0

        overlap = min_dist - dist
        contact_pos = (a.position[0] + nx * a.radius, a.position[1] + ny * a.radius)

        rvx = b.velocity[0] - a.velocity[0]
        rvy = b.velocity[1] - a.velocity[1]
        vel_along_normal = rvx * nx + rvy * ny
        rel_speed = abs(vel_along_normal)

        if a.is_sensor or b.is_sensor:
            self._tracker.record(
                ContactRecord(
                    entity_a=a.entity,
                    entity_b=b.entity,
                    position=contact_pos,
                    normal=(nx, ny),
                    relative_speed=rel_speed,
                    impulse=0.0,
                )
            )
            return

        inv_mass_sum = a.inv_mass + b.inv_mass
        if inv_mass_sum <= 0.0:
            return

        # Positional separation
        sep_a = overlap * (a.inv_mass / inv_mass_sum)
        sep_b = overlap * (b.inv_mass / inv_mass_sum)
        if a.inv_mass > 0.0:
            a.position = (a.position[0] - nx * sep_a, a.position[1] - ny * sep_a)
        if b.inv_mass > 0.0:
            b.position = (b.position[0] + nx * sep_b, b.position[1] + ny * sep_b)

        # Impulse resolution (only if approaching)
        impulse_mag = 0.0
        if vel_along_normal < 0.0:
            restitution = a.restitution * b.restitution
            j = -(1.0 + restitution) * vel_along_normal / inv_mass_sum
            impulse_mag = abs(j)
            jx, jy = j * nx, j * ny
            if a.inv_mass > 0.0:
                a.velocity = (a.velocity[0] - jx * a.inv_mass, a.velocity[1] - jy * a.inv_mass)
            if b.inv_mass > 0.0:
                b.velocity = (b.velocity[0] + jx * b.inv_mass, b.velocity[1] + jy * b.inv_mass)

        self._tracker.record(
            ContactRecord(
                entity_a=a.entity,
                entity_b=b.entity,
                position=contact_pos,
                normal=(nx, ny),
                relative_speed=rel_speed,
                impulse=impulse_mag,
            )
        )

    def _resolve_circle_ring(self, ball: PhysicsBody, ring: PhysicsBody) -> None:
        dx = ball.position[0] - ring.position[0]
        dy = ball.position[1] - ring.position[1]
        dist = math.hypot(dx, dy)
        half_thick = max(0.5, ring.thickness * 0.5)
        inner_r = max(1.0, ring.radius - half_thick)
        outer_r = ring.radius + half_thick

        # Quick reject: ball well inside or well outside ring shell
        if dist + ball.radius < inner_r:
            return
        if dist - ball.radius > outer_r:
            return

        theta = math.atan2(dy, dx) if dist > 1e-9 else 0.0
        in_gap = angle_in_gap(theta, ring.rotation, ring.gap_angle)

        if in_gap:
            # Check collision against the two solid rim caps at the edges of the gap.
            half_gap = ring.gap_angle * 0.5
            for cap_angle in (ring.rotation - half_gap, ring.rotation + half_gap):
                cx = ring.position[0] + math.cos(cap_angle) * ring.radius
                cy = ring.position[1] + math.sin(cap_angle) * ring.radius
                self._resolve_circle_point(
                    ball,
                    ring,
                    (cx, cy),
                    cap_radius=half_thick,
                    surface_vel=self._ring_point_velocity(ring, cap_angle),
                )
            return

        if dist <= 1e-9:
            return
        rx, ry = dx / dist, dy / dist

        # Determine whether the ball is hitting the interior wall or exterior wall.
        if dist <= ring.radius:
            # Interior collision: normal points inward toward ring center.
            nx, ny = -rx, -ry
            overlap = (dist + ball.radius) - inner_r
            if overlap <= 0.0:
                return
            contact_pos = (ring.position[0] + rx * inner_r, ring.position[1] + ry * inner_r)
        else:
            # Exterior collision: normal points outward away from ring center.
            nx, ny = rx, ry
            overlap = outer_r - (dist - ball.radius)
            if overlap <= 0.0:
                return
            contact_pos = (ring.position[0] + rx * outer_r, ring.position[1] + ry * outer_r)

        surface_vel = self._ring_point_velocity(ring, theta)
        self._apply_static_surface_response(ball, ring, contact_pos, (nx, ny), overlap, surface_vel)

    @staticmethod
    def _ring_point_velocity(ring: PhysicsBody, angle: float) -> tuple[float, float]:
        if ring.angular_velocity == 0.0:
            return ring.velocity
        # Tangential velocity for clockwise-positive angle in Y-down space:
        # d/dt (R cos(a), R sin(a)) = (-R sin(a) * w, R cos(a) * w)
        tx = -math.sin(angle) * ring.radius * ring.angular_velocity
        ty = math.cos(angle) * ring.radius * ring.angular_velocity
        return (ring.velocity[0] + tx, ring.velocity[1] + ty)

    def _resolve_circle_point(
        self,
        ball: PhysicsBody,
        owner: PhysicsBody,
        point: tuple[float, float],
        *,
        cap_radius: float,
        surface_vel: tuple[float, float] = (0.0, 0.0),
    ) -> None:
        dx = ball.position[0] - point[0]
        dy = ball.position[1] - point[1]
        min_dist = ball.radius + cap_radius
        dist_sq = dx * dx + dy * dy
        if dist_sq >= min_dist * min_dist:
            return
        dist = math.sqrt(dist_sq)
        nx, ny = (dx / dist, dy / dist) if dist > 1e-9 else (1.0, 0.0)
        overlap = min_dist - dist
        contact_pos = (point[0] + nx * cap_radius, point[1] + ny * cap_radius)
        self._apply_static_surface_response(
            ball, owner, contact_pos, (nx, ny), overlap, surface_vel
        )

    def _resolve_circle_segment(
        self,
        ball: PhysicsBody,
        owner: PhysicsBody,
        seg_a: tuple[float, float],
        seg_b: tuple[float, float],
        half_thickness: float = 0.0,
    ) -> bool:
        closest, _ = closest_point_on_segment(ball.position, seg_a, seg_b)
        dx = ball.position[0] - closest[0]
        dy = ball.position[1] - closest[1]
        min_dist = ball.radius + half_thickness
        dist_sq = dx * dx + dy * dy
        if dist_sq >= min_dist * min_dist:
            return False

        dist = math.sqrt(dist_sq)
        if dist > 1e-9:
            nx, ny = dx / dist, dy / dist
        else:
            # Fallback to segment perpendicular
            sx, sy = seg_b[0] - seg_a[0], seg_b[1] - seg_a[1]
            slen = math.hypot(sx, sy)
            nx, ny = (-sy / slen, sx / slen) if slen > 1e-9 else (0.0, -1.0)

        overlap = min_dist - dist
        surface_vel = self._rigid_surface_velocity(owner, closest)
        self._apply_static_surface_response(ball, owner, closest, (nx, ny), overlap, surface_vel)
        return True

    def _resolve_circle_rectangle(self, ball: PhysicsBody, rect: PhysicsBody) -> None:
        # Transform circle center into rectangle's local unrotated space for exact OBB test.
        cos_r = math.cos(-rect.rotation)
        sin_r = math.sin(-rect.rotation)
        dx = ball.position[0] - rect.position[0]
        dy = ball.position[1] - rect.position[1]
        lx = dx * cos_r - dy * sin_r
        ly = dx * sin_r + dy * cos_r

        hw = rect.width * 0.5
        hh = rect.height * 0.5
        clamped_x = max(-hw, min(hw, lx))
        clamped_y = max(-hh, min(hh, ly))

        diff_x = lx - clamped_x
        diff_y = ly - clamped_y
        dist_sq = diff_x * diff_x + diff_y * diff_y
        if dist_sq >= ball.radius * ball.radius:
            return

        if dist_sq > 1e-12:
            dist = math.sqrt(dist_sq)
            lnx, lny = diff_x / dist, diff_y / dist
            overlap = ball.radius - dist
        else:
            # Circle center is inside the rectangle: push out along nearest face.
            pen_x = hw - abs(lx)
            pen_y = hh - abs(ly)
            if pen_x < pen_y:
                lnx = 1.0 if lx >= 0.0 else -1.0
                lny = 0.0
                overlap = pen_x + ball.radius
                clamped_x = hw if lx >= 0.0 else -hw
            else:
                lnx = 0.0
                lny = 1.0 if ly >= 0.0 else -1.0
                overlap = pen_y + ball.radius
                clamped_y = hh if ly >= 0.0 else -hh

        # Rotate normal and contact point back to world coordinates.
        cos_w = math.cos(rect.rotation)
        sin_w = math.sin(rect.rotation)
        wnx = lnx * cos_w - lny * sin_w
        wny = lnx * sin_w + lny * cos_w
        contact_pos = (
            rect.position[0] + clamped_x * cos_w - clamped_y * sin_w,
            rect.position[1] + clamped_x * sin_w + clamped_y * cos_w,
        )
        surface_vel = self._rigid_surface_velocity(rect, contact_pos)
        self._apply_static_surface_response(
            ball, rect, contact_pos, (wnx, wny), overlap, surface_vel
        )

    def _resolve_circle_polygon(self, ball: PhysicsBody, poly: PhysicsBody) -> None:
        if len(poly.points) < 2:
            return
        verts = transform_points(poly.points, poly.position, poly.rotation)
        half_thick = max(0.0, poly.thickness * 0.5) if not poly.entity.fill else 0.0
        n = len(verts)
        for i in range(n):
            seg_a = verts[i]
            seg_b = verts[(i + 1) % n]
            self._resolve_circle_segment(ball, poly, seg_a, seg_b, half_thick)

    @staticmethod
    def _rigid_surface_velocity(
        body: PhysicsBody, point: tuple[float, float]
    ) -> tuple[float, float]:
        if body.angular_velocity == 0.0:
            return body.velocity
        rx = point[0] - body.position[0]
        ry = point[1] - body.position[1]
        return (
            body.velocity[0] - ry * body.angular_velocity,
            body.velocity[1] + rx * body.angular_velocity,
        )

    def _apply_static_surface_response(
        self,
        ball: PhysicsBody,
        other: PhysicsBody,
        contact_pos: tuple[float, float],
        normal: tuple[float, float],
        overlap: float,
        surface_vel: tuple[float, float],
    ) -> None:
        nx, ny = normal
        rvx = ball.velocity[0] - surface_vel[0]
        rvy = ball.velocity[1] - surface_vel[1]
        vn = vec_dot((rvx, rvy), (nx, ny))
        rel_speed = abs(vn)

        if ball.is_sensor or other.is_sensor:
            self._tracker.record(
                ContactRecord(
                    entity_a=ball.entity,
                    entity_b=other.entity,
                    position=contact_pos,
                    normal=(nx, ny),
                    relative_speed=rel_speed,
                    impulse=0.0,
                )
            )
            return

        # Push ball out of penetration
        ball.position = (ball.position[0] + nx * overlap, ball.position[1] + ny * overlap)

        impulse_mag = 0.0
        if vn < 0.0:
            restitution = ball.restitution * other.restitution
            delta_vn = -(1.0 + restitution) * vn
            impulse_mag = abs(delta_vn) * ball.mass

            vx = ball.velocity[0] + delta_vn * nx
            vy = ball.velocity[1] + delta_vn * ny

            # Optional tangential friction
            friction = max(ball.friction, other.friction)
            if friction > 0.0:
                tx, ty = -ny, nx
                vt = vec_dot((vx - surface_vel[0], vy - surface_vel[1]), (tx, ty))
                fric_damp = min(abs(vt), friction * abs(delta_vn))
                if abs(vt) > 1e-9:
                    sign = 1.0 if vt > 0.0 else -1.0
                    vx -= sign * fric_damp * tx
                    vy -= sign * fric_damp * ty

            ball.velocity = (vx, vy)

        self._tracker.record(
            ContactRecord(
                entity_a=ball.entity,
                entity_b=other.entity,
                position=contact_pos,
                normal=(nx, ny),
                relative_speed=rel_speed,
                impulse=impulse_mag,
            )
        )


def get_rectangle_vertices(entity: Entity) -> list[tuple[float, float]]:
    """Helper exported for debug rendering of rectangle colliders."""
    return rectangle_world_vertices(entity.position, entity.width, entity.height, entity.rotation)
