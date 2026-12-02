"""Authoritative integer-tick simulation clock with drift-free rational frame scheduling."""

from __future__ import annotations

from fractions import Fraction


class SimulationClock:
    """Deterministic simulation clock independent of wall-clock time.

    Simulation time is defined strictly by integer ``tick / tick_rate``.
    Video frame capture uses exact ``fractions.Fraction`` comparisons so
    arbitrary non-divisible tick/frame rate ratios (such as 100 Hz / 60 FPS)
    never accumulate floating-point drift.
    """

    def __init__(
        self,
        tick_rate: int = 240,
        fps: int = 60,
        duration: float = 30.0,
    ) -> None:
        if tick_rate <= 0:
            raise ValueError(f"tick_rate must be positive, got {tick_rate}")
        if fps <= 0:
            raise ValueError(f"fps must be positive, got {fps}")
        if duration <= 0:
            raise ValueError(f"duration must be positive, got {duration}")

        self.tick_rate: int = int(tick_rate)
        self.fps: int = int(fps)
        self.duration: float = float(duration)

        self._dt_exact: Fraction = Fraction(1, self.tick_rate)
        self._frame_dt_exact: Fraction = Fraction(1, self.fps)
        self._dt: float = 1.0 / self.tick_rate
        self._frame_dt: float = 1.0 / self.fps
        self._total_frames: int = max(1, round(self.duration * self.fps))

        self._tick: int = 0
        self._frame_index: int = 0

    @property
    def tick(self) -> int:
        """Current integer simulation tick."""
        return self._tick

    @property
    def dt(self) -> float:
        """Fixed simulation timestep in seconds."""
        return self._dt

    @property
    def dt_exact(self) -> Fraction:
        """Exact rational simulation timestep."""
        return self._dt_exact

    @property
    def frame_dt(self) -> float:
        """Nominal video frame interval in seconds."""
        return self._frame_dt

    @property
    def time(self) -> float:
        """Exact simulation time in seconds as float."""
        return self._tick / self.tick_rate

    @property
    def time_exact(self) -> Fraction:
        """Exact rational simulation time."""
        return Fraction(self._tick, self.tick_rate)

    @property
    def frame_index(self) -> int:
        """Index of the next video frame to capture (0-based)."""
        return self._frame_index

    @property
    def total_frames(self) -> int:
        """Total number of video frames scheduled for the configured duration."""
        return self._total_frames

    @property
    def is_complete(self) -> bool:
        """Return True once all scheduled video frames have been captured."""
        return self._frame_index >= self._total_frames

    @property
    def next_frame_time_exact(self) -> Fraction:
        """Exact rational timestamp of the next scheduled video frame."""
        return Fraction(self._frame_index, self.fps)

    def advance_tick(self) -> int:
        """Advance the authoritative simulation clock by one integer tick."""
        self._tick += 1
        return self._tick

    def is_frame_due(self) -> bool:
        """Return True if the next scheduled video frame is due at or before current tick."""
        if self._frame_index >= self._total_frames:
            return False
        return self.time_exact >= self.next_frame_time_exact

    def consume_frame(self) -> tuple[int, float]:
        """Mark the current due frame as captured and return ``(frame_index, alpha)``.

        ``alpha`` lies in ``[0.0, 1.0]`` and gives the interpolation weight between
        the previous tick state (``0.0``) and the current tick state (``1.0``).
        When ``tick_rate`` is an exact multiple of ``fps``, ``alpha`` is always ``1.0``.
        """
        if not self.is_frame_due():
            raise RuntimeError(
                f"No video frame is due at tick {self._tick} (t={self.time:.6f}s, "
                f"next frame {self._frame_index} at {float(self.next_frame_time_exact):.6f}s)."
            )

        frame_idx = self._frame_index
        target = self.next_frame_time_exact
        if self._tick == 0:
            alpha = 1.0
        else:
            prev_t = Fraction(self._tick - 1, self.tick_rate)
            alpha_exact = (target - prev_t) / self._dt_exact
            alpha = max(0.0, min(1.0, float(alpha_exact)))

        self._frame_index += 1
        return frame_idx, alpha

    def sample_index(self, sample_rate: int, event_time: float | None = None) -> int:
        """Convert a simulation timestamp to an exact audio sample index."""
        t = self.time if event_time is None else event_time
        return round(t * sample_rate)

    def reset(self) -> None:
        """Reset tick and frame counters back to zero."""
        self._tick = 0
        self._frame_index = 0
