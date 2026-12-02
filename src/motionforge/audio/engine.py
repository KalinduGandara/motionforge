"""High-level AudioEngine coordinating offline WAV rendering and preview-only Pygame Mixer."""

from __future__ import annotations

import contextlib
from pathlib import Path
from typing import Any

import numpy as np

from motionforge.audio.effects import stereo_pan_gains
from motionforge.audio.mixer import AudioMixer
from motionforge.audio.scheduler import AudioEvent, AudioScheduler
from motionforge.audio.synthesizer import SoundSynthesizer
from motionforge.core.clock import SimulationClock
from motionforge.core.config import AudioConfig


class PreviewAudioPlayer:
    """Real-time preview audio playback using Pygame Mixer.

    Strictly isolated to interactive Preview mode; never initialized or used
    during headless offline video rendering.
    """

    def __init__(
        self,
        config: AudioConfig,
        synthesizer: SoundSynthesizer,
    ) -> None:
        self.config = config
        self.synthesizer = synthesizer
        self._available: bool = False
        self._pg_mixer: Any = None
        self._sound_cache: dict[tuple[Any, ...], Any] = {}

        if not config.enabled:
            return
        try:
            import pygame.mixer as pg_mixer

            if not pg_mixer.get_init():
                pg_mixer.init(
                    frequency=int(config.sample_rate),
                    size=-16,
                    channels=2,
                    buffer=512,
                )
            pg_mixer.set_num_channels(max(16, int(config.max_polyphony)))
            self._pg_mixer = pg_mixer
            self._available = True
        except Exception:
            # Preview gracefully runs silent if no audio output device exists.
            self._available = False

    @property
    def available(self) -> bool:
        return self._available

    def play_event(self, event: AudioEvent) -> None:
        if not self._available or self._pg_mixer is None:
            return
        sr = int(self.config.sample_rate)
        key = (
            event.sound.kind,
            round(event.sound.frequency * event.pitch, 1),
            round(event.duration or event.sound.duration, 3),
            event.sound.sample_path,
        )
        pg_sound = self._sound_cache.get(key)
        if pg_sound is None:
            clip = self.synthesizer.render(
                event.sound,
                sr,
                pitch=event.pitch,
                duration_override=event.duration,
            )
            stereo = np.stack([clip, clip], axis=1) if clip.ndim == 1 else clip[:, :2]
            pcm = np.round(np.clip(stereo, -1.0, 1.0) * 32767.0).astype("<i2")
            pg_sound = self._pg_mixer.Sound(buffer=pcm.tobytes())
            if len(self._sound_cache) > 256:
                self._sound_cache.clear()
            self._sound_cache[key] = pg_sound

        channel = self._pg_mixer.find_channel(True)
        if channel is not None:
            gl, gr = stereo_pan_gains(event.pan)
            vol = max(0.0, min(1.0, event.volume * self.config.master_volume))
            channel.set_volume(vol * gl, vol * gr)
            channel.play(pg_sound)

    def close(self) -> None:
        self._sound_cache.clear()
        if self._available and self._pg_mixer is not None:
            with contextlib.suppress(Exception):
                self._pg_mixer.stop()


class AudioEngine:
    """Facade combining AudioScheduler, SoundSynthesizer, AudioMixer, and optional preview audio."""

    def __init__(
        self,
        clock: SimulationClock,
        config: AudioConfig | None = None,
        *,
        enable_preview_playback: bool = False,
    ) -> None:
        self.config = config or AudioConfig()
        self.synthesizer = SoundSynthesizer()
        self.mixer = AudioMixer(self.config, synthesizer=self.synthesizer)
        self.preview_player: PreviewAudioPlayer | None = None
        if enable_preview_playback and self.config.enabled:
            self.preview_player = PreviewAudioPlayer(self.config, self.synthesizer)
        self.scheduler = AudioScheduler(
            clock,
            self.config,
            on_schedule=self.preview_player.play_event if self.preview_player else None,
        )

    def render_wav(self, duration: float, output_path: str | Path) -> Path:
        return self.mixer.render_to_wav(self.scheduler.events, duration, output_path)

    def close(self) -> None:
        if self.preview_player is not None:
            self.preview_player.close()
