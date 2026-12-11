"""Command line entry point: run a scripted conversation and print the timeline."""

from __future__ import annotations

import argparse
import json

from voice_loop.audio import scripted_frames
from voice_loop.loop import VoiceLoop
from voice_loop.turns import DEFAULT_TURN_CONFIG

SCENARIOS: dict[str, list[tuple[int, str]]] = {
    # one clean turn: ask, wait, hear the whole answer
    "simple": [
        (400, ""),
        (1400, "what is the weather like today"),
        (1200, ""),
        (2000, ""),
    ],
    # the user cuts in while the agent is still talking
    "barge-in": [
        (400, ""),
        (1200, "tell me about my refund please"),
        (900, ""),
        (2600, ""),
        (1200, "actually just remind me tonight"),
        (1200, ""),
        (2000, ""),
    ],
    # "mm-hmm" is a backchannel, not a bid for the floor
    "backchannel": [
        (400, ""),
        (1400, "what is the weather like today"),
        (1500, ""),
        (300, "mm hmm"),
        (6000, ""),
    ],
    # room noise that never becomes a turn
    "noise": [
        (400, ""),
        (20, "hmm"),
        (600, ""),
        (20, "hmm"),
        (1200, ""),
    ],
    # a trailing filler holds the turn open across a pause
    "hangover": [
        (400, ""),
        (600, "remind me to call the dentist and"),
        (500, ""),
        (700, "book a table for two"),
        (1200, ""),
        (2200, ""),
    ],
}


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(prog="voice_loop", description="A streaming voice agent loop on a simulated clock.")
    parser.add_argument("--scenario", default="barge-in", choices=sorted(SCENARIOS), help="scripted conversation to run")
    parser.add_argument("--json", action="store_true", help="print the result as JSON")
    parser.add_argument("--timeline", action="store_true", help="print the event timeline")
    parser.add_argument("--words-per-second", type=float, default=3.0, help="synthesis rate")
    parser.add_argument("--think-ms", type=int, default=350, help="simulated model latency")
    return parser


def main(argv: list[str] | None = None) -> int:
    args = build_parser().parse_args(argv)
    frames = scripted_frames(SCENARIOS[args.scenario])
    loop = VoiceLoop(config=DEFAULT_TURN_CONFIG)
    loop.agent.think_ms = args.think_ms
    loop.tts.words_per_second = args.words_per_second
    result = loop.run(frames)

    if args.json:
        print(
            json.dumps(
                {
                    "scenario": args.scenario,
                    "summary": result.summary(),
                    "turns": [
                        {
                            "index": turn.index,
                            "transcript": turn.transcript,
                            "reply": turn.reply,
                            "spoken": turn.spoken,
                            "interrupted": turn.interrupted,
                            "latency_to_first_word_ms": turn.latency_to_first_word_ms,
                            "total_ms": turn.total_ms,
                        }
                        for turn in result.turns
                    ],
                    "events": [{"at_ms": e.at_ms, "kind": e.kind, "detail": e.detail} for e in result.events],
                },
                indent=2,
            )
        )
        return 0

    print(f"scenario: {args.scenario}")
    for turn in result.turns:
        print(f"\nturn {turn.index}")
        print(f"  user:  {turn.transcript}")
        print(f"  agent: {turn.reply}")
        if turn.interrupted:
            print(f"  heard: {turn.spoken}  [cut off by the user]")
        print(f"  first word after {turn.latency_to_first_word_ms} ms, reply finished after {turn.total_ms} ms")
    summary = result.summary()
    print(
        f"\n{summary['turns']} turn(s), {summary['interruptions']} interruption(s), "
        f"p50 first word {summary['first_word_p50_ms']} ms"
    )
    if args.timeline:
        print("\ntimeline\n" + result.timeline())
    return 0
