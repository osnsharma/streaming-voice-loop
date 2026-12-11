"""A scripted streaming recogniser.

Real ASR revises a partial transcript as more audio arrives, then emits a final
when the speech stops. This one does the same on the frame clock: the partial is
everything heard so far in the utterance, the final closes it.
"""

from __future__ import annotations

from dataclasses import dataclass

from voice_loop.audio import Frame


@dataclass(frozen=True)
class AsrEvent:
    kind: str  # "partial" or "final"
    text: str
    at_ms: int


class ScriptedAsr:
    def __init__(self) -> None:
        self._words: list[str] = []

    @property
    def partial(self) -> str:
        return " ".join(self._words)

    def feed(self, frame: Frame) -> AsrEvent | None:
        if not frame.text:
            return None
        self._words.append(frame.text)
        return AsrEvent("partial", self.partial, frame.at_ms)

    def final(self, at_ms: int) -> AsrEvent:
        text = self.partial
        self._words = []
        return AsrEvent("final", text, at_ms)

    def reset(self) -> None:
        """Throw away what was heard, without emitting a final."""
        self._words = []
