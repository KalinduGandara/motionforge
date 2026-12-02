"""PhysicsBody representation decoupled from rendering details."""

from __future__ import annotations

from dataclasses import dataclass, field

from motionforge.scene.entity import BodyType, Entity, ShapeKind


@dataclass(slots=True)
class PhysicsBody:
    """Internal physics representation synchronized with an ``Entity``."""

    id: str
    entity: Entity
    body_type: BodyType
    shape: ShapeKind
    position: tuple[float, float]
    velocity: tuple[float, float]
    acceleration: tuple[float, float]
    rotation: float
    angular_velocity: float
    mass: float
    inv_mass: float
    restitution: float
    friction: float
    damping: float
    gravity_scale: float
    radius: float
    width: float
    height: float
    thickness: float
    gap_angle: float
    points: list[tuple[float, float]] = field(default_factory=list)
    start: tuple[float, float] = (0.0, 0.0)
    end: tuple[float, float] = (0.0, 0.0)
    collision_group: int = 1
    collision_mask: int = 0xFFFF
    is_sensor: bool = False

    @classmethod
    def from_entity(cls, entity: Entity) -> PhysicsBody:
        is_dynamic = entity.body_type == BodyType.DYNAMIC
        mass = max(1e-6, float(entity.mass)) if is_dynamic else 0.0
        inv_mass = (1.0 / mass) if is_dynamic else 0.0
        return cls(
            id=entity.id,
            entity=entity,
            body_type=entity.body_type,
            shape=entity.shape,
            position=entity.position,
            velocity=entity.velocity,
            acceleration=entity.acceleration,
            rotation=entity.rotation,
            angular_velocity=entity.angular_velocity,
            mass=mass,
            inv_mass=inv_mass,
            restitution=entity.restitution,
            friction=entity.friction,
            damping=entity.damping,
            gravity_scale=entity.gravity_scale,
            radius=entity.radius,
            width=entity.width,
            height=entity.height,
            thickness=entity.thickness,
            gap_angle=entity.gap_angle,
            points=list(entity.points),
            start=entity.start,
            end=entity.end,
            collision_group=entity.collision_group,
            collision_mask=entity.collision_mask,
            is_sensor=entity.is_sensor,
        )

    def sync_from_entity(self, entity: Entity) -> None:
        is_dynamic = entity.body_type == BodyType.DYNAMIC
        self.body_type = entity.body_type
        self.shape = entity.shape
        self.position = entity.position
        self.velocity = entity.velocity
        self.acceleration = entity.acceleration
        self.rotation = entity.rotation
        self.angular_velocity = entity.angular_velocity
        self.mass = max(1e-6, float(entity.mass)) if is_dynamic else 0.0
        self.inv_mass = (1.0 / self.mass) if is_dynamic else 0.0
        self.restitution = entity.restitution
        self.friction = entity.friction
        self.damping = entity.damping
        self.gravity_scale = entity.gravity_scale
        self.radius = entity.radius
        self.width = entity.width
        self.height = entity.height
        self.thickness = entity.thickness
        self.gap_angle = entity.gap_angle
        self.points = list(entity.points)
        self.start = entity.start
        self.end = entity.end
        self.collision_group = entity.collision_group
        self.collision_mask = entity.collision_mask
        self.is_sensor = entity.is_sensor

    def can_collide_with(self, other: PhysicsBody) -> bool:
        return bool(
            (self.collision_group & other.collision_mask)
            and (other.collision_group & self.collision_mask)
        )

    def aabb(self) -> tuple[float, float, float, float]:
        """Compute an axis-aligned bounding box ``(min_x, min_y, max_x, max_y)``."""
        x, y = self.position
        if self.shape in (ShapeKind.CIRCLE, ShapeKind.RING, ShapeKind.ARC):
            r = self.radius + self.thickness * 0.5
            return (x - r, y - r, x + r, y + r)
        if self.shape == ShapeKind.LINE:
            pad = self.thickness * 0.5
            return (
                min(self.start[0], self.end[0]) - pad,
                min(self.start[1], self.end[1]) - pad,
                max(self.start[0], self.end[0]) + pad,
                max(self.start[1], self.end[1]) + pad,
            )
        if self.shape == ShapeKind.RECTANGLE:
            half = (self.width * self.width + self.height * self.height) ** 0.5 * 0.5
            return (x - half, y - half, x + half, y + half)
        if self.shape == ShapeKind.POLYGON and self.points:
            max_r = max((px * px + py * py) ** 0.5 for px, py in self.points)
            return (x - max_r, y - max_r, x + max_r, y + max_r)
        return (x - 1.0, y - 1.0, x + 1.0, y + 1.0)
