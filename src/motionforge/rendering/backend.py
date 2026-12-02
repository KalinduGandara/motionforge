"""Renderer protocol establishing a clean boundary for future GPU/custom renderers."""

from __future__ import annotations

from pathlib import Path
from typing import Any, Protocol, runtime_checkable

from motionforge.rendering.camera import Camera


@runtime_checkable
class Renderer(Protocol):
    """Pluggable rendering backend interface.

    Renderers inspect world and entity state strictly as read-only input and
    must never mutate physics state.
    """

    width: int
    height: int

    def begin_frame(
        self,
        background: str = "#080810",
        gradient: tuple[str, str] | None = None,
        transparent: bool = False,
    ) -> None: ...

    def render_world(self, world: Any, camera: Camera, alpha: float = 1.0) -> None: ...

    def get_canvas(self, camera: Camera) -> Any: ...

    def end_frame(self) -> None: ...

    def get_frame_rgb(self) -> bytes: ...

    def get_frame_rgba(self) -> bytes: ...

    def save_png(self, path: Path, transparent: bool = False) -> None: ...

    def close(self) -> None: ...
