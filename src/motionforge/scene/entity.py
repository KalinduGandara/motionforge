"""Lightweight composed Entity model and ergonomic shape factories."""

from __future__ import annotations

import math
from collections.abc import Callable, Iterable
from enum import IntEnum, StrEnum
from typing import Any, Self, TypeVar

TEffect = TypeVar("TEffect")

ColorValue = str | tuple[int, int, int] | tuple[int, int, int, int]


class RenderLayer(IntEnum):
    """Standard predictable render layer ordering (lower renders first)."""

    BACKGROUND = 0
    BACKGROUND_EFFECTS = 10
    WORLD_GEOMETRY = 20
    ENTITIES = 30
    PARTICLES = 40
    FOREGROUND_EFFECTS = 50
    HUD = 60


class BodyType(StrEnum):
    """Physics body simulation behavior."""

    DYNAMIC = "dynamic"
    STATIC = "static"
    KINEMATIC = "kinematic"
    NONE = "none"


class ShapeKind(StrEnum):
    """Supported visual and physical primitive kinds."""

    CIRCLE = "circle"
    RING = "ring"
    ARC = "arc"
    RECTANGLE = "rectangle"
    POLYGON = "polygon"
    LINE = "line"
    TEXT = "text"
    SPRITE = "sprite"
    PARTICLE_EMITTER = "particle_emitter"
    CUSTOM = "custom"


_PHYSICS_SYNC_FIELDS = frozenset(
    {
        "position",
        "velocity",
        "acceleration",
        "rotation",
        "angular_velocity",
        "radius",
        "width",
        "height",
        "thickness",
        "gap_angle",
        "start_angle",
        "end_angle",
        "points",
        "start",
        "end",
        "mass",
        "restitution",
        "friction",
        "damping",
        "gravity_scale",
        "body_type",
        "collision_group",
        "collision_mask",
        "is_sensor",
    }
)


