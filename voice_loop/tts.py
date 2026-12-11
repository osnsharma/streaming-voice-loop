"""A scripted synthesiser that streams words and can be cut off.

Two behaviours matter in a voice loop: the reply arrives as a stream, so the
first word plays long before the last one exists, and a barge-in has to stop it
mid-sentence instead of letting the agent talk over the user.
"""

from __future__ import annotations

from dataclasses import dataclass, field


@dataclass
class ScriptedTts:
    words_per_second: float = 3.0
    _words: list[str] = field(default_factory=list)
    _started_at: int | None = None
    _emitted: int = 0
    _cancelled: bool = False

    def start(self, text: str, at_ms: int) -> None:
        self._words = text.split()
        self._started_at = at_ms
        self._emitted = 0
        self._cancelled = False

    def cancel(self) -> None:
        """Stop speaking. Words already played stay in `spoken`."""
        self._cancelled = True
        self._started_at = None
        self._words = self._words[: self._emitted]

    @property
    def speaking(self) -> bool:
        return self._started_at is not None and self._emitted < len(self._words)

    @property
    def spoken(self) -> str:
        return " ".join(self._words[: self._emitted])

    @property
    def cancelled(self) -> bool:
        return self._cancelled

    def due(self, now_ms: int) -> list[str]:
        """Words that should have been spoken by `now_ms`."""
        if self._started_at is None:
            return []
        elapsed = max(0, now_ms - self._started_at)
        target = min(int(elapsed * self.words_per_second / 1000.0) + 1, len(self._words))
        new = self._words[self._emitted : target]
        self._emitted = target
        if self._emitted >= len(self._words):
            self._started_at = None
        return new
