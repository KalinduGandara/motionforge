"""Domain-specific exception hierarchy for MotionForge."""

from __future__ import annotations


class MotionForgeError(Exception):
    """Base exception for all MotionForge errors."""


class ConfigurationError(MotionForgeError):
    """Raised when configuration values are missing, malformed, or invalid."""

    def __init__(self, message: str, field: str | None = None) -> None:
        self.field = field
        formatted = f"[{field}] {message}" if field else message
        super().__init__(formatted)


class SceneLoadError(MotionForgeError):
    """Raised when a scene cannot be discovered, imported, or instantiated."""


class BackendUnavailableError(MotionForgeError):
    """Raised when an optional physics, rendering, or audio backend is unavailable."""


class ExportError(MotionForgeError):
    """Raised when frame export, audio muxing, or FFmpeg encoding fails."""


class ResumeMismatchError(MotionForgeError):
    """Raised when attempting to resume a render whose source or config changed."""


class AudioError(MotionForgeError):
    """Raised when audio synthesis, sample loading, or mixing fails."""


class AssetNotFoundError(MotionForgeError):
    """Raised when a requested texture, font, or audio sample does not exist."""
