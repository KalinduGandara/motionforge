"""Tests for audio timestamp-to-sample mapping, procedural synthesis, musical scales, and mixing."""

from __future__ import annotations

from pathlib import Path

import numpy as np
import pytest

from motionforge.audio.mixer import AudioMixer
from motionforge.audio.music import Melody, Scale, note_to_freq
from motionforge.audio.samples import load_wav_file
from motionforge.audio.scheduler import AudioEvent, AudioScheduler
from motionforge.audio.synthesizer import Sound, SoundSynthesizer
from motionforge.core.clock import SimulationClock
from motionforge.core.config import AudioConfig


def test_exact_timestamp_to_sample_alignment() -> None:
    cfg = AudioConfig(
        sample_rate=48000,
        channels=2,
        master_volume=1.0,
        fade_in=0.0,
        fade_out=0.0,
        reverb=0.0,
    )
    mixer = AudioMixer(cfg)
    event_time = 0.214
    expected_sample = round(event_time * 48000)  # 10,272
    assert expected_sample == 10272

    ev = AudioEvent(
        time=event_time,
        tick=51,
        sound=Sound.sine(frequency=440.0, duration=0.1, attack=0.001, release=0.01),
        volume=0.8,
        pan=0.0,
    )
    mixed = mixer.mix([ev], duration=0.5)

    assert mixed.shape == (24000, 2)
    # Strictly silent before the scheduled sample index
    assert float(np.max(np.abs(mixed[:expected_sample]))) == 0.0
    # Non-zero signal starts promptly at/right after sample 10,272
    assert float(np.max(np.abs(mixed[expected_sample : expected_sample + 200]))) > 0.1


def test_overlapping_audio_mixing_prevents_hard_clipping(tmp_path: Path) -> None:
    cfg = AudioConfig(sample_rate=48000, master_volume=1.0, max_polyphony=32)
    mixer = AudioMixer(cfg)

    # 20 loud overlapping sounds triggered near the same timestamp
    events = [
        AudioEvent(
            time=0.05 + i * 0.002,
            tick=12 + i,
            sound=Sound.pluck(frequency=220.0 + i * 25.0, duration=0.35),
            volume=1.0,
            pan=(i % 3 - 1) * 0.5,
        )
        for i in range(20)
    ]

    mixed = mixer.mix(events, duration=0.6)
    peak = float(np.max(np.abs(mixed)))
    assert np.all(np.isfinite(mixed))
    assert 0.5 < peak <= 0.985

    wav_path = mixer.write_wav(mixed, tmp_path / "mixed.wav")
    loaded, sr = load_wav_file(wav_path)
    assert sr == 48000
    assert loaded.shape == mixed.shape


def test_all_procedural_generators_produce_valid_audio() -> None:
    synth = SoundSynthesizer()
    sounds = [
        Sound.sine(note="A4", duration=0.1),
        Sound.triangle(note="C4", duration=0.1),
        Sound.square(note="E4", duration=0.1),
        Sound.sawtooth(note="G4", duration=0.1),
        Sound.noise(duration=0.1),
        Sound.pop(frequency=340.0),
        Sound.pluck(note="D4", duration=0.15),
        Sound.glass(note="A5", duration=0.15),
        Sound.metallic(frequency=900.0, duration=0.15),
        Sound.bell(note="C5", duration=0.2),
        Sound.bass(frequency=80.0, duration=0.15),
        Sound.explosion(duration=0.2),
        Sound.whoosh(duration=0.15),
        Sound.laser(duration=0.15),
    ]
    for snd in sounds:
        arr = synth.render(snd, sample_rate=48000)
        assert arr.size > 0
        assert np.all(np.isfinite(arr))
        assert float(np.max(np.abs(arr))) <= 1.0


def test_musical_scales_and_scheduler_cooldown() -> None:
    assert note_to_freq("A4") == pytest.approx(440.0, abs=1e-4)
    assert note_to_freq("C4") == pytest.approx(261.6256, abs=1e-3)

    scale = Scale.pentatonic("C4", octaves=1)
    assert scale.notes == ["C4", "D4", "E4", "G4", "A4", "C5"]

    mel = Melody(["C4", "E4", "G4"], loop=True)
    assert [mel.next() for _ in range(5)] == ["C4", "E4", "G4", "C4", "E4"]

    clock = SimulationClock(tick_rate=240, fps=60, duration=2.0)
    cfg = AudioConfig(min_collision_impulse=50.0, collision_cooldown=0.05)
    sched = AudioScheduler(clock, cfg)

    # Below impulse threshold -> rejected
    assert sched.play(Sound.pop(), at=0.1, entity_id="b1", impulse=10.0) is None
    # Valid impact -> accepted
    assert sched.play(Sound.pop(), at=0.1, entity_id="b1", impulse=120.0) is not None
    # Inside cooldown window -> rejected
    assert sched.play(Sound.pop(), at=0.12, entity_id="b1", impulse=120.0) is None
    # After cooldown -> accepted
    assert sched.play(Sound.pop(), at=0.17, entity_id="b1", impulse=120.0) is not None
    assert sched.event_count == 2
