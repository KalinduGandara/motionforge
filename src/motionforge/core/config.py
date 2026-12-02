"""Typed dataclass configuration with YAML loading, 4-level precedence, and fail-fast validation."""

from __future__ import annotations

import copy
import hashlib
import json
import re
from dataclasses import asdict, dataclass, field
from pathlib import Path
from typing import Any

import yaml

from motionforge.core.exceptions import ConfigurationError

_HEX_COLOR_RE = re.compile(r"^#(?:[0-9a-fA-F]{6}|[0-9a-fA-F]{8})$")

_VALID_EXPORT_MODES = {"streaming", "frames"}
_VALID_TAIL_POLICIES = {"clip_fade", "hard_cut", "extend_audio"}


def _validate_hex_color(value: str, field_name: str) -> None:
    if not isinstance(value, str) or not _HEX_COLOR_RE.match(value):
        raise ConfigurationError(
            f"Expected hex color (#RRGGBB or #RRGGBBAA), got {value!r}.",
            field=field_name,
        )


@dataclass
class VideoConfig:
    width: int = 1080
    height: int = 1920
    fps: int = 60
    duration: float = 30.0
    background: str = "#080810"
    background_gradient: tuple[str, str] | None = None
    transparent: bool = False

    def validate(self) -> None:
        if not isinstance(self.width, int) or self.width <= 0:
            raise ConfigurationError("Width must be a positive integer.", field="video.width")
        if not isinstance(self.height, int) or self.height <= 0:
            raise ConfigurationError("Height must be a positive integer.", field="video.height")
        if self.width % 2 != 0:
            raise ConfigurationError(
                f"Width must be even for H.264/yuv420p encoding, got {self.width}.",
                field="video.width",
            )
        if self.height % 2 != 0:
            raise ConfigurationError(
                f"Height must be even for H.264/yuv420p encoding, got {self.height}.",
                field="video.height",
            )
        if not isinstance(self.fps, int) or self.fps <= 0 or self.fps > 240:
            raise ConfigurationError("FPS must be an integer between 1 and 240.", field="video.fps")
        if self.duration <= 0:
            raise ConfigurationError("Duration must be > 0 seconds.", field="video.duration")
        _validate_hex_color(self.background, "video.background")
        if self.background_gradient is not None:
            if len(self.background_gradient) != 2:
                raise ConfigurationError(
                    "background_gradient must have exactly two hex colors [top, bottom].",
                    field="video.background_gradient",
                )
            _validate_hex_color(self.background_gradient[0], "video.background_gradient[0]")
            _validate_hex_color(self.background_gradient[1], "video.background_gradient[1]")


@dataclass
class SimulationConfig:
    tick_rate: int = 240
    seed: int = 42
    substeps: int = 2

    def validate(self) -> None:
        if not isinstance(self.tick_rate, int) or self.tick_rate <= 0:
            raise ConfigurationError(
                "tick_rate must be a positive integer.", field="simulation.tick_rate"
            )
        if not isinstance(self.seed, int):
            raise ConfigurationError("seed must be an integer.", field="simulation.seed")
        if not isinstance(self.substeps, int) or self.substeps < 1 or self.substeps > 32:
            raise ConfigurationError(
                "substeps must be an integer between 1 and 32.", field="simulation.substeps"
            )


@dataclass
class PhysicsConfig:
    backend: str = "custom"
    gravity: tuple[float, float] = (0.0, 980.0)
    restitution: float = 0.98
    damping: float = 0.0
    iterations: int = 10

    def validate(self) -> None:
        if not isinstance(self.backend, str) or not self.backend.strip():
            raise ConfigurationError("backend must be a non-empty string.", field="physics.backend")
        if len(self.gravity) != 2:
            raise ConfigurationError(
                "gravity must be a 2-element [gx, gy] sequence.", field="physics.gravity"
            )
        if self.restitution < 0.0 or self.restitution > 2.0:
            raise ConfigurationError(
                "restitution must be between 0.0 and 2.0.", field="physics.restitution"
            )
        if self.damping < 0.0 or self.damping > 10.0:
            raise ConfigurationError(
                "damping must be between 0.0 and 10.0.", field="physics.damping"
            )
        if not isinstance(self.iterations, int) or self.iterations < 1:
            raise ConfigurationError(
                "iterations must be a positive integer.", field="physics.iterations"
            )


@dataclass
class RenderingConfig:
    backend: str = "pygame"
    antialiasing: bool = True
    glow: bool = True
    trails: bool = True
    particles: bool = True
    render_scale: float = 1.0
    max_particles: int = 2500

    def validate(self) -> None:
        if not isinstance(self.backend, str) or not self.backend.strip():
            raise ConfigurationError(
                "backend must be a non-empty string.", field="rendering.backend"
            )
        if self.render_scale <= 0.0 or self.render_scale > 4.0:
            raise ConfigurationError(
                "render_scale must be in (0.0, 4.0].", field="rendering.render_scale"
            )
        if not isinstance(self.max_particles, int) or self.max_particles < 0:
            raise ConfigurationError("max_particles must be >= 0.", field="rendering.max_particles")


