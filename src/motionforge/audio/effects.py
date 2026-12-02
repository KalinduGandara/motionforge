"""Audio post-processing effects: constant-power panning, soft peak limiting, fades, reverb."""

from __future__ import annotations

import math

import numpy as np


def stereo_pan_gains(pan: float) -> tuple[float, float]:
    """Constant-power stereo panning for ``pan`` in ``[-1.0 (left), +1.0 (right)]``."""
    clamped = max(-1.0, min(1.0, float(pan)))
    angle = (clamped + 1.0) * (math.pi * 0.25)
    return (math.cos(angle), math.sin(angle))


def soft_limit(audio: np.ndarray, *, threshold: float = 0.85, ceiling: float = 0.98) -> np.ndarray:
    """Smooth soft-knee peak limiter preventing hard clipping while preserving transients."""
    if audio.size == 0:
        return audio
    out = audio.astype(np.float32, copy=True)
    abs_val = np.abs(out)
    mask = abs_val > threshold
    if np.any(mask):
        headroom = max(1e-4, ceiling - threshold)
        excess = (abs_val[mask] - threshold) / headroom
        compressed = threshold + headroom * np.tanh(excess)
        out[mask] = np.sign(out[mask]) * compressed
    return np.clip(out, -ceiling, ceiling)


def apply_fades(
    audio: np.ndarray,
    sample_rate: int,
    *,
    fade_in: float = 0.01,
    fade_out: float = 0.05,
) -> np.ndarray:
    """Apply smooth cosine master fade-in and fade-out to mono or stereo buffers."""
    n = audio.shape[0]
    if n < 4:
        return audio
    out = audio.copy()

    in_samples = min(n // 2, round(max(0.0, fade_in) * sample_rate))
    if in_samples > 1:
        ramp = 0.5 * (1.0 - np.cos(np.linspace(0.0, np.pi, in_samples, dtype=np.float32)))
        if out.ndim == 2:
            out[:in_samples, :] *= ramp[:, None]
        else:
            out[:in_samples] *= ramp

    out_samples = min(n // 2, round(max(0.0, fade_out) * sample_rate))
    if out_samples > 1:
        ramp = 0.5 * (1.0 + np.cos(np.linspace(0.0, np.pi, out_samples, dtype=np.float32)))
        if out.ndim == 2:
            out[-out_samples:, :] *= ramp[:, None]
        else:
            out[-out_samples:] *= ramp
    return out


def apply_simple_reverb(
    stereo: np.ndarray,
    sample_rate: int,
    *,
    wet: float = 0.25,
) -> np.ndarray:
    """Lightweight vectorized multi-tap stereo reverb with warm high-frequency damping."""
    wet = max(0.0, min(1.0, float(wet)))
    if wet <= 1e-4 or stereo.shape[0] == 0:
        return stereo

    # Prime-like delay taps (seconds) slightly offset between L and R for natural stereo width.
    taps_l = (
        (0.0297, 0.34),
        (0.0471, 0.26),
        (0.0713, 0.19),
        (0.1091, 0.13),
        (0.1637, 0.08),
        (0.2311, 0.05),
    )
    taps_r = (
        (0.0319, 0.34),
        (0.0503, 0.26),
        (0.0769, 0.19),
        (0.1153, 0.13),
        (0.1721, 0.08),
        (0.2417, 0.05),
    )

    n = stereo.shape[0]
    wet_buf = np.zeros_like(stereo, dtype=np.float32)

    for delay_s, gain in taps_l:
        offset = round(delay_s * sample_rate)
        if 0 < offset < n:
            wet_buf[offset:, 0] += stereo[: n - offset, 0] * gain
            wet_buf[offset:, 1] += stereo[: n - offset, 0] * (gain * 0.35)

    for delay_s, gain in taps_r:
        offset = round(delay_s * sample_rate)
        if 0 < offset < n:
            wet_buf[offset:, 1] += stereo[: n - offset, 1] * gain
            wet_buf[offset:, 0] += stereo[: n - offset, 1] * (gain * 0.35)

    # Mild 3-tap smoothing kernel to darken the reverb tail naturally
    if n > 4:
        wet_buf[1:-1] = 0.25 * wet_buf[:-2] + 0.5 * wet_buf[1:-1] + 0.25 * wet_buf[2:]

    return ((1.0 - wet * 0.35) * stereo + wet * wet_buf).astype(np.float32)
