"""The loop itself: frames in, speech out, barge-in honoured.

One thread, one clock. Every frame goes to the recogniser and the VAD; the loop's
state decides what to do with what they report. The interesting part is what
happens when the user starts talking while the agent is mid-sentence: the reply
is cut off, the words already played are kept, and the new utterance becomes the
next turn instead of being lost.
"""

from __future__ import annotations

from dataclasses import dataclass, field

from voice_loop.agent import ScriptedAgent
from voice_loop.asr import ScriptedAsr
from voice_loop.audio import Frame
from voice_loop.tts import ScriptedTts
from voice_loop.turns import DEFAULT_TURN_CONFIG, TurnConfig, is_backchannel, is_end_of_turn
from voice_loop.vad import EnergyVad

LISTENING = "listening"
THINKING = "thinking"
SPEAKING = "speaking"


@dataclass(frozen=True)
class Event:
    at_ms: int
    kind: str
    detail: str = ""


@dataclass
class Turn:
    index: int
    transcript: str
    speech_start_ms: int
    speech_end_ms: int
    reply: str = ""
    spoken: str = ""
    reply_start_ms: int | None = None
    first_word_ms: int | None = None
    last_word_ms: int | None = None
    interrupted: bool = False

    @property
    def latency_to_first_word_ms(self) -> int | None:
        if self.first_word_ms is None:
            return None
        return self.first_word_ms - self.speech_end_ms

    @property
    def total_ms(self) -> int | None:
        if self.last_word_ms is None:
            return None
        return self.last_word_ms - self.speech_end_ms


@dataclass
class LoopResult:
    events: list[Event] = field(default_factory=list)
    turns: list[Turn] = field(default_factory=list)
    frame_count: int = 0

    @property
    def interruptions(self) -> int:
        return sum(1 for turn in self.turns if turn.interrupted)

    def latencies(self) -> list[int]:
        return [t.latency_to_first_word_ms for t in self.turns if t.latency_to_first_word_ms is not None]

    def summary(self) -> dict[str, float | int]:
        values = sorted(self.latencies())
        return {
            "turns": len(self.turns),
            "interruptions": self.interruptions,
            "frames": self.frame_count,
            "first_word_p50_ms": values[len(values) // 2] if values else 0,
            "first_word_max_ms": values[-1] if values else 0,
        }

    def timeline(self) -> str:
        lines = []
        for event in self.events:
            suffix = f" {event.detail}" if event.detail else ""
            lines.append(f"{event.at_ms:>6} ms  {event.kind}{suffix}")
        return "\n".join(lines)


class VoiceLoop:
    def __init__(
        self,
        agent: ScriptedAgent | None = None,
        vad: EnergyVad | None = None,
        asr: ScriptedAsr | None = None,
        tts: ScriptedTts | None = None,
        config: TurnConfig = DEFAULT_TURN_CONFIG,
    ) -> None:
        self.agent = agent or ScriptedAgent()
        self.vad = vad or EnergyVad()
        self.asr = asr or ScriptedAsr()
        self.tts = tts or ScriptedTts()
        self.config = config

    def run(self, frames: list[Frame]) -> LoopResult:
        result = LoopResult()
        state = LISTENING
        parts: list[str] = []
        utterance_start: int | None = None
        speech_end_ms: int | None = None
        reply_ready_at: int | None = None
        barge_pending = False
        turn: Turn | None = None

        for frame in frames:
            result.frame_count += 1
            self.asr.feed(frame)
            vad_event = self.vad.feed(frame)

            if vad_event is not None and vad_event.kind == "speech_start":
                result.events.append(Event(frame.at_ms, "speech_start"))
                if utterance_start is None:
                    utterance_start = frame.at_ms
                if state == SPEAKING:
                    barge_pending = True
                elif state == THINKING:
                    state = LISTENING
                    reply_ready_at = None
                    result.events.append(Event(frame.at_ms, "reply_cancelled", "user still speaking"))

            elif vad_event is not None and vad_event.kind == "speech_end":
                result.events.append(Event(frame.at_ms, "speech_end"))
                final = self.asr.final(frame.at_ms)
                if state == LISTENING:
                    if final.text:
                        parts.append(final.text)
                    speech_end_ms = frame.at_ms
                # Speech that never took the floor, such as a backchannel while
                # the agent is talking, is dropped here rather than starting a turn.

            if state == LISTENING and speech_end_ms is not None:
                silence_ms = frame.at_ms - speech_end_ms
                transcript = " ".join(parts).strip()
                if is_end_of_turn(transcript, silence_ms, self.config):
                    result.events.append(Event(frame.at_ms, "turn_complete", transcript))
                    turn = Turn(
                        index=len(result.turns),
                        transcript=transcript,
                        speech_start_ms=utterance_start if utterance_start is not None else frame.at_ms,
                        speech_end_ms=speech_end_ms,
                    )
                    result.turns.append(turn)
                    state = THINKING
                    reply_ready_at = frame.at_ms + self.agent.think_ms
                    parts = []
                    utterance_start = None
                    speech_end_ms = None

            elif state == THINKING and reply_ready_at is not None and frame.at_ms >= reply_ready_at:
                assert turn is not None
                turn.reply = self.agent.respond(turn.transcript)
                turn.reply_start_ms = reply_ready_at
                self.tts.start(turn.reply, reply_ready_at)
                result.events.append(Event(reply_ready_at, "reply_start", turn.reply))
                state = SPEAKING

            elif state == SPEAKING:
                if barge_pending:
                    partial = self.asr.partial
                    if partial:
                        if is_backchannel(partial, self.config):
                            barge_pending = False
                            self.asr.reset()
                            result.events.append(Event(frame.at_ms, "backchannel", partial))
                        else:
                            assert turn is not None
                            self.tts.cancel()
                            turn.interrupted = True
                            turn.spoken = self.tts.spoken
                            result.events.append(Event(frame.at_ms, "barge_in", partial))
                            barge_pending = False
                            state = LISTENING
                            utterance_start = frame.at_ms
                            parts = []
                            speech_end_ms = None
                            continue
                if state == SPEAKING:
                    words = self.tts.due(frame.at_ms)
                    if words:
                        assert turn is not None
                        if turn.first_word_ms is None:
                            turn.first_word_ms = frame.at_ms
                            result.events.append(Event(frame.at_ms, "first_word", " ".join(words)))
                        turn.last_word_ms = frame.at_ms
                    if not self.tts.speaking and not barge_pending:
                        assert turn is not None
                        turn.spoken = self.tts.spoken
                        result.events.append(Event(frame.at_ms, "reply_done"))
                        state = LISTENING
                        utterance_start = None
                        parts = []
                        speech_end_ms = None
                        turn = None

        if turn is not None and state == SPEAKING:
            turn.spoken = self.tts.spoken
        return result
