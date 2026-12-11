# streaming-voice-loop

A voice agent loop on a simulated clock: 20 ms frames in, partial transcripts,
turn-end decisions, replies that stream word by word, and a barge-in that
actually stops the agent mid-sentence instead of talking over the user.

```bash
python3 -m voice_loop --scenario barge-in
```

No dependencies, no API key, no microphone. Python 3.10 or newer.

## Why the audio is simulated

The parts of a voice loop that break in production are all timing: how much
silence ends a turn, what a pause in the middle of a sentence does, what happens
when the user starts talking over the reply. Those are hard to reproduce with a
microphone and easy to get wrong.

Here the source, the recogniser and the synthesiser are scripted, so the whole
loop runs on a frame clock in a few milliseconds and every latency number is
reproducible. The state machine is the real thing; the audio is the stand-in. A
real deployment swaps three objects and keeps the loop.

## What it implements

- **Frame clock.** 20 ms frames with a timestamp, an energy level, and whatever
  the recogniser heard in them.
- **Energy VAD with two guards.** Two consecutive loud frames before speech
  opens, so a door slam does not start a turn, and a 300 ms hangover before it
  closes, so a breath mid-sentence does not end one.
- **Streaming recognition.** Partials that grow as audio arrives, and a final
  when the speech ends.
- **A turn-end policy separate from the VAD.** The VAD says "speech stopped"; the
  policy says "they finished a thought". Silence past 700 ms ends a turn, a
  terminal punctuation mark drops that to 300 ms, and a trailing filler ("and",
  "the", "to") holds the turn open until a 1600 ms cap.
- **Backchannels do not take the floor.** "mm-hmm" while the agent is talking is
  dropped rather than becoming a turn.
- **Barge-in.** Real speech during a reply cancels synthesis, keeps the words
  already played, marks the turn interrupted, and turns what the user is saying
  into the next turn instead of losing it.
- **Latency accounting.** Time to first word and total reply time per turn, with
  a p50 and max in the summary.

## Scenarios

| Scenario | What it shows |
| --- | --- |
| `simple` | one question, one answer, latency numbers |
| `barge-in` | the user cuts in mid-reply, the reply is truncated, the new request becomes turn two |
| `backchannel` | "mm hmm" during a reply is ignored and the agent finishes |
| `noise` | two isolated loud frames never become a turn |
| `hangover` | "…call the dentist and" + a pause + "book a table for two" is one turn |

```bash
python3 -m voice_loop --scenario barge-in            # readable summary
python3 -m voice_loop --scenario barge-in --timeline  # every state transition
python3 -m voice_loop --scenario noise --json         # machine-readable result
python3 -m voice_loop --think-ms 800 --words-per-second 2.5   # slower model, slower voice
```

The barge-in scenario:

```
turn 0
  user:  tell me about my refund please
  agent: I can start a refund, but I need the order number before I do anything.
  heard: I can start a refund, but I  [cut off by the user]
  first word after 1080 ms, reply finished after 3060 ms

turn 1
  user:  actually just remind me tonight
  agent: Done. I will remind you about that this evening.
  first word after 1080 ms, reply finished after 2720 ms

2 turn(s), 1 interruption(s), p50 first word 1080 ms
```

## Tests

```bash
python3 -m unittest discover -s tests -t .
```

35 tests covering the frame source, the VAD's start and hangover behaviour, the
recogniser's partials and finals, every turn-end rule, synthesiser streaming and
cancellation, and the loop end to end: a clean turn, a barge-in, a backchannel, a
held turn, two turns in a row, and noise that never becomes a turn.

## Layout

```
voice_loop/
  audio.py    frames and the scripted source
  vad.py      energy VAD with start confirmation and hangover
  asr.py      scripted streaming recogniser
  turns.py    the turn-end policy and backchannel list
  tts.py      scripted synthesiser with cancellation
  agent.py    deterministic stand-in for the language model
  loop.py     the state machine that ties them together
  cli.py      scenarios, summaries, timeline and JSON output
tests/        unittest suite
```

## Design notes

**Barge-in waits for a word, not for energy.** Energy alone cannot tell "mm-hmm"
from "no, wait". The loop notices that speech started, then decides on the first
partial transcript: a backchannel is dropped, anything else takes the floor. That
costs one or two frames of overlap and avoids the common failure where the agent
stops every time the user breathes.

**The interrupted reply is kept, not discarded.** A truncated reply is a fact
about the conversation, so the turn records what was actually played. Anything
downstream that logs or evaluates the conversation needs that, not the text the
agent meant to say.

**Latency is measured from the end of speech.** Time to first word is the number
a user feels: trailing silence plus model latency plus synthesis start-up. In the
defaults that is 700 ms of silence and 350 ms of thinking, which is why every
scenario reports about 1080 ms.

**The clock is the only thing that is fake.** `VoiceLoop.run` takes a list of
frames and never reads a wall clock, so the same input always produces the same
timeline. That is what makes the timing tests stable.

## Extending to real audio

- **Recognition:** replace `ScriptedAsr` with a client that implements
  `feed(frame)` and returns partial and final events.
- **Synthesis:** replace `ScriptedTts` with an engine that implements `start`,
  `due(now_ms)`, `cancel`, `speaking` and `spoken`.
- **Clock:** read frames from the device instead of a list. The state machine in
  `loop.py` does not change.

## Limitations

- Energy VAD, not a neural one. A noisy room needs echo cancellation and a better
  VAD before this is usable with a speaker and a microphone in the same room.
- No acoustic echo cancellation, so a real loop must not treat its own output as
  user speech. Here there is no audio path, so the problem does not arise.
- The agent is a keyword responder, not a language model. It exists to make the
  loop testable without an API key.
