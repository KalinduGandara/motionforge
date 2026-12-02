"""Video exporters: StreamingExporter (raw RGB FFmpeg pipe) and VideoExporter protocol."""

from __future__ import annotations

import contextlib
import subprocess
import threading
import time
from collections import deque
from pathlib import Path
from typing import Any, Protocol, runtime_checkable

from motionforge.core.config import Config
from motionforge.core.exceptions import ExportError
from motionforge.export.ffmpeg import (
    encoder_quality_args,
    require_ffmpeg,
    select_video_encoder,
)


@runtime_checkable
class VideoExporter(Protocol):
    """Pluggable video export strategy interface."""

    encoder: str

    def start(self) -> None: ...

    def write_frame(self, renderer: Any, frame_index: int) -> float:
        """Emit frame ``frame_index`` and return time spent encoding/writing in seconds."""
        ...

    def finalize(self, audio_wav_path: Path | None, output_path: Path) -> Path: ...

    def abort(self) -> None: ...


def _drain_stream(stream: Any, sink: deque[str]) -> None:
    try:
        for line in iter(stream.readline, b""):
            sink.append(line.decode("utf-8", errors="replace").rstrip())
    except Exception:
        pass


def mux_video_and_audio(
    ffmpeg_bin: str,
    video_path: Path,
    audio_wav_path: Path | None,
    output_path: Path,
    *,
    sample_rate: int = 48000,
) -> Path:
    """Mux encoded H.264 video with PCM WAV audio (AAC) into final fast-start MP4."""
    output_path.parent.mkdir(parents=True, exist_ok=True)
    if audio_wav_path is None or not audio_wav_path.is_file():
        cmd = [
            ffmpeg_bin,
            "-y",
            "-hide_banner",
            "-loglevel",
            "error",
            "-i",
            str(video_path),
            "-c:v",
            "copy",
            "-movflags",
            "+faststart",
            str(output_path),
        ]
    else:
        cmd = [
            ffmpeg_bin,
            "-y",
            "-hide_banner",
            "-loglevel",
            "error",
            "-i",
            str(video_path),
            "-i",
            str(audio_wav_path),
            "-c:v",
            "copy",
            "-c:a",
            "aac",
            "-b:a",
            "192k",
            "-ar",
            str(int(sample_rate)),
            "-shortest",
            "-movflags",
            "+faststart",
            str(output_path),
        ]

    proc = subprocess.run(cmd, capture_output=True, text=True, check=False)
    if proc.returncode != 0:
        raise ExportError(
            f"FFmpeg audio/video muxing failed (exit {proc.returncode}): {proc.stderr.strip()}"
        )
    return output_path


class StreamingExporter:
    """Streams raw RGB24 frames directly to FFmpeg over stdin without buffering frames in RAM."""

    def __init__(
        self,
        config: Config,
        *,
        temp_video_path: Path,
        encoder: str | None = None,
    ) -> None:
        self.config = config
        self.ffmpeg_bin = require_ffmpeg()
        self.encoder = encoder or select_video_encoder(
            config.export.codec,
            hardware_encoding=config.export.hardware_encoding,
            ffmpeg_bin=self.ffmpeg_bin,
        )
        self.temp_video_path = temp_video_path
        self._proc: subprocess.Popen[bytes] | None = None
        self._stderr_lines: deque[str] = deque(maxlen=200)
        self._stderr_thread: threading.Thread | None = None
        self.convert_seconds: float = 0.0
        self.encode_seconds: float = 0.0

    def start(self) -> None:
        self.temp_video_path.parent.mkdir(parents=True, exist_ok=True)
        w = self.config.video.width
        h = self.config.video.height
        fps = self.config.video.fps
        pix_fmt = self.config.export.pixel_format

        cmd = [
            self.ffmpeg_bin,
            "-y",
            "-hide_banner",
            "-loglevel",
            "error",
            "-f",
            "rawvideo",
            "-vcodec",
            "rawvideo",
            "-pix_fmt",
            "rgb24",
            "-s",
            f"{w}x{h}",
            "-r",
            str(fps),
            "-i",
            "pipe:0",
            "-an",
            "-c:v",
            self.encoder,
            *encoder_quality_args(self.encoder, self.config.export.quality),
            "-pix_fmt",
            pix_fmt,
            "-movflags",
            "+faststart",
            str(self.temp_video_path),
        ]

        try:
            self._proc = subprocess.Popen(
                cmd,
                stdin=subprocess.PIPE,
                stdout=subprocess.DEVNULL,
                stderr=subprocess.PIPE,
                bufsize=w * h * 3,
            )
        except OSError as exc:
            raise ExportError(f"Failed to spawn FFmpeg process: {exc}") from exc

        if self._proc.stderr is not None:
            self._stderr_thread = threading.Thread(
                target=_drain_stream,
                args=(self._proc.stderr, self._stderr_lines),
                daemon=True,
            )
            self._stderr_thread.start()

    def write_frame(self, renderer: Any, frame_index: int) -> float:
        if self._proc is None or self._proc.stdin is None:
            raise ExportError("StreamingExporter.start() must be called before write_frame().")

        t0 = time.perf_counter()
        raw_bytes = renderer.get_frame_rgb()
        t1 = time.perf_counter()
        self.convert_seconds += t1 - t0

        try:
            self._proc.stdin.write(raw_bytes)
        except BrokenPipeError as exc:
            self.abort()
            diag = "\n".join(self._stderr_lines)
            raise ExportError(
                f"FFmpeg closed stdin unexpectedly at frame {frame_index}. Diagnostics:\n{diag}"
            ) from exc
        t2 = time.perf_counter()
        elapsed_enc = t2 - t1
        self.encode_seconds += elapsed_enc
        return elapsed_enc

    def finalize(self, audio_wav_path: Path | None, output_path: Path) -> Path:
        if self._proc is None:
            raise ExportError("StreamingExporter was never started.")

        try:
            if self._proc.stdin is not None and not self._proc.stdin.closed:
                self._proc.stdin.flush()
                self._proc.stdin.close()
            ret = self._proc.wait(timeout=120)
        except subprocess.TimeoutExpired as exc:
            self.abort()
            raise ExportError("Timed out waiting for FFmpeg video encoding to finish.") from exc
        finally:
            if self._stderr_thread is not None:
                self._stderr_thread.join(timeout=2.0)

        if ret != 0:
            diag = "\n".join(self._stderr_lines)
            raise ExportError(f"FFmpeg video encoding failed (exit {ret}):\n{diag}")

        try:
            return mux_video_and_audio(
                self.ffmpeg_bin,
                self.temp_video_path,
                audio_wav_path,
                output_path,
                sample_rate=self.config.audio.sample_rate,
            )
        finally:
            if self.temp_video_path.exists():
                with contextlib.suppress(OSError):
                    self.temp_video_path.unlink()

    def abort(self) -> None:
        if self._proc is not None:
            try:
                if self._proc.stdin and not self._proc.stdin.closed:
                    self._proc.stdin.close()
            except Exception:
                pass
            if self._proc.poll() is None:
                self._proc.terminate()
                try:
                    self._proc.wait(timeout=5)
                except subprocess.TimeoutExpired:
                    self._proc.kill()
            if self._stderr_thread is not None:
                self._stderr_thread.join(timeout=1.0)
            self._proc = None
        if self.temp_video_path.exists():
            with contextlib.suppress(OSError):
                self.temp_video_path.unlink()
