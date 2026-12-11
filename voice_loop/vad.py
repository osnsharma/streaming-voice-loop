"""An energy VAD with a start confirmation and an end hangover.

Two knobs matter. `start_frames` stops a single loud frame (a door, a click) from
opening a turn. `end_silence_ms` is the hangover: speech is not over until the
line has been quiet that long, which is what keeps a pause for breath from
ending the turn.
"""

from __future__ import annotations

from dataclasses import dataclass

from voice_loop.audio import FRAME_MS, Frame


@dataclass(frozen=True)
class VadEvent:
    kind: str  # "speech_start" or "speech_end"
    at_ms: int


class EnergyVad:
    def __init__(
        self,
        threshold: float = 0.15,
        start_frames: int = 2,
        end_silence_ms: int = 300,
    ) -> None:
        if start_frames < 1:
            raise ValueError("start_frames must be at least 1")
        if end_silence_ms < 0:
            raise ValueError("end_silence_ms must be zero or greater")
        self.threshold = threshold
        self.start_frames = start_frames
        self.end_silence_ms = end_silence_ms
        self.speaking = False
        self._loud_run = 0
        self._quiet_run_ms = 0

    def feed(self, frame: Frame) -> VadEvent | None:
        loud = frame.rms >= self.threshold
        if not self.speaking:
            if loud:
                self._loud_run += 1
                if self._loud_run >= self.start_frames:
                    self.speaking = True
                    self._quiet_run_ms = 0
                    return VadEvent("speech_start", frame.at_ms)
            else:
                self._loud_run = 0
            return None

        if loud:
            self._quiet_run_ms = 0
            return None
        self._quiet_run_ms += FRAME_MS
        if self._quiet_run_ms >= self.end_silence_ms:
            self.speaking = False
            self._loud_run = 0
            return VadEvent("speech_end", frame.at_ms)
        return None
