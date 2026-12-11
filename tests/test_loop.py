import unittest

from voice_loop.agent import ScriptedAgent
from voice_loop.audio import scripted_frames
from voice_loop.loop import VoiceLoop


def run(script, think_ms=350):
    loop = VoiceLoop(agent=ScriptedAgent(think_ms=think_ms))
    return loop.run(scripted_frames(script))


class SimpleTurnTest(unittest.TestCase):
    def test_one_question_one_answer(self):
        result = run([(400, ""), (1400, "what is the weather like today"), (1200, ""), (2000, "")])
        self.assertEqual(len(result.turns), 1)
        turn = result.turns[0]
        self.assertEqual(turn.transcript, "what is the weather like today")
        self.assertIn("twenty degrees", turn.reply)
        self.assertFalse(turn.interrupted)
        self.assertGreaterEqual(turn.latency_to_first_word_ms, 1000)
        self.assertLess(turn.latency_to_first_word_ms, 1200)

    def test_reply_is_played_word_by_word(self):
        result = run([(400, ""), (1400, "what is the weather like today"), (1200, ""), (5000, "")])
        turn = result.turns[0]
        self.assertIsNotNone(turn.last_word_ms)
        self.assertGreater(turn.last_word_ms, turn.first_word_ms)
        self.assertEqual(turn.spoken, turn.reply)

    def test_noise_never_becomes_a_turn(self):
        result = run([(400, ""), (20, "hmm"), (600, ""), (20, "hmm"), (1200, "")])
        self.assertEqual(result.turns, [])
        self.assertEqual(result.interruptions, 0)


class BargeInTest(unittest.TestCase):
    def test_user_takes_the_floor_mid_reply(self):
        result = run(
            [
                (400, ""),
                (1200, "tell me about my refund please"),
                (900, ""),
                (2600, ""),
                (1200, "actually just remind me tonight"),
                (1200, ""),
                (2000, ""),
            ]
        )
        self.assertEqual(len(result.turns), 2)
        first, second = result.turns
        self.assertTrue(first.interrupted)
        self.assertEqual(result.interruptions, 1)
        self.assertTrue(first.spoken)
        self.assertNotEqual(first.spoken, first.reply)
        self.assertTrue(first.reply.startswith(first.spoken))
        self.assertTrue(second.transcript.startswith("actually just remind me tonight"))
        self.assertIn("remind you", second.reply)
        kinds = [event.kind for event in result.events]
        self.assertIn("barge_in", kinds)

    def test_backchannel_does_not_interrupt(self):
        result = run([(400, ""), (1400, "what is the weather like today"), (1500, ""), (300, "mm hmm"), (6000, "")])
        self.assertEqual(len(result.turns), 1)
        self.assertFalse(result.turns[0].interrupted)
        self.assertEqual(result.turns[0].spoken, result.turns[0].reply)
        kinds = [event.kind for event in result.events]
        self.assertIn("backchannel", kinds)
        self.assertNotIn("barge_in", kinds)


class TurnHoldingTest(unittest.TestCase):
    def test_trailing_filler_holds_the_turn_across_a_pause(self):
        result = run(
            [
                (400, ""),
                (600, "remind me to call the dentist and"),
                (500, ""),
                (700, "book a table for two"),
                (1200, ""),
                (2200, ""),
            ]
        )
        self.assertEqual(len(result.turns), 1)
        self.assertEqual(
            result.turns[0].transcript,
            "remind me to call the dentist and book a table for two",
        )

    def test_two_clean_turns_in_a_row(self):
        result = run(
            [
                (300, ""),
                (900, "hello there."),
                (1400, ""),
                (4000, ""),
                (900, "what is the weather like?"),
                (1400, ""),
                (2000, ""),
            ]
        )
        self.assertEqual(len(result.turns), 2)
        self.assertEqual([turn.index for turn in result.turns], [0, 1])
        self.assertFalse(any(turn.interrupted for turn in result.turns))


class ReportingTest(unittest.TestCase):
    def test_summary_counts_turns_and_interruptions(self):
        result = run([(400, ""), (1400, "what is the weather like today"), (1200, ""), (2000, "")])
        summary = result.summary()
        self.assertEqual(summary["turns"], 1)
        self.assertEqual(summary["interruptions"], 0)
        self.assertGreater(summary["frames"], 0)
        self.assertGreater(summary["first_word_p50_ms"], 0)

    def test_timeline_renders_events(self):
        result = run([(400, ""), (1400, "hello there."), (1400, ""), (2000, "")])
        timeline = result.timeline()
        self.assertIn("speech_start", timeline)
        self.assertIn("turn_complete", timeline)


if __name__ == "__main__":
    unittest.main()
