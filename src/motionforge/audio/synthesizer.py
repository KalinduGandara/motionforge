"""Vectorized procedural sound synthesis library and Sound descriptor API."""

from __future__ import annotations

import math
from dataclasses import dataclass, field
from typing import Any

import numpy as np

from motionforge.audio.envelope import adsr_envelope, apply_declick, exp_decay_envelope
from motionforge.audio.music import note_to_freq
from motionforge.audio.samples import SampleCache
from motionforge.extensions.registry import ExtensionRegistry
from motionforge.extensions.registry import registry as default_registry


def _resolve_freq(frequency: float | None, note: str | int | None, default: float) -> float:
    if note is not None:
        return note_to_freq(note)
    if frequency is not None:
        return max(20.0, float(frequency))
    return default


@dataclass(frozen=True, slots=True)
class Sound:
    """Immutable descriptor specifying a procedural, sample-based, or custom sound."""

    kind: str
    frequency: float = 440.0
    duration: float = 0.25
    params: tuple[tuple[str, Any], ...] = field(default_factory=tuple)
    sample_path: str | None = None

    def param_dict(self) -> dict[str, Any]:
        return dict(self.params)

    # --- Procedural Factory Methods ---

    @classmethod
    def sine(
        cls,
        *,
        frequency: float | None = None,
        note: str | int | None = None,
        duration: float = 0.25,
        attack: float = 0.005,
        release: float = 0.08,
    ) -> Sound:
        return cls(
            "sine",
            _resolve_freq(frequency, note, 440.0),
            duration,
            (("attack", attack), ("release", release)),
        )

    @classmethod
    def triangle(
        cls,
        *,
        frequency: float | None = None,
        note: str | int | None = None,
        duration: float = 0.25,
    ) -> Sound:
        return cls("triangle", _resolve_freq(frequency, note, 440.0), duration)

    @classmethod
    def square(
        cls,
        *,
        frequency: float | None = None,
        note: str | int | None = None,
        duration: float = 0.22,
        harmonics: int = 12,
    ) -> Sound:
        return cls(
            "square",
            _resolve_freq(frequency, note, 440.0),
            duration,
            (("harmonics", harmonics),),
        )

    @classmethod
    def sawtooth(
        cls,
        *,
        frequency: float | None = None,
        note: str | int | None = None,
        duration: float = 0.25,
        harmonics: int = 16,
    ) -> Sound:
        return cls(
            "sawtooth",
            _resolve_freq(frequency, note, 440.0),
            duration,
            (("harmonics", harmonics),),
        )

    @classmethod
    def noise(
        cls,
        *,
        duration: float = 0.16,
        cutoff: float = 1600.0,
        decay_rate: float = 14.0,
    ) -> Sound:
        return cls(
            "noise",
            cutoff,
            duration,
            (("cutoff", cutoff), ("decay_rate", decay_rate)),
        )

    @classmethod
    def pop(
        cls,
        *,
        frequency: float | None = None,
        note: str | int | None = None,
        duration: float = 0.085,
    ) -> Sound:
        return cls("pop", _resolve_freq(frequency, note, 340.0), duration)

    @classmethod
    def pluck(
        cls,
        *,
        frequency: float | None = None,
        note: str | int | None = None,
        duration: float = 0.38,
        brightness: float = 0.7,
    ) -> Sound:
        return cls(
            "pluck",
            _resolve_freq(frequency, note, 440.0),
            duration,
            (("brightness", brightness),),
        )

    @classmethod
    def glass(
        cls,
        *,
        frequency: float | None = None,
        note: str | int | None = None,
        duration: float = 0.45,
    ) -> Sound:
        return cls("glass", _resolve_freq(frequency, note, 1180.0), duration)

    @classmethod
    def metallic(
        cls,
        *,
        frequency: float | None = None,
        note: str | int | None = None,
        duration: float = 0.5,
    ) -> Sound:
        return cls("metallic", _resolve_freq(frequency, note, 840.0), duration)

    @classmethod
    def bell(
        cls,
        *,
        frequency: float | None = None,
        note: str | int | None = None,
        duration: float = 0.75,
    ) -> Sound:
        return cls("bell", _resolve_freq(frequency, note, 660.0), duration)

    @classmethod
    def bass(
        cls,
        *,
        frequency: float | None = None,
        note: str | int | None = None,
        duration: float = 0.28,
    ) -> Sound:
        return cls("bass", _resolve_freq(frequency, note, 92.0), duration)

    @classmethod
    def explosion(cls, *, duration: float = 0.65, punch: float = 1.0) -> Sound:
        return cls("explosion", 75.0, duration, (("punch", punch),))

    @classmethod
    def whoosh(cls, *, duration: float = 0.35, frequency: float = 600.0) -> Sound:
        return cls("whoosh", frequency, duration)

    @classmethod
    def laser(
        cls,
        *,
        start_freq: float = 1400.0,
        end_freq: float = 180.0,
        duration: float = 0.22,
    ) -> Sound:
        return cls("laser", start_freq, duration, (("end_freq", end_freq),))

    @classmethod
    def sample(cls, path: str, *, duration: float = 0.0) -> Sound:
        return cls("sample", 440.0, duration, (), sample_path=str(path))

    @classmethod
    def custom(
        cls, generator_name: str, *, frequency: float = 440.0, duration: float = 0.3, **params: Any
    ) -> Sound:
        return cls(
            f"custom:{generator_name}",
            frequency,
            duration,
            tuple(sorted(params.items())),
        )


