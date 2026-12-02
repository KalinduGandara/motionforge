"""WAV sample loader, resampler, and cache with seeded random selection."""

from __future__ import annotations

import wave
from collections.abc import Sequence
from pathlib import Path
from typing import Any

import numpy as np

from motionforge.core.exceptions import AudioError


def load_wav_file(path: str | Path) -> tuple[np.ndarray, int]:
    """Decode an uncompressed PCM WAV file into ``float32`` samples in ``[-1, 1]``."""
    wav_path = Path(path)
    if not wav_path.is_file():
        raise AudioError(f"Audio sample file not found: {wav_path}")

    try:
        with wave.open(str(wav_path), "rb") as wf:
            n_channels = wf.getnchannels()
            sampwidth = wf.getsampwidth()
            framerate = wf.getframerate()
            n_frames = wf.getnframes()
            raw = wf.readframes(n_frames)
    except wave.Error as exc:
        raise AudioError(f"Failed to decode WAV file {wav_path}: {exc}") from exc

    if sampwidth == 1:
        data = (np.frombuffer(raw, dtype=np.uint8).astype(np.float32) - 128.0) / 128.0
    elif sampwidth == 2:
        data = np.frombuffer(raw, dtype="<i2").astype(np.float32) / 32768.0
    elif sampwidth == 3:
        # 24-bit signed PCM little-endian
        raw_u8 = np.frombuffer(raw, dtype=np.uint8).reshape(-1, 3)
        signed = (
            raw_u8[:, 0].astype(np.int32)
            | (raw_u8[:, 1].astype(np.int32) << 8)
            | (raw_u8[:, 2].astype(np.int32) << 16)
        )
        signed = np.where(signed & 0x800000, signed - 0x1000000, signed)
        data = signed.astype(np.float32) / 8388608.0
    elif sampwidth == 4:
        data = np.frombuffer(raw, dtype="<i4").astype(np.float32) / 2147483648.0
    else:
        raise AudioError(f"Unsupported WAV sample width ({sampwidth} bytes) in {wav_path}.")

    if n_channels > 1:
        data = data.reshape(-1, n_channels)
        if n_channels > 2:
            data = data[:, :2]
    return np.clip(data, -1.0, 1.0).astype(np.float32, copy=False), framerate


def resample_audio(samples: np.ndarray, src_rate: int, dst_rate: int) -> np.ndarray:
    """Resample 1D mono or 2D stereo ``float32`` audio to ``dst_rate``."""
    if src_rate == dst_rate or samples.shape[0] == 0:
        return samples
    ratio = float(dst_rate) / float(src_rate)
    new_len = max(1, round(samples.shape[0] * ratio))
    x_old = np.linspace(0.0, 1.0, samples.shape[0], dtype=np.float64)
    x_new = np.linspace(0.0, 1.0, new_len, dtype=np.float64)

    if samples.ndim == 1:
        return np.interp(x_new, x_old, samples).astype(np.float32)
    channels = [
        np.interp(x_new, x_old, samples[:, ch]).astype(np.float32) for ch in range(samples.shape[1])
    ]
    return np.stack(channels, axis=1)


class SampleCache:
    """Caches decoded, resampled WAV files for low-overhead playback and mixing."""

    def __init__(self) -> None:
        self._cache: dict[tuple[str, int, float], np.ndarray] = {}

    def get(
        self,
        path: str | Path,
        sample_rate: int = 48000,
        *,
        pitch: float = 1.0,
    ) -> np.ndarray:
        resolved = str(Path(path).resolve())
        q_pitch = round(max(0.1, min(8.0, float(pitch))), 4)
        key = (resolved, int(sample_rate), q_pitch)
        cached = self._cache.get(key)
        if cached is not None:
            return cached

        raw, src_rate = load_wav_file(resolved)
        # Pitch shift via resampling rate scaling
        effective_src = max(1000, round(src_rate * q_pitch))
        resampled = resample_audio(raw, effective_src, sample_rate)
        self._cache[key] = resampled
        return resampled

    @staticmethod
    def choose_random(paths: Sequence[str | Path], rng: Any) -> Path:
        """Select a sample path deterministically using a seeded RNG."""
        if not paths:
            raise AudioError("Cannot select from an empty sample list.")
        idx = int(rng.integers(0, len(paths)))
        return Path(paths[idx])

    def clear(self) -> None:
        self._cache.clear()