class Entity:
    """Lightweight composed entity holding transform, shape, physics, and effects.

    External mutations to transform or physics-relevant properties set
    ``_physics_dirty = True`` so the simulation engine synchronizes changes
    cleanly to the active physics backend (implementing explicit property
    ownership between timelines/scene scripts and physics).
    """

    def __init__(
        self,
        shape: ShapeKind = ShapeKind.CIRCLE,
        *,
        entity_id: str = "",
        position: tuple[float, float] = (0.0, 0.0),
        velocity: tuple[float, float] = (0.0, 0.0),
        acceleration: tuple[float, float] = (0.0, 0.0),
        rotation: float = 0.0,
        angular_velocity: float = 0.0,
        scale: float = 1.0,
        color: ColorValue = "#FFFFFF",
        fill: bool = True,
        outline_color: ColorValue | None = None,
        outline_width: float = 0.0,
        visible: bool = True,
        opacity: float = 1.0,
        layer: int = RenderLayer.ENTITIES,
        body_type: BodyType = BodyType.NONE,
        mass: float = 1.0,
        restitution: float = 0.98,
        friction: float = 0.0,
        damping: float = 0.0,
        gravity_scale: float = 1.0,
        collision_group: int = 1,
        collision_mask: int = 0xFFFF,
        is_sensor: bool = False,
        radius: float = 20.0,
        width: float = 40.0,
        height: float = 40.0,
        thickness: float = 4.0,
        gap_angle: float = 0.0,
        start_angle: float = 0.0,
        end_angle: float = math.tau,
        points: list[tuple[float, float]] | None = None,
        start: tuple[float, float] = (-50.0, 0.0),
        end: tuple[float, float] = (50.0, 0.0),
        text: str = "",
        font_size: int = 36,
        font_name: str | None = None,
        align: str = "center",
        image_path: str | None = None,
        custom_draw: Callable[[Any, Entity], None] | None = None,
        tags: Iterable[str] | None = None,
        group: str | None = None,
        metadata: dict[str, Any] | None = None,
    ) -> None:
        object.__setattr__(self, "_initialized", False)
        self.id: str = entity_id
        self.shape: ShapeKind = shape

        self.position: tuple[float, float] = (float(position[0]), float(position[1]))
        self.velocity: tuple[float, float] = (float(velocity[0]), float(velocity[1]))
        self.acceleration: tuple[float, float] = (float(acceleration[0]), float(acceleration[1]))
        self.rotation: float = float(rotation)
        self.angular_velocity: float = float(angular_velocity)
        self.scale: float = float(scale)

        self._prev_position: tuple[float, float] = self.position
        self._prev_rotation: float = self.rotation

        self.color: ColorValue = color
        self.fill: bool = fill
        self.outline_color: ColorValue | None = outline_color
        self.outline_width: float = float(outline_width)
        self.visible: bool = visible
        self.opacity: float = max(0.0, min(1.0, float(opacity)))
        self.layer: int = int(layer)

        self.body_type: BodyType = body_type
        self.mass: float = float(mass)
        self.restitution: float = float(restitution)
        self.friction: float = float(friction)
        self.damping: float = float(damping)
        self.gravity_scale: float = float(gravity_scale)
        self.collision_group: int = int(collision_group)
        self.collision_mask: int = int(collision_mask)
        self.is_sensor: bool = bool(is_sensor)

        self.radius: float = float(radius)
        self.width: float = float(width)
        self.height: float = float(height)
        self.thickness: float = float(thickness)
        self.gap_angle: float = float(gap_angle)
        self.start_angle: float = float(start_angle)
        self.end_angle: float = float(end_angle)
        self.points: list[tuple[float, float]] = list(points) if points is not None else []
        self.start: tuple[float, float] = (float(start[0]), float(start[1]))
        self.end: tuple[float, float] = (float(end[0]), float(end[1]))

        self.text: str = text
        self.font_size: int = int(font_size)
        self.font_name: str | None = font_name
        self.align: str = align
        self.image_path: str | None = image_path
        self.custom_draw: Callable[[Any, Entity], None] | None = custom_draw

        self.effects: list[Any] = []
        self.tags: set[str] = set(tags) if tags is not None else set()
        self.group: str | None = group
        self.metadata: dict[str, Any] = dict(metadata) if metadata is not None else {}
        self.alive: bool = True

        self._physics_dirty: bool = True
        self._physics_dirty_fields: set[str] = set()
        object.__setattr__(self, "_initialized", True)

    def __setattr__(self, name: str, value: Any) -> None:
        if (
            name in ("position", "velocity", "acceleration")
            and isinstance(value, (list, tuple))
            and len(value) == 2
        ):
            value = (float(value[0]), float(value[1]))
        elif name == "opacity" and isinstance(value, (int, float)):
            value = max(0.0, min(1.0, float(value)))
        object.__setattr__(self, name, value)
        if getattr(self, "_initialized", False) and name in _PHYSICS_SYNC_FIELDS:
            object.__setattr__(self, "_physics_dirty", True)
            self._physics_dirty_fields.add(name)

    def _apply_physics_state(
        self,
        position: tuple[float, float],
        velocity: tuple[float, float],
        rotation: float,
        angular_velocity: float,
    ) -> None:
        """Internal update called by the physics backend without re-flagging dirty."""
        object.__setattr__(self, "position", (float(position[0]), float(position[1])))
        object.__setattr__(self, "velocity", (float(velocity[0]), float(velocity[1])))
        object.__setattr__(self, "rotation", float(rotation))
        object.__setattr__(self, "angular_velocity", float(angular_velocity))

    def clear_physics_dirty(self) -> None:
        object.__setattr__(self, "_physics_dirty", False)
        self._physics_dirty_fields.clear()

    def snapshot_prev(self) -> None:
        """Record pre-tick transform for smooth inter-tick frame interpolation."""
        object.__setattr__(self, "_prev_position", self.position)
        object.__setattr__(self, "_prev_rotation", self.rotation)

    def interpolated_position(self, alpha: float) -> tuple[float, float]:
        if alpha >= 1.0:
            return self.position
        if alpha <= 0.0:
            return self._prev_position
        px, py = self._prev_position
        cx, cy = self.position
        return (px + (cx - px) * alpha, py + (cy - py) * alpha)

    def interpolated_rotation(self, alpha: float) -> float:
        if alpha >= 1.0:
            return self.rotation
        if alpha <= 0.0:
            return self._prev_rotation
        return self._prev_rotation + (self.rotation - self._prev_rotation) * alpha

    @property
    def speed(self) -> float:
        """Magnitude of current linear velocity."""
        return math.hypot(self.velocity[0], self.velocity[1])

    def add_effect(self, effect: Any) -> Self:
        """Attach a visual effect to this entity and return self for chaining."""
        self.effects.append(effect)
        on_attach = getattr(effect, "on_attach", None)
        if callable(on_attach):
            on_attach(self)
        return self

    def remove_effect(self, effect: Any) -> bool:
        """Detach a visual effect instance."""
        if effect in self.effects:
            self.effects.remove(effect)
            return True
        return False

    def get_effect(self, effect_type: type[TEffect]) -> TEffect | None:
        """Return the first attached effect matching ``effect_type``."""
        for eff in self.effects:
            if isinstance(eff, effect_type):
                return eff
        return None

    def has_tag(self, tag: str) -> bool:
        return tag in self.tags

    def add_tag(self, tag: str) -> Self:
        self.tags.add(tag)
        return self

    def __repr__(self) -> str:
        return f"Entity(id={self.id!r}, shape={self.shape.value}, pos={self.position})"


