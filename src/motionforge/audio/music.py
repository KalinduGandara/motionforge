"""Musical note conversion, scales, chords, arpeggios, and melody sequencers."""

from __future__ import annotations

import re
from collections.abc import Sequence

_NOTE_SEMITONES: dict[str, int] = {
    "C": 0,
    "D": 2,
    "E": 4,
    "F": 5,
    "G": 7,
    "A": 9,
    "B": 11,
}

_SEMITONE_NAMES: tuple[str, ...] = (
    "C",
    "C#",
    "D",
    "D#",
    "E",
    "F",
    "F#",
    "G",
    "G#",
    "A",
    "A#",
    "B",
)

_NOTE_RE = re.compile(r"^([A-Ga-g])([#b]?)(-?\d+)$")

SCALE_INTERVALS: dict[str, tuple[int, ...]] = {
    "major": (0, 2, 4, 5, 7, 9, 11),
    "minor": (0, 2, 3, 5, 7, 8, 10),
    "pentatonic": (0, 2, 4, 7, 9),
    "major_pentatonic": (0, 2, 4, 7, 9),
    "minor_pentatonic": (0, 3, 5, 7, 10),
    "chromatic": tuple(range(12)),
    "dorian": (0, 2, 3, 5, 7, 9, 10),
    "lydian": (0, 2, 4, 6, 7, 9, 11),
}


def note_to_midi(note: str) -> int:
    """Convert scientific pitch notation (e.g. ``'C4'``, ``'F#5'``, ``'Bb3'``) to MIDI number."""
    match = _NOTE_RE.match(note.strip())
    if not match:
        raise ValueError(f"Invalid musical note name: {note!r}")
    letter, accidental, octave_str = match.groups()
    semitone = _NOTE_SEMITONES[letter.upper()]
    if accidental == "#":
        semitone += 1
    elif accidental == "b":
        semitone -= 1
    octave = int(octave_str)
    return (octave + 1) * 12 + semitone


def midi_to_note(midi: int) -> str:
    """Convert a MIDI note number to scientific pitch notation (sharp spelling)."""
    octave = (midi // 12) - 1
    name = _SEMITONE_NAMES[midi % 12]
    return f"{name}{octave}"


def midi_to_freq(midi: int | float) -> float:
    """Convert a MIDI note number (69 = A4 = 440 Hz) to frequency in Hz."""
    return 440.0 * (2.0 ** ((float(midi) - 69.0) / 12.0))


def note_to_freq(note: str | int | float) -> float:
    """Convert a note name, MIDI note integer, or numeric Hz value into frequency in Hz."""
    if isinstance(note, str):
        return midi_to_freq(note_to_midi(note))
    if isinstance(note, int):
        return midi_to_freq(note)
    return float(note)


class Scale:
    """Generates musical scales as note names, MIDI numbers, or frequencies."""

    def __init__(self, root: str = "C4", mode: str = "pentatonic", octaves: int = 2) -> None:
        key = mode.strip().lower()
        if key not in SCALE_INTERVALS:
            raise ValueError(f"Unknown scale mode {mode!r}. Available: {sorted(SCALE_INTERVALS)}")
        self.root = root
        self.mode = key
        self.octaves = max(1, int(octaves))
        root_midi = note_to_midi(root)
        intervals = SCALE_INTERVALS[key]
        self.midi_notes: list[int] = [
            root_midi + oct_idx * 12 + step for oct_idx in range(self.octaves) for step in intervals
        ]
        # Include the closing tonic octave note
        self.midi_notes.append(root_midi + self.octaves * 12)

    @property
    def notes(self) -> list[str]:
        return [midi_to_note(m) for m in self.midi_notes]

    @property
    def frequencies(self) -> list[float]:
        return [midi_to_freq(m) for m in self.midi_notes]

    def degree(self, index: int) -> str:
        return self.notes[index % len(self.notes)]

    @classmethod
    def major(cls, root: str = "C4", octaves: int = 2) -> Scale:
        return cls(root=root, mode="major", octaves=octaves)

    @classmethod
    def minor(cls, root: str = "A3", octaves: int = 2) -> Scale:
        return cls(root=root, mode="minor", octaves=octaves)

    @classmethod
    def pentatonic(cls, root: str = "C4", octaves: int = 2) -> Scale:
        return cls(root=root, mode="pentatonic", octaves=octaves)

    @classmethod
    def chromatic(cls, root: str = "C4", octaves: int = 1) -> Scale:
        return cls(root=root, mode="chromatic", octaves=octaves)


def build_chord(root: str, quality: str = "major") -> list[str]:
    """Return note names for a triad or seventh chord built on ``root``."""
    intervals_map = {
        "major": (0, 4, 7),
        "minor": (0, 3, 7),
        "dim": (0, 3, 6),
        "aug": (0, 4, 8),
        "sus2": (0, 2, 7),
        "sus4": (0, 5, 7),
        "maj7": (0, 4, 7, 11),
        "min7": (0, 3, 7, 10),
        "dom7": (0, 4, 7, 10),
    }
    q = quality.strip().lower()
    if q not in intervals_map:
        raise ValueError(f"Unknown chord quality {quality!r}. Available: {sorted(intervals_map)}")
    root_m = note_to_midi(root)
    return [midi_to_note(root_m + iv) for iv in intervals_map[q]]


class Melody:
    """Stateful deterministic note sequencer decoupled from sound synthesis."""

    def __init__(
        self,
        notes: Sequence[str | int],
        *,
        loop: bool = True,
        ping_pong: bool = False,
    ) -> None:
        if not notes:
            raise ValueError("Melody requires at least one note.")
        raw = [midi_to_note(n) if isinstance(n, int) else str(n) for n in notes]
        if ping_pong and len(raw) > 2:
            raw = raw + list(reversed(raw[1:-1]))
        self._notes: list[str] = raw
        self.loop: bool = bool(loop)
        self._index: int = 0

    @classmethod
    def from_scale(
        cls,
        root: str = "C4",
        mode: str = "pentatonic",
        octaves: int = 2,
        *,
        loop: bool = True,
        ping_pong: bool = False,
    ) -> Melody:
        return cls(
            Scale(root=root, mode=mode, octaves=octaves).notes, loop=loop, ping_pong=ping_pong
        )

    @classmethod
    def arpeggio(
        cls,
        root: str = "C4",
        quality: str = "maj7",
        *,
        octaves: int = 2,
        loop: bool = True,
        ping_pong: bool = True,
    ) -> Melody:
        base = [note_to_midi(n) for n in build_chord(root, quality)]
        expanded = [m + 12 * o for o in range(max(1, octaves)) for m in base]
        return cls(expanded, loop=loop, ping_pong=ping_pong)

    def peek(self) -> str:
        idx = (
            self._index % len(self._notes) if self.loop else min(self._index, len(self._notes) - 1)
        )
        return self._notes[idx]

    def next(self) -> str:
        """Return the current note name and advance the sequence index."""
        note = self.peek()
        if self.loop:
            self._index = (self._index + 1) % len(self._notes)
        elif self._index < len(self._notes) - 1:
            self._index += 1
        return note

    def next_freq(self) -> float:
        return note_to_freq(self.next())

    def reset(self) -> None:
        self._index = 0

    def __len__(self) -> int:
        return len(self._notes)
