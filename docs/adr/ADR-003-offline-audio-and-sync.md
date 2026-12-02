# ADR-003: Offline Vectorized Audio Mixing Decoupled from Preview Playback

## Status
Accepted

## Context
Capturing audio via system loopback or Pygame Mixer timing introduces audio-video desynchronization, jitter, hardware dependency, and fails completely in headless environments (CI, Linux servers, Colab).

## Decision
1. **Timestamped Event Scheduling**: `AudioScheduler` records `AudioEvent` objects carrying exact simulation timestamps (`event.time` from `SimulationClock`), guarded by configurable cooldown, minimum impulse, contact deduplication, and polyphony limits.
2. **Deterministic Offline Mixer**: `AudioMixer` synthesizes procedural waveforms (vectorized NumPy) or loads cached WAV samples into a 48 kHz stereo `float32` master buffer, placing every sound at `sample_index = round(event.time * sample_rate)` with constant-power stereo panning, optional reverb, edge fades, and soft knee limiting (`tanh` above threshold) to eliminate hard clipping.
3. **Preview Isolation**: `pygame.mixer` is initialized ONLY in interactive `PreviewRunner` and never imported or touched by `OfflineRunner`.

## Trade-offs
- **Pros**: Sample-accurate audio/video synchronization; zero audio hardware required for rendering; rich original procedural & musical audio out of the box.
- **Cons**: Offline audio is mixed after simulation completes (requiring ~23 MB RAM per minute of 48 kHz stereo float32 audio—easily affordable for short-form video).