# --- Ergonomic Shape Factories ---


def Circle(
    *,
    radius: float = 20.0,
    position: tuple[float, float] = (0.0, 0.0),
    velocity: tuple[float, float] = (0.0, 0.0),
    color: ColorValue = "#00FFFF",
    fill: bool = True,
    outline_color: ColorValue | None = None,
    outline_width: float = 0.0,
    body_type: BodyType = BodyType.DYNAMIC,
    mass: float = 1.0,
    restitution: float = 0.98,
    friction: float = 0.0,
    damping: float = 0.0,
    gravity_scale: float = 1.0,
    layer: int = RenderLayer.ENTITIES,
    tags: Iterable[str] | None = None,
    **kwargs: Any,
) -> Entity:
    """Create a circular entity (dynamic physics body by default)."""
    return Entity(
        ShapeKind.CIRCLE,
        radius=radius,
        position=position,
        velocity=velocity,
        color=color,
        fill=fill,
        outline_color=outline_color,
        outline_width=outline_width,
        body_type=body_type,
        mass=mass,
        restitution=restitution,
        friction=friction,
        damping=damping,
        gravity_scale=gravity_scale,
        layer=layer,
        tags=tags,
        **kwargs,
    )


def Ring(
    *,
    radius: float = 400.0,
    position: tuple[float, float] = (0.0, 0.0),
    thickness: float = 6.0,
    color: ColorValue = "#FFFFFF",
    rotation: float = 0.0,
    angular_velocity: float = 0.0,
    gap_angle: float = 0.0,
    gap_degrees: float | None = None,
    body_type: BodyType | None = None,
    restitution: float = 1.0,
    layer: int = RenderLayer.WORLD_GEOMETRY,
    tags: Iterable[str] | None = None,
    **kwargs: Any,
) -> Entity:
    """Create a circular ring boundary, optionally rotating with an opening gap."""
    resolved_gap = math.radians(gap_degrees) if gap_degrees is not None else float(gap_angle)
    resolved_body = (
        body_type
        if body_type is not None
        else (BodyType.KINEMATIC if angular_velocity != 0.0 else BodyType.STATIC)
    )
    return Entity(
        ShapeKind.RING,
        radius=radius,
        position=position,
        thickness=thickness,
        color=color,
        fill=False,
        rotation=rotation,
        angular_velocity=angular_velocity,
        gap_angle=resolved_gap,
        body_type=resolved_body,
        restitution=restitution,
        layer=layer,
        tags=tags,
        **kwargs,
    )


def Arc(
    *,
    radius: float = 300.0,
    start_angle: float = 0.0,
    end_angle: float = math.pi,
    position: tuple[float, float] = (0.0, 0.0),
    thickness: float = 6.0,
    color: ColorValue = "#FFFFFF",
    rotation: float = 0.0,
    angular_velocity: float = 0.0,
    body_type: BodyType = BodyType.NONE,
    layer: int = RenderLayer.WORLD_GEOMETRY,
    tags: Iterable[str] | None = None,
    **kwargs: Any,
) -> Entity:
    """Create a circular arc entity."""
    return Entity(
        ShapeKind.ARC,
        radius=radius,
        start_angle=start_angle,
        end_angle=end_angle,
        position=position,
        thickness=thickness,
        color=color,
        fill=False,
        rotation=rotation,
        angular_velocity=angular_velocity,
        body_type=body_type,
        layer=layer,
        tags=tags,
        **kwargs,
    )


def Rectangle(
    *,
    width: float = 100.0,
    height: float = 40.0,
    position: tuple[float, float] = (0.0, 0.0),
    rotation: float = 0.0,
    angular_velocity: float = 0.0,
    color: ColorValue = "#FFFFFF",
    fill: bool = True,
    outline_color: ColorValue | None = None,
    outline_width: float = 0.0,
    body_type: BodyType = BodyType.STATIC,
    restitution: float = 0.9,
    friction: float = 0.1,
    layer: int = RenderLayer.WORLD_GEOMETRY,
    tags: Iterable[str] | None = None,
    **kwargs: Any,
) -> Entity:
    """Create an oriented rectangle entity."""
    return Entity(
        ShapeKind.RECTANGLE,
        width=width,
        height=height,
        position=position,
        rotation=rotation,
        angular_velocity=angular_velocity,
        color=color,
        fill=fill,
        outline_color=outline_color,
        outline_width=outline_width,
        body_type=body_type,
        restitution=restitution,
        friction=friction,
        layer=layer,
        tags=tags,
        **kwargs,
    )


