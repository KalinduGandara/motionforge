# Audio Synthesis, Scheduling, and Synchronization

## Architecture & Exact Synchronization

Offline video export never captures system audio and never initializes `pygame.mixer`. Instead:

1. Scenes schedule `AudioEvent`s via `self.audio.play(sound, at=event.time, ...)` using exact simulation timestamps from `SimulationClock`.
2. During offline export, `AudioMixer` renders every scheduled event into a `48,000 Hz` stereo `float32` master buffer at exact sample offset:
   ```python
   sample_index = round(event.time * sample_rate)
   ```
   For example, a collision at `0.214 s` at `48 kHz` starts at sample `10,272`.
3. Master gain, optional multi-tap stereo reverb, cosine edge fades, and a soft-knee `tanh` peak limiter prevent hard clipping even during dense chain reactions.
4. `AudioMixer` writes 16-bit PCM WAV, which FFmpeg muxes with AAC (`192 kbps`) into the final MP4.

## Built-In Procedural Sound Generators

All 14 generators are vectorized in NumPy with click-free attack/release ramps:

- Oscillators: `Sound.sine`, `Sound.triangle`, `Sound.square` (band-limited), `Sound.sawtooth` (band-limited), `Sound.noise` (low-pass filtered).
- Percussive & Musical: `Sound.pop`, `Sound.pluck`, `Sound.glass`, `Sound.metallic`, `Sound.bell`, `Sound.bass`.
- FX: `Sound.explosion`, `Sound.whoosh`, `Sound.laser`.
- Samples & Extensions: `Sound.sample("path/to/hit.wav")`, `Sound.custom("my_synth", ...)`.

## Musical Utilities

```python
from motionforge import Melody, Scale, Sound

scale = Scale.pentatonic("C4", octaves=2)
melody = Melody(scale.notes, loop=True, ping_pong=True)
self.audio.play(Sound.pluck(note=melody.next()), at=event.time)
```

Helpers: `note_to_midi`, `midi_to_note`, `midi_to_freq`, `note_to_freq`, `Scale` (`major`, `minor`, `pentatonic`, `minor_pentatonic`, `chromatic`, `dorian`, `lydian`), `build_chord`, `Melody`, and `Melody.arpeggio`.

## Physics-to-Audio Helpers & Anti-Spam Policies

- `self.audio.pan_from_x(x, half_width)` maps world X position to constant-power stereo pan.
- `self.audio.volume_from_impulse(impulse)` maps impact strength smoothly to volume.
- `AudioConfig` enforces `min_collision_impulse`, `collision_cooldown`, contact deduplication, and `max_polyphony`.
- `tail_policy`: `"clip_fade"` (default: smooth fade-out at video duration), `"hard_cut"`, or `"extend_audio"`.
