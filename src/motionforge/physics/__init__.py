"""Physics backends and collision primitives."""

from motionforge.physics.backend import BodyState, PhysicsBackend
from motionforge.physics.body import PhysicsBody
from motionforge.physics.collision import ContactRecord, ContactTracker
from motionforge.physics.custom_backend import CustomPhysicsBackend
from motionforge.physics.geometry import (
    angle_in_gap,
    closest_point_on_segment,
    normalize_angle,
    rectangle_world_vertices,
    shortest_angle_diff,
    transform_points,
    vec_reflect,
)

__all__ = [
    "BodyState",
    "ContactRecord",
    "ContactTracker",
    "CustomPhysicsBackend",
    "PhysicsBackend",
    "PhysicsBody",
    "angle_in_gap",
    "closest_point_on_segment",
    "normalize_angle",
    "rectangle_world_vertices",
    "shortest_angle_diff",
    "transform_points",
    "vec_reflect",
]