def Polygon(
    *,
    points: list[tuple[float, float]],
    position: tuple[float, float] = (0.0, 0.0),
    rotation: float = 0.0,
    angular_velocity: float = 0.0,
    color: ColorValue = "#FFFFFF",
    fill: bool = False,
    thickness: float = 4.0,
    outline_color: ColorValue | None = None,
    outline_width: float = 0.0,
    body_type: BodyType = BodyType.STATIC,
    restitution: float = 0.98,
    layer: int = RenderLayer.WORLD_GEOMETRY,
    tags: Iterable[str] | None = None,
    **kwargs: Any,
) -> Entity:
    """Create a closed polygon entity with vertices in local coordinates."""
    return Entity(
        ShapeKind.POLYGON,
        points=points,
        position=position,
        rotation=rotation,
        angular_velocity=angular_velocity,
        color=color,
        fill=fill,
        thickness=thickness,
        outline_color=outline_color,
        outline_width=outline_width,
        body_type=body_type,
        restitution=restitution,
        layer=layer,
        tags=tags,
        **kwargs,
    )


def Line(
    *,
    start: tuple[float, float] = (-100.0, 0.0),
    end: tuple[float, float] = (100.0, 0.0),
    thickness: float = 4.0,
    color: ColorValue = "#FFFFFF",
    body_type: BodyType = BodyType.STATIC,
    restitution: float = 0.98,
    layer: int = RenderLayer.WORLD_GEOMETRY,
    tags: Iterable[str] | None = None,
    **kwargs: Any,
) -> Entity:
    """Create a line segment entity between world coordinates ``start`` and ``end``."""
    mid = ((start[0] + end[0]) * 0.5, (start[1] + end[1]) * 0.5)
    return Entity(
        ShapeKind.LINE,
        position=mid,
        start=start,
        end=end,
        thickness=thickness,
        color=color,
        fill=False,
        body_type=body_type,
        restitution=restitution,
        layer=layer,
        tags=tags,
        **kwargs,
    )


def Text(
    text: str,
    *,
    position: tuple[float, float] = (0.0, 0.0),
    font_size: int = 40,
    font_name: str | None = None,
    color: ColorValue = "#FFFFFF",
    align: str = "center",
    layer: int = RenderLayer.HUD,
    tags: Iterable[str] | None = None,
    **kwargs: Any,
) -> Entity:
    """Create a HUD or world-space text entity."""
    return Entity(
        ShapeKind.TEXT,
        text=text,
        position=position,
        font_size=font_size,
        font_name=font_name,
        color=color,
        align=align,
        body_type=BodyType.NONE,
        layer=layer,
        tags=tags,
        **kwargs,
    )


def Sprite(
    image_path: str,
    *,
    position: tuple[float, float] = (0.0, 0.0),
    scale: float = 1.0,
    rotation: float = 0.0,
    opacity: float = 1.0,
    layer: int = RenderLayer.ENTITIES,
    body_type: BodyType = BodyType.NONE,
    tags: Iterable[str] | None = None,
    **kwargs: Any,
) -> Entity:
    """Create a sprite entity referencing an image asset path."""
    return Entity(
        ShapeKind.SPRITE,
        image_path=image_path,
        position=position,
        scale=scale,
        rotation=rotation,
        opacity=opacity,
        layer=layer,
        body_type=body_type,
        tags=tags,
        **kwargs,
    )


def CustomDrawable(
    draw_fn: Callable[[Any, Entity], None],
    *,
    position: tuple[float, float] = (0.0, 0.0),
    layer: int = RenderLayer.ENTITIES,
    tags: Iterable[str] | None = None,
    **kwargs: Any,
) -> Entity:
    """Create an entity rendered by a custom callback ``draw_fn(canvas, entity)``."""
    return Entity(
        ShapeKind.CUSTOM,
        custom_draw=draw_fn,
        position=position,
        layer=layer,
        body_type=BodyType.NONE,
        tags=tags,
        **kwargs,
    )


def ParticleEmitter(
    *,
    position: tuple[float, float] = (0.0, 0.0),
    color: ColorValue = "#00FFFF",
    layer: int = RenderLayer.PARTICLES,
    tags: Iterable[str] | None = None,
    **kwargs: Any,
) -> Entity:
    """Create a dedicated entity host for particle burst/stream effects."""
    return Entity(
        ShapeKind.PARTICLE_EMITTER,
        position=position,
        color=color,
        layer=layer,
        body_type=BodyType.NONE,
        tags=tags,
        **kwargs,
    )
