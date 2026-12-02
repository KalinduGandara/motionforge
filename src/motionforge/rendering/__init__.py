"""Rendering layer: Camera, Color helpers, Canvas, PygameRenderer, and neon effects."""

from motionforge.rendering.backend import Renderer
from motionforge.rendering.camera import Camera
from motionforge.rendering.canvas import Canvas
from motionforge.rendering.colors import (
    NEON_PALETTE,
    Color,
    hsv_to_hex,
    lerp_rgb,
    parse_color,
    to_rgb,
)
from motionforge.rendering.effects import (
    ColorCycle,
    Flash,
    Glow,
    ParticleBurst,
    PulseOutline,
    Shockwave,
    Trail,
)
from motionforge.rendering.pygame_renderer import PygameRenderer

__all__ = [
    "NEON_PALETTE",
    "Camera",
    "Canvas",
    "Color",
    "ColorCycle",
    "Flash",
    "Glow",
    "ParticleBurst",
    "PulseOutline",
    "PygameRenderer",
    "Renderer",
    "Shockwave",
    "Trail",
    "hsv_to_hex",
    "lerp_rgb",
    "parse_color",
    "to_rgb",
]
