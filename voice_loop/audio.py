"""Frames, and a scripted source that produces them without a microphone.

A real loop reads 20 ms frames from an audio device. Everything downstream only
needs the frame's energy and whatever the recogniser heard in it, so a scripted
source is enough to test the whole loop on a clock that never drifts.
"""

from __future__ import annotations

from dataclasses import dataclass

FRAME_MS = 20
SPEECH_RMS = 0.62
SILENCE_RMS = 0.02


@dataclass(frozen=True)
class Frame:
    seq: int
    at_ms: int
    rms: float
    text: str = ""

    @property
    def is_speech(self) -> bool:
        return bool(self.text.strip())


def scripted_frames(script: list[tuple[int, str]], start_ms: int = 0) -> list[Frame]:
    """Build frames from `(duration_ms, spoken_text)` segments.

    A segment with text is speech for its whole duration; an empty one is
    silence. The text is spread evenly over the segment's frames, which is a
    stand-in for the recogniser hearing a word every so often.
    """
    frames: list[Frame] = []
    at_ms = start_ms
    seq = 0
    for duration_ms, text in script:
        if duration_ms <= 0:
            raise ValueError("segment duration must be positive")
        count = max(1, round(duration_ms / FRAME_MS))
        words = text.split()
        for index in range(count):
            spoken = ""
            if words:
                position = (index * len(words)) // count
                if index == 0 or (position != ((index - 1) * len(words)) // count):
                    spoken = words[position]
            frames.append(
                Frame(seq=seq, at_ms=at_ms, rms=SPEECH_RMS if words else SILENCE_RMS, text=spoken)
            )
            seq += 1
            at_ms += FRAME_MS
    return frames
