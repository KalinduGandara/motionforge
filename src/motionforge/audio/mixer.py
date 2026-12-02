"""Deterministic offline stereo audio mixer and PCM WAV writer."""

from __future__ import annotations

import wave
from collections.abc import Sequence
from pathlib import Path

import numpy as np

from motionforge.audio.effects import (
    apply_fades,
    apply_simple_reverb,
    soft_limit,
    stereo_pan_gains,
)
from motionforge.audio.scheduler import AudioEvent
from motionforge.audio.synthesizer import SoundSynthesizer
from motionforge.core.config import AudioConfig


class AudioMixer:
    """Renders timestamped ``AudioEvent`` sequences into a clipped-safe stereo PCM WAV."""

    def __init__(
        self,
        config: AudioConfig | None = None,
        *,
        synthesizer: SoundSynthesizer | None = None,
    ) -> None:
        self.config = config or AudioConfig()
        self.synthesizer = synthesizer or SoundSynthesizer()

    def mix(
        self,
        events: Sequence[AudioEvent],
        duration: float,
    ) -> np.ndarray:
        """Mix all ``events`` into a ``float32`` stereo array of shape ``(num_samples, 2)``.

        Every event starts at ``sample_index = round(event.time * sample_rate)``.
        """
        sr = int(self.config.sample_rate)
        base_samples = max(1, round(max(0.01, float(duration)) * sr))

        if not self.config.enabled or not events:
            return np.zeros((base_samples, 2), dtype=np.float32)

        # Pre-render clips and determine output buffer length based on tail_policy
        rendered_items: list[tuple[int, np.ndarray, AudioEvent]] = []
        max_end = base_samples
        for ev in events:
            start_idx = ev.sample_index(sr)
            if start_idx < 0:
                continue
            if self.config.tail_policy != "extend_audio" and start_idx >= base_samples:
                continue
            clip = self.synthesizer.render(
                ev.sound,
                sr,
                pitch=ev.pitch,
                duration_override=ev.duration,
            )
            if clip.shape[0] == 0:
                continue
            rendered_items.append((start_idx, clip, ev))
            end_idx = start_idx + clip.shape[0]
            if self.config.tail_policy == "extend_audio" and end_idx > max_end:
                max_end = end_idx

        total_samples = max_end if self.config.tail_policy == "extend_audio" else base_samples
        buffer = np.zeros((total_samples, 2), dtype=np.float32)

        # Enforce configurable max polyphony using active voice end-time tracking
        max_poly = max(1, int(self.config.max_polyphony))
        active_ends: list[int] = []

        # Sort deterministically by start sample index while keeping insertion order on ties
        for start_idx, clip, ev in sorted(rendered_items, key=lambda item: item[0]):
            active_ends = [end for end in active_ends if end > start_idx]
            if len(active_ends) >= max_poly:
                continue

            end_idx = min(total_samples, start_idx + clip.shape[0])
            copy_len = end_idx - start_idx
            if copy_len <= 0:
                continue

            active_ends.append(end_idx)
            gain_l, gain_r = stereo_pan_gains(ev.pan)
            vol = float(ev.volume)

            if clip.ndim == 1:
                seg = clip[:copy_len]
                buffer[start_idx:end_idx, 0] += seg * (vol * gain_l)
                buffer[start_idx:end_idx, 1] += seg * (vol * gain_r)
            else:
                buffer[start_idx:end_idx, 0] += clip[:copy_len, 0] * (vol * gain_l)
                buffer[start_idx:end_idx, 1] += clip[:copy_len, 1] * (vol * gain_r)

        if self.config.reverb > 0.0:
            buffer = apply_simple_reverb(buffer, sr, wet=self.config.reverb)

        buffer *= float(self.config.master_volume)

        fade_out = 0.0 if self.config.tail_policy == "hard_cut" else float(self.config.fade_out)
        buffer = apply_fades(
            buffer,
            sr,
            fade_in=float(self.config.fade_in),
            fade_out=fade_out,
        )

        # Soft peak limiter guarantees no hard clipping even under dense overlapping collisions.
        buffer = soft_limit(buffer, threshold=0.85, ceiling=0.98)
        return buffer

    def write_wav(self, audio: np.ndarray, output_path: str | Path) -> Path:
        """Write a stereo (or mono) ``float32`` buffer in ``[-1, 1]`` to 16-bit PCM WAV."""
        path = Path(output_path)
        path.parent.mkdir(parents=True, exist_ok=True)

        clipped = np.clip(audio, -1.0, 1.0)
        if clipped.ndim == 1:
            pcm = np.round(clipped * 32767.0).astype("<i2")
            n_channels = 1
        else:
            if self.config.channels == 1:
                mono = np.mean(clipped, axis=1)
                pcm = np.round(mono * 32767.0).astype("<i2")
                n_channels = 1
            else:
                pcm = np.round(clipped * 32767.0).astype("<i2")
                n_channels = 2

        with wave.open(str(path), "wb") as wf:
            wf.setnchannels(n_channels)
            wf.setsampwidth(2)  # 16-bit PCM
            wf.setframerate(int(self.config.sample_rate))
            wf.writeframes(pcm.tobytes())
        return path

    def render_to_wav(
        self,
        events: Sequence[AudioEvent],
        duration: float,
        output_path: str | Path,
    ) -> Path:
        """Mix ``events`` and write directly to a PCM WAV file."""
        buf = self.mix(events, duration)
        return self.write_wav(buf, output_path)