def _lowpass_filter(signal: np.ndarray, sample_rate: int, cutoff: float) -> np.ndarray:
    """Fast vectorized FFT low-pass filter (no SciPy dependency required)."""
    n = signal.shape[0]
    if n < 8:
        return signal
    freqs = np.fft.rfftfreq(n, d=1.0 / sample_rate)
    spec = np.fft.rfft(signal)
    # Smooth 2nd-order Butterworth-like magnitude rolloff
    fc = max(40.0, float(cutoff))
    response = 1.0 / np.sqrt(1.0 + (freqs / fc) ** 4)
    filtered = np.fft.irfft(spec * response, n=n)
    return filtered.astype(np.float32)


def _band_limited_additive(
    t: np.ndarray, freq: float, sample_rate: int, harmonics: int, *, odd_only: bool
) -> np.ndarray:
    nyquist = sample_rate * 0.45
    out = np.zeros_like(t, dtype=np.float32)
    step = 2 if odd_only else 1
    k = 1
    count = 0
    while count < harmonics and (freq * k) < nyquist:
        out += (np.sin(math.tau * freq * k * t) / float(k)).astype(np.float32)
        k += step
        count += 1
    peak = float(np.max(np.abs(out))) if out.size else 1.0
    if peak > 1e-6:
        out /= peak
    return out


