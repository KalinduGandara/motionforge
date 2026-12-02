"""Lightweight explicit registry for MotionForge extension points."""

from __future__ import annotations

from collections.abc import Callable
from typing import Any

from motionforge.core.exceptions import MotionForgeError


class ExtensionRegistry:
    """Explicit registry mapping string names to factories for pluggable subsystems."""

    def __init__(self) -> None:
        self._scenes: dict[str, type[Any]] = {}
        self._physics: dict[str, Callable[..., Any]] = {}
        self._renderers: dict[str, Callable[..., Any]] = {}
        self._effects: dict[str, Callable[..., Any]] = {}
        self._sounds: dict[str, Callable[..., Any]] = {}
        self._exporters: dict[str, Callable[..., Any]] = {}
        self._drawables: dict[str, Callable[..., Any]] = {}
        self._audio_processors: dict[str, Callable[..., Any]] = {}

    # --- Registration ---
    def register_scene(self, name: str, scene_cls: type[Any]) -> None:
        self._scenes[name] = scene_cls

    def register_physics(self, name: str, factory: Callable[..., Any]) -> None:
        self._physics[name] = factory

    def register_renderer(self, name: str, factory: Callable[..., Any]) -> None:
        self._renderers[name] = factory

    def register_effect(self, name: str, factory: Callable[..., Any]) -> None:
        self._effects[name] = factory

    def register_sound(self, name: str, factory: Callable[..., Any]) -> None:
        self._sounds[name] = factory

    def register_exporter(self, name: str, factory: Callable[..., Any]) -> None:
        self._exporters[name] = factory

    def register_drawable(self, name: str, factory: Callable[..., Any]) -> None:
        self._drawables[name] = factory

    def register_audio_processor(self, name: str, factory: Callable[..., Any]) -> None:
        self._audio_processors[name] = factory

    # --- Lookup ---
    def get_scene(self, name: str) -> type[Any]:
        if name not in self._scenes:
            raise MotionForgeError(
                f"Scene {name!r} is not registered. Available: {sorted(self._scenes)}"
            )
        return self._scenes[name]

    def get_physics(self, name: str) -> Callable[..., Any]:
        if name not in self._physics:
            raise MotionForgeError(
                f"Physics backend {name!r} is not registered. Available: {sorted(self._physics)}"
            )
        return self._physics[name]

    def get_renderer(self, name: str) -> Callable[..., Any]:
        if name not in self._renderers:
            raise MotionForgeError(
                f"Renderer {name!r} is not registered. Available: {sorted(self._renderers)}"
            )
        return self._renderers[name]

    def get_effect(self, name: str) -> Callable[..., Any]:
        if name not in self._effects:
            raise MotionForgeError(
                f"Effect {name!r} is not registered. Available: {sorted(self._effects)}"
            )
        return self._effects[name]

    def get_sound(self, name: str) -> Callable[..., Any]:
        if name not in self._sounds:
            raise MotionForgeError(
                f"Sound generator {name!r} is not registered. Available: {sorted(self._sounds)}"
            )
        return self._sounds[name]

    def get_exporter(self, name: str) -> Callable[..., Any]:
        if name not in self._exporters:
            raise MotionForgeError(
                f"Exporter {name!r} is not registered. Available: {sorted(self._exporters)}"
            )
        return self._exporters[name]

    def get_drawable(self, name: str) -> Callable[..., Any]:
        if name not in self._drawables:
            raise MotionForgeError(
                f"Drawable {name!r} is not registered. Available: {sorted(self._drawables)}"
            )
        return self._drawables[name]

    def get_audio_processor(self, name: str) -> Callable[..., Any]:
        if name not in self._audio_processors:
            raise MotionForgeError(
                f"Audio processor {name!r} is not registered. "
                f"Available: {sorted(self._audio_processors)}"
            )
        return self._audio_processors[name]

    # --- Introspection ---
    def list_scenes(self) -> list[str]:
        return sorted(self._scenes)

    def list_physics(self) -> list[str]:
        return sorted(self._physics)

    def list_renderers(self) -> list[str]:
        return sorted(self._renderers)

    def list_effects(self) -> list[str]:
        return sorted(self._effects)

    def list_sounds(self) -> list[str]:
        return sorted(self._sounds)

    def list_exporters(self) -> list[str]:
        return sorted(self._exporters)

    def has_scene(self, name: str) -> bool:
        return name in self._scenes


# Default framework registry instance (populated lazily via register_builtins).
registry = ExtensionRegistry()
