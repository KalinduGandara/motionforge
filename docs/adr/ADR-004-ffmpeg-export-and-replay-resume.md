# ADR-004: FFmpeg Streaming Export, Encoder Probing, and Replay-Based Resume

## Status
Accepted

## Context
Encoding 1080×1920 60 FPS video via intermediate PNG files wastes disk I/O for normal runs, while libraries like MoviePy add fragile wrappers and high memory overhead. Meanwhile, long renders benefit from crash recovery, and hardware encoders listed by `ffmpeg -encoders` often fail at runtime when drivers or GPUs are unavailable.

## Decision
1. **Direct FFmpeg Subprocess**: Invoke FFmpeg directly with explicit argument lists (`shell=False`), draining stderr on a background daemon thread to avoid pipe deadlocks.
2. **Two Export Strategies**:
   - **Streaming Mode (Default)**: Pipe raw RGB24 bytes directly to FFmpeg stdin (`O(1)` frame memory), then mux the rendered 48 kHz WAV into final H.264/AAC MP4 (stream-copying the already-encoded video track for near-instant muxing).
   - **Frame Sequence Mode**: Write atomically renamed numbered PNG frames (`frame_000001.png`) for inspection, transparency, or resume support.
3. **Active Hardware Encoder Probing**: Probe candidate encoders (`h264_nvenc`, `h264_videotoolbox`, `h264_qsv`, `h264_amf`) with a real 1-frame tiny test encode before using them, always falling back safely to `libx264`.
4. **Deterministic Replay-Based Resume**: Store a JSON checkpoint manifest containing scene ID, SHA-256 of scene source and resolved config, seed, backend, and completed frames. On `--resume`, verify fingerprints strictly (refusing mismatched runs), skip drawing already-rendered contiguous frames while replaying deterministic simulation to collect full state and audio events, and resume rendering from the next missing frame. Avoid `pickle` entirely; provide a `StateCheckpointable` protocol for future explicit state serialization.

## Trade-offs
- **Pros**: Fast, low-memory streaming default; rock-solid encoder fallback; safe, pickle-free crash recovery without fragile binary state snapshots.
- **Cons**: Replay-based resume re-runs physics ticks up to the resume point (typically < 1 second of CPU for 30s animations, far faster than re-rendering frames).
