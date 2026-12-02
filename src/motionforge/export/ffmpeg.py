"""FFmpeg discovery, hardware encoder usability probing, and codec argument helpers."""

from __future__ import annotations

import shutil
import subprocess

from motionforge.core.exceptions import ExportError

HARDWARE_H264_ENCODERS: tuple[str, ...] = (
    "h264_nvenc",
    "h264_videotoolbox",
    "h264_qsv",
    "h264_amf",
)
CPU_FALLBACK_ENCODER = "libx264"


def find_ffmpeg() -> str | None:
    """Return path to ``ffmpeg`` executable if available on PATH."""
    return shutil.which("ffmpeg")


def find_ffprobe() -> str | None:
    """Return path to ``ffprobe`` executable if available on PATH."""
    return shutil.which("ffprobe")


def require_ffmpeg() -> str:
    """Return path to ``ffmpeg`` or raise an actionable ``ExportError``."""
    path = find_ffmpeg()
    if path is None:
        raise ExportError(
            "FFmpeg executable not found on PATH. Install FFmpeg "
            "(Windows: 'winget install Gyan.FFmpeg', macOS: 'brew install ffmpeg', "
            "Linux: 'sudo apt install ffmpeg') and ensure it is on PATH."
        )
    return path


def get_ffmpeg_version(ffmpeg_bin: str | None = None) -> str | None:
    exe = ffmpeg_bin or find_ffmpeg()
    if exe is None:
        return None
    try:
        proc = subprocess.run(
            [exe, "-version"],
            capture_output=True,
            text=True,
            timeout=5,
            check=False,
        )
        if proc.returncode == 0 and proc.stdout:
            return proc.stdout.splitlines()[0].strip()
    except Exception:
        return None
    return None


def probe_encoder_usable(ffmpeg_bin: str, encoder: str) -> bool:
    """Verify an encoder actually works by running a tiny 1-frame null test encode."""
    cmd = [
        ffmpeg_bin,
        "-hide_banner",
        "-loglevel",
        "error",
        "-f",
        "lavfi",
        "-i",
        "color=c=black:s=64x64:r=30:d=0.05",
        "-frames:v",
        "1",
        "-c:v",
        encoder,
        "-pix_fmt",
        "yuv420p",
        "-f",
        "null",
        "-",
    ]
    try:
        proc = subprocess.run(
            cmd,
            capture_output=True,
            text=True,
            timeout=6,
            check=False,
        )
        return proc.returncode == 0
    except Exception:
        return False


def detect_usable_encoders(ffmpeg_bin: str | None = None) -> list[str]:
    """Probe hardware H.264 encoders plus CPU fallback and return verified usable encoders."""
    exe = ffmpeg_bin or find_ffmpeg()
    if exe is None:
        return []
    usable: list[str] = []
    for enc in (*HARDWARE_H264_ENCODERS, CPU_FALLBACK_ENCODER):
        if probe_encoder_usable(exe, enc):
            usable.append(enc)
    return usable


def select_video_encoder(
    codec: str = "auto",
    *,
    hardware_encoding: bool = True,
    ffmpeg_bin: str | None = None,
) -> str:
    """Select the best verified H.264 video encoder, always falling back to ``libx264``."""
    exe = ffmpeg_bin or require_ffmpeg()
    requested = codec.strip().lower()

    if requested and requested != "auto":
        if probe_encoder_usable(exe, requested):
            return requested
        if requested != CPU_FALLBACK_ENCODER and probe_encoder_usable(exe, CPU_FALLBACK_ENCODER):
            return CPU_FALLBACK_ENCODER
        raise ExportError(f"Requested video encoder {codec!r} is not usable in FFmpeg.")

    if hardware_encoding:
        for hw_enc in HARDWARE_H264_ENCODERS:
            if probe_encoder_usable(exe, hw_enc):
                return hw_enc

    if probe_encoder_usable(exe, CPU_FALLBACK_ENCODER):
        return CPU_FALLBACK_ENCODER

    raise ExportError("No usable H.264 encoder (including libx264) found in FFmpeg.")


def encoder_quality_args(encoder: str, quality: int) -> list[str]:
    """Translate generic quality ``0..51`` (lower is better) into encoder-specific flags."""
    q = max(0, min(51, int(quality)))
    if encoder == "libx264":
        return ["-preset", "medium", "-crf", str(q)]
    if encoder == "h264_nvenc":
        return ["-preset", "p5", "-rc", "vbr", "-cq", str(q), "-b:v", "0"]
    if encoder == "h264_videotoolbox":
        # VideoToolbox uses 1..100 where higher is better
        vt_q = max(15, min(95, round(100 - q * 1.5)))
        return ["-q:v", str(vt_q)]
    if encoder == "h264_qsv":
        return ["-global_quality", str(q)]
    if encoder == "h264_amf":
        return ["-rc", "cqp", "-qp_i", str(q), "-qp_p", str(q)]
    return ["-crf", str(q)]