@dataclass
class AudioConfig:
    enabled: bool = True
    sample_rate: int = 48000
    channels: int = 2
    master_volume: float = 0.8
    max_polyphony: int = 32
    reverb: float = 0.0
    fade_in: float = 0.01
    fade_out: float = 0.05
    tail_policy: str = "clip_fade"
    min_collision_impulse: float = 5.0
    collision_cooldown: float = 0.02

    def validate(self) -> None:
        if self.sample_rate not in (22050, 44100, 48000, 96000):
            raise ConfigurationError(
                "sample_rate must be one of 22050, 44100, 48000, or 96000.",
                field="audio.sample_rate",
            )
        if self.channels not in (1, 2):
            raise ConfigurationError("channels must be 1 or 2.", field="audio.channels")
        if self.master_volume < 0.0 or self.master_volume > 2.0:
            raise ConfigurationError(
                "master_volume must be between 0.0 and 2.0.", field="audio.master_volume"
            )
        if not isinstance(self.max_polyphony, int) or self.max_polyphony < 1:
            raise ConfigurationError("max_polyphony must be >= 1.", field="audio.max_polyphony")
        if self.reverb < 0.0 or self.reverb > 1.0:
            raise ConfigurationError("reverb must be between 0.0 and 1.0.", field="audio.reverb")
        if self.fade_in < 0.0:
            raise ConfigurationError("fade_in must be >= 0.", field="audio.fade_in")
        if self.fade_out < 0.0:
            raise ConfigurationError("fade_out must be >= 0.", field="audio.fade_out")
        if self.tail_policy not in _VALID_TAIL_POLICIES:
            raise ConfigurationError(
                f"tail_policy must be one of {sorted(_VALID_TAIL_POLICIES)}.",
                field="audio.tail_policy",
            )
        if self.min_collision_impulse < 0.0:
            raise ConfigurationError(
                "min_collision_impulse must be >= 0.", field="audio.min_collision_impulse"
            )
        if self.collision_cooldown < 0.0:
            raise ConfigurationError(
                "collision_cooldown must be >= 0.", field="audio.collision_cooldown"
            )


@dataclass
class ExportConfig:
    mode: str = "streaming"
    codec: str = "auto"
    quality: int = 20
    hardware_encoding: bool = True
    resume: bool = False
    output_dir: str = "output"
    temporary_dir: str = ".cache"
    save_wav: bool = False
    save_metadata: bool = True
    pixel_format: str = "yuv420p"

    def validate(self) -> None:
        if self.mode not in _VALID_EXPORT_MODES:
            raise ConfigurationError(
                f"mode must be one of {sorted(_VALID_EXPORT_MODES)}, got {self.mode!r}.",
                field="export.mode",
            )
        if not isinstance(self.quality, int) or self.quality < 0 or self.quality > 51:
            raise ConfigurationError(
                "quality (CRF/CQ) must be an integer between 0 and 51.",
                field="export.quality",
            )
        if self.resume and self.mode != "frames":
            raise ConfigurationError(
                "resume is only supported when export.mode is 'frames'.",
                field="export.resume",
            )


@dataclass
class Config:
    """Top-level framework and scene configuration."""

    video: VideoConfig = field(default_factory=VideoConfig)
    simulation: SimulationConfig = field(default_factory=SimulationConfig)
    physics: PhysicsConfig = field(default_factory=PhysicsConfig)
    rendering: RenderingConfig = field(default_factory=RenderingConfig)
    audio: AudioConfig = field(default_factory=AudioConfig)
    export: ExportConfig = field(default_factory=ExportConfig)
    scene: dict[str, Any] = field(default_factory=dict)

    def validate(self) -> None:
        self.video.validate()
        self.simulation.validate()
        self.physics.validate()
        self.rendering.validate()
        self.audio.validate()
        self.export.validate()
        if not isinstance(self.scene, dict):
            raise ConfigurationError("scene section must be a mapping.", field="scene")

    def to_dict(self) -> dict[str, Any]:
        data = asdict(self)
        data["physics"]["gravity"] = list(self.physics.gravity)
        if self.video.background_gradient is not None:
            data["video"]["background_gradient"] = list(self.video.background_gradient)
        return data

    def to_yaml(self) -> str:
        return yaml.safe_dump(self.to_dict(), sort_keys=False)

    def fingerprint(self) -> str:
        """Return a deterministic SHA-256 hex digest of simulation/render-affecting config.

        Excludes ephemeral CLI/export control flags (``resume``, ``output_dir``,
        ``temporary_dir``, ``save_metadata``, ``save_wav``) so resuming an
        interrupted render with ``--resume`` matches the original run's hash.
        """
        data = self.to_dict()
        export_sec = data.get("export", {})
        for transient in ("resume", "output_dir", "temporary_dir", "save_metadata", "save_wav"):
            export_sec.pop(transient, None)
        canonical = json.dumps(data, sort_keys=True, separators=(",", ":"))
        return hashlib.sha256(canonical.encode("utf-8")).hexdigest()


