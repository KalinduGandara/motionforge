"""Vectorized NumPy audio envelopes and anti-click ramps."""

from __future__ import annotations

import numpy as np


def adsr_envelope(
    num_samples: int,
    sample_rate: int,
    *,
    attack: float = 0.005,
    decay: float = 0.06,
    sustain: float = 0.5,
    release: float = 0.08,
) -> np.ndarray:
    """Generate a smooth ADSR amplitude envelope of length ``num_samples``."""
    if num_samples <= 0:
        return np.zeros(0, dtype=np.float32)

    a_len = max(1, min(num_samples, round(attack * sample_rate)))
    r_len = max(1, min(num_samples - a_len, round(release * sample_rate)))
    d_len = max(0, min(num_samples - a_len - r_len, round(decay * sample_rate)))
    s_len = max(0, num_samples - a_len - d_len - r_len)

    parts: list[np.ndarray] = [np.linspace(0.0, 1.0, a_len, endpoint=False, dtype=np.float32)]
    if d_len > 0:
        parts.append(np.linspace(1.0, sustain, d_len, endpoint=False, dtype=np.float32))
    if s_len > 0:
        parts.append(np.full(s_len, sustain, dtype=np.float32))
    if r_len > 0:
        start_rel = sustain if (d_len > 0 or s_len > 0) else 1.0
        parts.append(np.linspace(start_rel, 0.0, r_len, endpoint=True, dtype=np.float32))

    env = np.concatenate(parts)
    return env[:num_samples].astype(np.float32, copy=False)


def exp_decay_envelope(
    num_samples: int,
    sample_rate: int,
    *,
    attack: float = 0.003,
    decay_rate: float = 10.0,
) -> np.ndarray:
    """Fast linear attack followed by smooth exponential decay."""
    if num_samples <= 0:
        return np.zeros(0, dtype=np.float32)

    t = np.arange(num_samples, dtype=np.float32) / float(sample_rate)
    env = np.exp(-float(decay_rate) * t, dtype=np.float32)
    a_len = max(1, min(num_samples, round(attack * sample_rate)))
    if a_len > 1:
        env[:a_len] *= np.linspace(0.0, 1.0, a_len, dtype=np.float32)
    return apply_declick(env, sample_rate, ramp_ms=2.0)


def apply_declick(samples: np.ndarray, sample_rate: int, *, ramp_ms: float = 2.0) -> np.ndarray:
    """Apply short cosine attack/release ramps to eliminate start/end clicks."""
    n = samples.shape[0]
    if n < 4:
        return samples
    ramp = max(2, min(n // 2, round((ramp_ms / 1000.0) * sample_rate)))
    out = samples.copy()
    fade_in = 0.5 * (1.0 - np.cos(np.linspace(0.0, np.pi, ramp, dtype=np.float32)))
    fade_out = fade_in[::-1]
    if out.ndim == 1:
        out[:ramp] *= fade_in
        out[-ramp:] *= fade_out
    else:
        out[:ramp, :] *= fade_in[:, None]
        out[-ramp:, :] *= fade_out[:, None]
    return out
