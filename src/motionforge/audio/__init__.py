"""Audio subsystem: procedural synthesis, samples, music theory, scheduling, and offline mixing."""

from motionforge.audio.effects import (
    apply_fades,
    apply_simple_reverb,
    soft_limit,
    stereo_pan_gains,
)
from motionforge.audio.engine import AudioEngine, PreviewAudioPlayer
from motionforge.audio.envelope import adsr_envelope, apply_declick, exp_decay_envelope
from motionforge.audio.mixer import AudioMixer
from motionforge.audio.music import (
    Melody,
    Scale,
    build_chord,
    midi_to_freq,
    midi_to_note,
    note_to_freq,
    note_to_midi,
)
from motionforge.audio.samples import SampleCache, load_wav_file, resample_audio
from motionforge.audio.scheduler import AudioEvent, AudioPolicy, AudioScheduler
from motionforge.audio.synthesizer import Sound, SoundSynthesizer

__all__ = [
    "AudioEngine",
    "AudioEvent",
    "AudioMixer",
    "AudioPolicy",
    "AudioScheduler",
    "Melody",
    "PreviewAudioPlayer",
    "SampleCache",
    "Scale",
    "Sound",
    "SoundSynthesizer",
    "adsr_envelope",
    "apply_declick",
    "apply_fades",
    "apply_simple_reverb",
    "build_chord",
    "exp_decay_envelope",
    "load_wav_file",
    "midi_to_freq",
    "midi_to_note",
    "note_to_freq",
    "note_to_midi",
    "resample_audio",
    "soft_limit",
    "stereo_pan_gains",
]
