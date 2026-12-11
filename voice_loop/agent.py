"""The response side of the loop: a deterministic stand-in for a language model."""

from __future__ import annotations

from dataclasses import dataclass


@dataclass
class ScriptedAgent:
    """Answers by keyword so the loop is testable and needs no API key."""

    think_ms: int = 350

    def respond(self, text: str) -> str:
        lowered = text.lower().strip()
        if not lowered:
            return "I didn't catch that."
        if lowered.split()[0] in {"hi", "hello", "hey"}:
            return "Hey. What can I do for you?"
        if "refund" in lowered:
            return "I can start a refund, but I need the order number before I do anything."
        if "weather" in lowered:
            return "It is clear and about twenty degrees where you are, with no rain expected today."
        if "remind" in lowered:
            return "Done. I will remind you about that this evening."
        if lowered.endswith("?"):
            return "Here is the short version: it is set up and working the way you asked."
        return "Got it. I have noted that down."
