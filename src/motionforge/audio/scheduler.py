"""Timestamped AudioEvent scheduling with collision policies and cooldowns."""

from __future__ import annotations

from collections.abc import Callable
from dataclasses import dataclass, field
from typing import Any

from motionforge.audio.synthesizer import Sound
from motionforge.core.clock import SimulationClock
from motionforge.core.config import AudioConfig


@dataclass(slots=True)
class AudioEvent:
    """Single scheduled sound event aligned to an exact simulation timestamp."""

    time: float
    tick: int
    sound: Sound
    volume: float = 0.8
    pitch: float = 1.0
    pan: float = 0.0
    duration: float | None = None
    entity_id: str | None = None
    effects: dict[str, Any] = field(default_factory=dict)

    def sample_index(self, sample_rate: int) -> int:
        """Return exact starting sample index for ``sample_rate``."""
        return round(self.time * sample_rate)


@dataclass(slots=True)
class AudioPolicy:
    """Configurable guardrails preventing collision audio spam."""

    min_impulse: float = 5.0
    cooldown: float = 0.02
    dedup_window: float = 0.008
    max_polyphony: int = 32


class AudioScheduler:
    """Collects timestamped AudioEvents during simulation without controlling simulation state."""

    def __init__(
        self,
        clock: SimulationClock,
        config: AudioConfig | None = None,
        *,
        on_schedule: Callable[[AudioEvent], None] | None = None,
    ) -> None:
        cfg = config or AudioConfig()
        self._clock = clock
        self.enabled: bool = bool(cfg.enabled)
        self.policy = AudioPolicy(
            min_impulse=cfg.min_collision_impulse,
            cooldown=cfg.collision_cooldown,
            dedup_window=min(0.008, cfg.collision_cooldown * 0.5),
            max_polyphony=cfg.max_polyphony,
        )
        self._on_schedule = on_schedule
        self._events: list[AudioEvent] = []
        self._last_entity_time: dict[str, float] = {}
        self._last_kind_time: dict[tuple[str, int], float] = {}

    def set_preview_hook(self, callback: Callable[[AudioEvent], None] | None) -> None:
        self._on_schedule = callback

    @property
    def events(self) -> list[AudioEvent]:
        return self._events

    @property
    def event_count(self) -> int:
        return len(self._events)

    def play(
        self,
        sound: Sound,
        *,
        at: float | None = None,
        volume: float = 0.8,
        pitch: float = 1.0,
        pan: float = 0.0,
        duration: float | None = None,
        entity_id: str | None = None,
        impulse: float | None = None,
        force: bool = False,
        effects: dict[str, Any] | None = None,
    ) -> AudioEvent | None:
        """Schedule ``sound`` at exact simulation timestamp ``at`` (defaults to ``clock.time``)."""
        if not self.enabled:
            return None

        event_time = self._clock.time if at is None else max(0.0, float(at))

        if not force:
            if impulse is not None and impulse < self.policy.min_impulse:
                return None
            if entity_id is not None and self.policy.cooldown > 0.0:
                last_t = self._last_entity_time.get(entity_id)
                if last_t is not None and (event_time - last_t) < self.policy.cooldown:
                    return None
            # Deduplicate identical simultaneous triggers (e.g. double edge hits on same tick)
            dedup_key = (sound.kind, round(sound.frequency))
            last_same = self._last_kind_time.get(dedup_key)
            if last_same is not None and (event_time - last_same) < self.policy.dedup_window:
                return None
            self._last_kind_time[dedup_key] = event_time
            if entity_id is not None:
                self._last_entity_time[entity_id] = event_time

        ev = AudioEvent(
            time=event_time,
            tick=self._clock.tick,
            sound=sound,
            volume=max(0.0, min(2.0, float(volume))),
            pitch=max(0.1, min(8.0, float(pitch))),
            pan=max(-1.0, min(1.0, float(pan))),
            duration=duration,
            entity_id=entity_id,
            effects=dict(effects) if effects else {},
        )
        self._events.append(ev)
        if self._on_schedule is not None:
            self._on_schedule(ev)
        return ev

    @staticmethod
    def pan_from_x(x: float, half_width: float = 540.0, max_pan: float = 0.85) -> float:
        """Map world X position to stereo pan in ``[-max_pan, +max_pan]``."""
        if half_width <= 0.0:
            return 0.0
        return max(-max_pan, min(max_pan, (float(x) / float(half_width)) * max_pan))

    @staticmethod
    def volume_from_impulse(
        impulse: float,
        *,
        ref_impulse: float = 450.0,
        min_vol: float = 0.18,
        max_vol: float = 0.95,
    ) -> float:
        """Map physics collision impulse smoothly to an expressive audio volume."""
        norm = max(0.0, min(1.0, float(impulse) / max(1.0, float(ref_impulse))))
        return min_vol + (max_vol - min_vol) * (norm**0.65)

    def clear(self) -> None:
        self._events.clear()
        self._last_entity_time.clear()
        self._last_kind_time.clear()
