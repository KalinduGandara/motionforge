"""Color parsing, HSV cycling, interpolation, and neon palette utilities."""

from __future__ import annotations

import colorsys

ColorInput = str | tuple[int, int, int] | tuple[int, int, int, int]

NEON_PALETTE: tuple[str, ...] = (
    "#00F5FF",  # Electric Cyan
    "#FF2A85",  # Hot Magenta
    "#B8FF00",  # Acid Lime
    "#FF9F1C",  # Solar Amber
    "#9B5DE5",  # Neon Violet
    "#00FF9F",  # Mint Glow
    "#FFD166",  # Warm Gold
    "#FF4D6D",  # Coral Red
)


def parse_color(value: ColorInput, opacity: float = 1.0) -> tuple[int, int, int, int]:
    """Convert hex string or RGB(A) tuple into an RGBA 0..255 tuple."""
    alpha_scale = max(0.0, min(1.0, float(opacity)))
    if isinstance(value, str):
        s = value.strip().lstrip("#")
        if len(s) == 6:
            r, g, b = int(s[0:2], 16), int(s[2:4], 16), int(s[4:6], 16)
            a = 255
        elif len(s) == 8:
            r, g, b, a = int(s[0:2], 16), int(s[2:4], 16), int(s[4:6], 16), int(s[6:8], 16)
        else:
            raise ValueError(f"Invalid hex color {value!r}")
        return (r, g, b, max(0, min(255, round(a * alpha_scale))))

    if len(value) == 3:
        r, g, b = (max(0, min(255, int(c))) for c in value)
        return (r, g, b, max(0, min(255, round(255 * alpha_scale))))
    if len(value) == 4:
        r, g, b, a = (max(0, min(255, int(c))) for c in value)
        return (r, g, b, max(0, min(255, round(a * alpha_scale))))
    raise ValueError(f"Unsupported color value: {value!r}")


def to_rgb(value: ColorInput) -> tuple[int, int, int]:
    r, g, b, _ = parse_color(value)
    return (r, g, b)


def rgb_to_hex(rgb: tuple[int, int, int]) -> str:
    r, g, b = (max(0, min(255, int(c))) for c in rgb)
    return f"#{r:02X}{g:02X}{b:02X}"


def hsv_to_hex(h: float, s: float = 1.0, v: float = 1.0) -> str:
    """Convert HSV (``h`` wraps modulo 1.0) to a ``#RRGGBB`` hex color."""
    r, g, b = colorsys.hsv_to_rgb(h % 1.0, max(0.0, min(1.0, s)), max(0.0, min(1.0, v)))
    return f"#{round(r * 255):02X}{round(g * 255):02X}{round(b * 255):02X}"


def lerp_rgb(c1: ColorInput, c2: ColorInput, t: float) -> tuple[int, int, int]:
    t = max(0.0, min(1.0, float(t)))
    r1, g1, b1 = to_rgb(c1)
    r2, g2, b2 = to_rgb(c2)
    return (
        round(r1 + (r2 - r1) * t),
        round(g1 + (g2 - g1) * t),
        round(b1 + (b2 - b1) * t),
    )


class Color:
    """Convenience namespace for common neon & utility color helpers."""

    PALETTE = NEON_PALETTE
    WHITE = "#FFFFFF"
    BLACK = "#000000"
    DARK_BG = "#080810"
    CYAN = "#00F5FF"
    MAGENTA = "#FF2A85"
    LIME = "#B8FF00"
    AMBER = "#FF9F1C"
    VIOLET = "#9B5DE5"
    MINT = "#00FF9F"
    GOLD = "#FFD166"
    CORAL = "#FF4D6D"

    parse = staticmethod(parse_color)
    rgb = staticmethod(to_rgb)
    from_hsv = staticmethod(hsv_to_hex)
    lerp = staticmethod(lerp_rgb)
