"""Deterministic replay-based checkpointing and future state-checkpoint extension protocol."""

from __future__ import annotations

import json
import os
from dataclasses import asdict, dataclass
from pathlib import Path
from typing import Any, Protocol, runtime_checkable

from motionforge import __version__
from motionforge.core.config import Config
from motionforge.core.exceptions import ResumeMismatchError
from motionforge.export.frame_writer import frame_path_for_index

_PNG_MAGIC = b"\x89PNG\r\n\x1a\n"
CHECKPOINT_FILENAME = "checkpoint.json"


@runtime_checkable
class StateCheckpointable(Protocol):
    """Future extension protocol for explicit, pickle-free state-based checkpointing.

    Scenes or physics backends implementing this protocol may opt into exact
    JSON-serializable state restoration in future versions without using pickle.
    """

    def export_state(self) -> dict[str, Any]: ...

    def restore_state(self, state: dict[str, Any]) -> None: ...


@dataclass
class CheckpointMetadata:
    """Validated metadata stored alongside frame sequences for safe replay-based resume."""

    scene_id: str
    source_hash: str
    config_hash: str
    seed: int
    runtime_version: str
    physics_backend: str
    width: int
    height: int
    fps: int
    tick_rate: int
    duration: float
    completed_frames: int = 0
    total_frames: int = 0
    status: str = "in_progress"

    @classmethod
    def from_run(
        cls,
        *,
        scene_id: str,
        source_hash: str,
        config: Config,
        total_frames: int,
    ) -> CheckpointMetadata:
        return cls(
            scene_id=scene_id,
            source_hash=source_hash,
            config_hash=config.fingerprint(),
            seed=config.simulation.seed,
            runtime_version=__version__,
            physics_backend=config.physics.backend,
            width=config.video.width,
            height=config.video.height,
            fps=config.video.fps,
            tick_rate=config.simulation.tick_rate,
            duration=config.video.duration,
            completed_frames=0,
            total_frames=total_frames,
            status="in_progress",
        )


def is_valid_png(path: Path) -> bool:
    if not path.is_file():
        return False
    try:
        if path.stat().st_size < 24:
            return False
        with path.open("rb") as fh:
            return fh.read(8) == _PNG_MAGIC
    except OSError:
        return False


class CheckpointManager:
    """Manages atomic JSON checkpoint manifests and contiguous PNG frame validation."""

    def __init__(self, temp_dir: Path) -> None:
        self.temp_dir = temp_dir
        self.manifest_path = temp_dir / CHECKPOINT_FILENAME

    def save(self, metadata: CheckpointMetadata) -> None:
        self.temp_dir.mkdir(parents=True, exist_ok=True)
        tmp = self.manifest_path.with_suffix(".json.tmp")
        tmp.write_text(json.dumps(asdict(metadata), indent=2), encoding="utf-8")
        os.replace(tmp, self.manifest_path)

    def load(self) -> CheckpointMetadata | None:
        if not self.manifest_path.is_file():
            return None
        try:
            raw = json.loads(self.manifest_path.read_text(encoding="utf-8"))
            return CheckpointMetadata(**raw)
        except Exception as exc:
            raise ResumeMismatchError(
                f"Corrupted checkpoint manifest at {self.manifest_path}: {exc}"
            ) from exc

    def validate_and_find_resume_frame(self, expected: CheckpointMetadata) -> int:
        """Validate stored manifest against ``expected`` and return the next frame index to render.

        Raises ``ResumeMismatchError`` if scene source, configuration, seed,
        physics backend, or render settings changed.
        """
        existing = self.load()
        if existing is None:
            return 0

        checks = [
            ("scene_id", existing.scene_id, expected.scene_id),
            ("source_hash", existing.source_hash, expected.source_hash),
            ("config_hash", existing.config_hash, expected.config_hash),
            ("seed", existing.seed, expected.seed),
            ("physics_backend", existing.physics_backend, expected.physics_backend),
            ("width", existing.width, expected.width),
            ("height", existing.height, expected.height),
            ("fps", existing.fps, expected.fps),
            ("tick_rate", existing.tick_rate, expected.tick_rate),
        ]
        mismatches = [
            f"{field}: saved={old!r} != current={new!r}" for field, old, new in checks if old != new
        ]
        if mismatches:
            raise ResumeMismatchError(
                "Cannot resume render because the scene or configuration changed:\n  - "
                + "\n  - ".join(mismatches)
                + "\nClear the temporary directory or run without --resume to render cleanly."
            )

        # Find the last valid contiguous rendered PNG frame starting at 0.
        contiguous = 0
        while is_valid_png(frame_path_for_index(self.temp_dir, contiguous)):
            contiguous += 1
        return contiguous