def _deep_merge(base: dict[str, Any], incoming: dict[str, Any]) -> dict[str, Any]:
    merged = copy.deepcopy(base)
    for key, val in incoming.items():
        if key in merged and isinstance(merged[key], dict) and isinstance(val, dict):
            merged[key] = _deep_merge(merged[key], val)
        else:
            merged[key] = copy.deepcopy(val)
    return merged


def _expand_dotted_overrides(overrides: dict[str, Any]) -> dict[str, Any]:
    nested: dict[str, Any] = {}
    for key, val in overrides.items():
        if val is None:
            continue
        if "." in key:
            parts = key.split(".")
            cursor = nested
            for part in parts[:-1]:
                cursor = cursor.setdefault(part, {})
            cursor[parts[-1]] = val
        elif isinstance(val, dict):
            nested[key] = _deep_merge(nested.get(key, {}), val)
        else:
            nested[key] = val
    return nested


def _load_yaml_mapping(path: Path, label: str) -> dict[str, Any]:
    if not path.exists():
        raise ConfigurationError(f"{label} file not found: {path}")
    try:
        raw = yaml.safe_load(path.read_text(encoding="utf-8"))
    except yaml.YAMLError as exc:
        raise ConfigurationError(f"Failed to parse YAML in {path}: {exc}") from exc
    if raw is None:
        return {}
    if not isinstance(raw, dict):
        raise ConfigurationError(f"Expected top-level YAML mapping in {path}.")
    return raw


def _resolve_preset_path(preset: str | Path) -> Path:
    preset_path = Path(preset)
    if preset_path.exists():
        return preset_path

    # Search workspace presets/ directory relative to CWD or package root.
    name = preset_path.stem if preset_path.suffix in (".yaml", ".yml") else str(preset)
    candidates = [
        Path.cwd() / "presets" / f"{name}.yaml",
        Path(__file__).resolve().parents[3] / "presets" / f"{name}.yaml",
    ]
    for candidate in candidates:
        if candidate.exists():
            return candidate
    raise ConfigurationError(
        f"Preset {preset!r} not found. Expected a YAML file or built-in preset name "
        "(shorts, landscape, square, draft).",
        field="preset",
    )


def _build_section(cls: type[Any], data: dict[str, Any], section_name: str) -> Any:
    valid_fields = set(cls.__dataclass_fields__.keys())
    unknown = sorted(set(data.keys()) - valid_fields)
    if unknown:
        raise ConfigurationError(
            f"Unknown configuration keys: {', '.join(unknown)}.",
            field=section_name,
        )
    kwargs = dict(data)
    if cls is PhysicsConfig and "gravity" in kwargs:
        grav = kwargs["gravity"]
        if not isinstance(grav, (list, tuple)) or len(grav) != 2:
            raise ConfigurationError(
                "gravity must be a 2-element list [gx, gy].", field="physics.gravity"
            )
        kwargs["gravity"] = (float(grav[0]), float(grav[1]))
    if (
        cls is VideoConfig
        and "background_gradient" in kwargs
        and kwargs["background_gradient"] is not None
    ):
        grad = kwargs["background_gradient"]
        if not isinstance(grad, (list, tuple)) or len(grad) != 2:
            raise ConfigurationError(
                "background_gradient must be a 2-element list [top, bottom].",
                field="video.background_gradient",
            )
        kwargs["background_gradient"] = (str(grad[0]), str(grad[1]))
    try:
        return cls(**kwargs)
    except TypeError as exc:
        raise ConfigurationError(str(exc), field=section_name) from exc


def load_config(
    *,
    preset: str | Path | None = None,
    config_path: str | Path | None = None,
    overrides: dict[str, Any] | None = None,
) -> Config:
    """Load and validate configuration using 4-level precedence:

    1. Framework defaults
    2. Selected preset
    3. Scene configuration YAML
    4. CLI / programmatic overrides
    """
    merged: dict[str, Any] = Config().to_dict()

    if preset is not None:
        preset_data = _load_yaml_mapping(_resolve_preset_path(preset), "Preset")
        merged = _deep_merge(merged, preset_data)

    if config_path is not None:
        scene_cfg_data = _load_yaml_mapping(Path(config_path), "Config")
        merged = _deep_merge(merged, scene_cfg_data)

    if overrides:
        merged = _deep_merge(merged, _expand_dotted_overrides(overrides))

    valid_top = {"video", "simulation", "physics", "rendering", "audio", "export", "scene"}
    unknown_top = sorted(set(merged.keys()) - valid_top)
    if unknown_top:
        raise ConfigurationError(
            f"Unknown top-level configuration section(s): {', '.join(unknown_top)}."
        )

    cfg = Config(
        video=_build_section(VideoConfig, merged.get("video", {}), "video"),
        simulation=_build_section(SimulationConfig, merged.get("simulation", {}), "simulation"),
        physics=_build_section(PhysicsConfig, merged.get("physics", {}), "physics"),
        rendering=_build_section(RenderingConfig, merged.get("rendering", {}), "rendering"),
        audio=_build_section(AudioConfig, merged.get("audio", {}), "audio"),
        export=_build_section(ExportConfig, merged.get("export", {}), "export"),
        scene=dict(merged.get("scene", {})),
    )
    cfg.validate()
    return cfg
