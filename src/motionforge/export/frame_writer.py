"""Atomic numbered PNG frame sequence writer and FFmpeg sequence encoder."""

from __future__ import annotations

import contextlib
import os
import subprocess
import time
from pathlib import Path
from typing import Any

from motionforge.core.config import Config
from motionforge.core.exceptions import ExportError
from motionforge.export.ffmpeg import (
    encoder_quality_args,
    require_ffmpeg,
    select_video_encoder,
)

FRAME_FILENAME_TEMPLATE = "frame_{index:06d}.png"


def frame_path_for_index(frames_dir: Path, frame_index: int) -> Path:
    return frames_dir / FRAME_FILENAME_TEMPLATE.format(index=frame_index)


class FrameSequenceExporter:
    """Writes numbered PNG frames atomically to disk and encodes MP4 via FFmpeg."""

    def __init__(
        self,
        config: Config,
        *,
        frames_dir: Path,
        encoder: str | None = None,
    ) -> None:
        self.config = config
        self.frames_dir = frames_dir
        self.ffmpeg_bin = require_ffmpeg()
        self.encoder = encoder or select_video_encoder(
            config.export.codec,
            hardware_encoding=config.export.hardware_encoding,
            ffmpeg_bin=self.ffmpeg_bin,
        )
        self.convert_seconds: float = 0.0
        self.encode_seconds: float = 0.0

    def start(self) -> None:
        self.frames_dir.mkdir(parents=True, exist_ok=True)

    def write_frame(self, renderer: Any, frame_index: int) -> float:
        """Atomically save ``frame_XXXXXX.png`` using temp file + ``os.replace``."""
        t0 = time.perf_counter()
        final_path = frame_path_for_index(self.frames_dir, frame_index)
        tmp_path = final_path.with_suffix(".tmp.png")
        renderer.save_png(tmp_path, transparent=self.config.video.transparent)
        os.replace(tmp_path, final_path)
        elapsed = time.perf_counter() - t0
        self.convert_seconds += elapsed
        return elapsed

    def finalize(self, audio_wav_path: Path | None, output_path: Path) -> Path:
        t0 = time.perf_counter()
        output_path.parent.mkdir(parents=True, exist_ok=True)
        pattern = str(self.frames_dir / "frame_%06d.png")
        fps = self.config.video.fps

        cmd = [
            self.ffmpeg_bin,
            "-y",
            "-hide_banner",
            "-loglevel",
            "error",
            "-framerate",
            str(fps),
            "-start_number",
            "0",
            "-i",
            pattern,
        ]
        if audio_wav_path is not None and audio_wav_path.is_file():
            cmd.extend(["-i", str(audio_wav_path)])

        cmd.extend(
            [
                "-c:v",
                self.encoder,
                *encoder_quality_args(self.encoder, self.config.export.quality),
                "-pix_fmt",
                self.config.export.pixel_format,
            ]
        )

        if audio_wav_path is not None and audio_wav_path.is_file():
            cmd.extend(
                [
                    "-c:a",
                    "aac",
                    "-b:a",
                    "192k",
                    "-ar",
                    str(int(self.config.audio.sample_rate)),
                    "-shortest",
                ]
            )
        else:
            cmd.append("-an")

        cmd.extend(["-movflags", "+faststart", str(output_path)])

        proc = subprocess.run(cmd, capture_output=True, text=True, check=False)
        self.encode_seconds += time.perf_counter() - t0
        if proc.returncode != 0:
            raise ExportError(
                f"FFmpeg frame-sequence encoding failed (exit {proc.returncode}): "
                f"{proc.stderr.strip()}"
            )
        return output_path

    def abort(self) -> None:
        # Preserve already-written contiguous PNG frames for future --resume runs,
        # cleaning up only incomplete temporary files.
        if self.frames_dir.is_dir():
            for tmp in self.frames_dir.glob("*.tmp.png"):
                with contextlib.suppress(OSError):
                    tmp.unlink()
