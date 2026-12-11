"""When is the user done speaking?

The rules, in the order they apply:

- silence shorter than `end_silence_ms` is never the end of a turn
- a terminal punctuation mark drops the threshold to `punctuation_silence_ms`
- a trailing filler or conjunction ("and", "the", "to") holds the turn open,
  because the recogniser's partial is grammatically incomplete, until
  `hangover_cap_ms` of silence
"""

from __future__ import annotations

import re
from dataclasses import dataclass

_TERMINAL = re.compile(r"[.?!]\s*$")


@dataclass(frozen=True)
class TurnConfig:
    end_silence_ms: int = 700
    punctuation_silence_ms: int = 300
    hangover_cap_ms: int = 1600
    trailing_fillers: frozenset[str] = frozenset(
        {"and", "but", "or", "so", "because", "the", "a", "an", "to", "of", "for", "with", "um", "uh"}
    )
    backchannels: frozenset[str] = frozenset(
        {"mm", "hmm", "mhm", "yeah", "yep", "ok", "okay", "right", "sure", "uh", "huh", "ah", "oh"}
    )


DEFAULT_TURN_CONFIG = TurnConfig()


def is_end_of_turn(text: str, silence_ms: int, config: TurnConfig = DEFAULT_TURN_CONFIG) -> bool:
    transcript = text.strip()
    if not transcript:
        return False
    if silence_ms >= config.hangover_cap_ms:
        return True
    if _TERMINAL.search(transcript):
        return silence_ms >= config.punctuation_silence_ms
    words = re.findall(r"[a-z']+", transcript.lower())
    if words and words[-1] in config.trailing_fillers:
        return False
    return silence_ms >= config.end_silence_ms


def is_backchannel(text: str, config: TurnConfig = DEFAULT_TURN_CONFIG) -> bool:
    words = re.findall(r"[a-z']+", text.lower())
    return bool(words) and len(words) <= 2 and all(word in config.backchannels for word in words)