class SoundSynthesizer:
    """Deterministic vectorized NumPy sound synthesizer with waveform caching."""

    def __init__(
        self,
        *,
        sample_cache: SampleCache | None = None,
        registry: ExtensionRegistry | None = None,
    ) -> None:
        self._sample_cache = sample_cache or SampleCache()
        self._registry = registry or default_registry
        self._synth_cache: dict[tuple[Any, ...], np.ndarray] = {}

    def render(
        self,
        sound: Sound,
        sample_rate: int = 48000,
        *,
        pitch: float = 1.0,
        duration_override: float | None = None,
    ) -> np.ndarray:
        """Synthesize or load ``sound`` as normalized ``float32`` samples in ``[-1, 1]``."""
        if sound.kind == "sample" and sound.sample_path:
            return self._sample_cache.get(sound.sample_path, sample_rate, pitch=pitch)

        dur = max(
            0.015, float(duration_override if duration_override is not None else sound.duration)
        )
        freq = max(20.0, min(sample_rate * 0.45, float(sound.frequency) * max(0.1, float(pitch))))

        cache_key = (sound.kind, round(freq, 2), round(dur, 4), sample_rate, sound.params)
        cached = self._synth_cache.get(cache_key)
        if cached is not None:
            return cached

        if sound.kind.startswith("custom:"):
            gen_name = sound.kind.split(":", 1)[1]
            gen_fn = self._registry.get_sound(gen_name)
            wave = np.asarray(
                gen_fn(frequency=freq, duration=dur, sample_rate=sample_rate, **sound.param_dict()),
                dtype=np.float32,
            )
            wave = apply_declick(np.clip(wave, -1.0, 1.0), sample_rate)
        else:
            wave = self._synthesize_builtin(sound.kind, freq, dur, sample_rate, sound.param_dict())

        if len(self._synth_cache) > 512:
            self._synth_cache.clear()
        self._synth_cache[cache_key] = wave
        return wave

    def _synthesize_builtin(
        self,
        kind: str,
        freq: float,
        duration: float,
        sample_rate: int,
        params: dict[str, Any],
    ) -> np.ndarray:
        n = max(16, round(duration * sample_rate))
        t = np.arange(n, dtype=np.float32) / float(sample_rate)
        # Deterministic per-sound noise seed derived from parameters
        seed = abs(hash((kind, round(freq, 1), n))) % (2**31)
        rng = np.random.default_rng(seed)

        if kind == "sine":
            env = adsr_envelope(
                n,
                sample_rate,
                attack=float(params.get("attack", 0.005)),
                decay=0.05,
                sustain=0.7,
                release=float(params.get("release", 0.08)),
            )
            sig = np.sin(math.tau * freq * t, dtype=np.float32) * env

        elif kind == "triangle":
            # 2/pi * arcsin(sin(2pi f t))
            env = exp_decay_envelope(n, sample_rate, attack=0.004, decay_rate=6.0)
            sig = (2.0 / math.pi) * np.arcsin(np.sin(math.tau * freq * t)).astype(np.float32) * env

        elif kind == "square":
            harmonics = int(params.get("harmonics", 12))
            env = adsr_envelope(
                n, sample_rate, attack=0.004, decay=0.06, sustain=0.55, release=0.06
            )
            sig = _band_limited_additive(t, freq, sample_rate, harmonics, odd_only=True) * env

        elif kind == "sawtooth":
            harmonics = int(params.get("harmonics", 16))
            env = adsr_envelope(n, sample_rate, attack=0.004, decay=0.08, sustain=0.5, release=0.07)
            sig = _band_limited_additive(t, freq, sample_rate, harmonics, odd_only=False) * env

        elif kind == "noise":
            raw = rng.standard_normal(n).astype(np.float32)
            cutoff = float(params.get("cutoff", freq))
            decay_rate = float(params.get("decay_rate", 14.0))
            sig = _lowpass_filter(raw, sample_rate, cutoff) * exp_decay_envelope(
                n, sample_rate, attack=0.002, decay_rate=decay_rate
            )

        elif kind == "pop":
            # Crisp bubble/pop: quick downward pitch glide + short exp decay
            f_inst = freq * (1.0 + 0.85 * np.exp(-38.0 * t))
            phase = np.cumsum(math.tau * f_inst / sample_rate, dtype=np.float64)
            env = exp_decay_envelope(n, sample_rate, attack=0.0015, decay_rate=36.0)
            sig = np.sin(phase).astype(np.float32) * env

        elif kind == "pluck":
            # Harmonic damped string/marimba pluck with brighter initial transient
            brightness = float(params.get("brightness", 0.7))
            sig = np.zeros(n, dtype=np.float32)
            nyq = sample_rate * 0.45
            for h in range(1, 7):
                hf = freq * h
                if hf >= nyq:
                    break
                amp = (1.0 / (h**1.35)) * (1.0 if h == 1 else brightness)
                decay = (5.5 + h * 4.2) / max(0.2, duration * 2.5)
                sig += (
                    amp
                    * np.sin(math.tau * hf * t, dtype=np.float32)
                    * np.exp(-decay * t, dtype=np.float32)
                )
            # Subtle pick click
            click = _lowpass_filter(rng.standard_normal(n).astype(np.float32), sample_rate, 3200.0)
            sig += 0.12 * click * np.exp(-160.0 * t, dtype=np.float32)
            sig = apply_declick(sig, sample_rate, ramp_ms=1.5)

        elif kind == "glass":
            # Crystalline inharmonic ratios
            ratios = (1.0, 2.32, 3.85, 5.41)
            amps = (0.55, 0.28, 0.16, 0.09)
            decays = (6.0, 9.5, 14.0, 20.0)
            sig = np.zeros(n, dtype=np.float32)
            nyq = sample_rate * 0.45
            for r, a, d in zip(ratios, amps, decays, strict=True):
                if freq * r < nyq:
                    sig += (
                        a
                        * np.sin(math.tau * freq * r * t, dtype=np.float32)
                        * np.exp(-d * t, dtype=np.float32)
                    )
            sig = apply_declick(sig, sample_rate, ramp_ms=1.5)

        elif kind == "metallic":
            ratios = (1.0, 1.47, 2.09, 2.86, 3.74)
            amps = (0.45, 0.30, 0.22, 0.14, 0.08)
            decays = (4.5, 6.2, 8.5, 11.5, 15.0)
            sig = np.zeros(n, dtype=np.float32)
            nyq = sample_rate * 0.45
            for r, a, d in zip(ratios, amps, decays, strict=True):
                if freq * r < nyq:
                    sig += (
                        a
                        * np.sin(math.tau * freq * r * t, dtype=np.float32)
                        * np.exp(-d * t, dtype=np.float32)
                    )
            sig = apply_declick(sig, sample_rate, ramp_ms=1.5)

        elif kind == "bell":
            # Classic harmonic + minor-third / octave bell partials with shimmer
            ratios = (1.0, 1.004, 2.0, 2.4, 3.0, 4.02)
            amps = (0.42, 0.25, 0.24, 0.14, 0.10, 0.07)
            decays = (2.6, 2.9, 4.2, 5.8, 7.5, 10.0)
            sig = np.zeros(n, dtype=np.float32)
            nyq = sample_rate * 0.45
            for r, a, d in zip(ratios, amps, decays, strict=True):
                if freq * r < nyq:
                    sig += (
                        a
                        * np.sin(math.tau * freq * r * t, dtype=np.float32)
                        * np.exp(-d * t, dtype=np.float32)
                    )
            sig = apply_declick(sig, sample_rate, ramp_ms=2.0)

        elif kind == "bass":
            f_inst = freq * (1.0 + 1.8 * np.exp(-26.0 * t))
            phase = np.cumsum(math.tau * f_inst / sample_rate, dtype=np.float64)
            env = exp_decay_envelope(n, sample_rate, attack=0.002, decay_rate=10.5)
            sig = (np.sin(phase) + 0.25 * np.sin(2.0 * phase)).astype(np.float32) * env

        elif kind == "explosion":
            punch = float(params.get("punch", 1.0))
            noise_raw = rng.standard_normal(n).astype(np.float32)
            rumble = _lowpass_filter(noise_raw, sample_rate, 380.0) * exp_decay_envelope(
                n, sample_rate, attack=0.003, decay_rate=4.5
            )
            crackle = _lowpass_filter(noise_raw, sample_rate, 2400.0) * exp_decay_envelope(
                n, sample_rate, attack=0.001, decay_rate=13.0
            )
            sub_f = 90.0 * np.exp(-6.0 * t) + 28.0
            sub_phase = np.cumsum(math.tau * sub_f / sample_rate, dtype=np.float64)
            sub = np.sin(sub_phase).astype(np.float32) * exp_decay_envelope(
                n, sample_rate, attack=0.002, decay_rate=7.5
            )
            sig = 0.55 * rumble + 0.30 * crackle + 0.45 * punch * sub

        elif kind == "whoosh":
            raw = rng.standard_normal(n).astype(np.float32)
            filtered = _lowpass_filter(raw, sample_rate, max(250.0, freq * 2.0))
            # Smooth bell-shaped swell
            swell = np.sin(math.pi * (t / max(1e-5, duration)), dtype=np.float32) ** 1.6
            sig = filtered * swell

        elif kind == "laser":
            end_freq = max(30.0, float(params.get("end_freq", 180.0)))
            ratio = end_freq / max(20.0, freq)
            f_inst = freq * (ratio ** (t / max(1e-5, duration)))
            phase = np.cumsum(math.tau * f_inst / sample_rate, dtype=np.float64)
            env = exp_decay_envelope(n, sample_rate, attack=0.002, decay_rate=9.0)
            sig = (0.75 * np.sin(phase) + 0.25 * np.sin(2.0 * phase)).astype(np.float32) * env

        else:
            env = exp_decay_envelope(n, sample_rate, attack=0.004, decay_rate=8.0)
            sig = np.sin(math.tau * freq * t, dtype=np.float32) * env

        # Normalize peak gently to <= 0.95 so volume scaling is predictable.
        peak = float(np.max(np.abs(sig))) if sig.size else 0.0
        if peak > 0.95:
            sig = (sig / peak * 0.95).astype(np.float32)
        return apply_declick(sig, sample_rate, ramp_ms=1.5)

    def clear_cache(self) -> None:
        self._synth_cache.clear()
