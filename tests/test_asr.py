import unittest

from voice_loop.asr import ScriptedAsr
from voice_loop.audio import Frame


def speech(seq, at_ms, text):
    return Frame(seq=seq, at_ms=at_ms, rms=0.6, text=text)


class ScriptedAsrTest(unittest.TestCase):
    def test_partials_accumulate(self):
        asr = ScriptedAsr()
        first = asr.feed(speech(0, 0, "book"))
        second = asr.feed(speech(1, 20, "a"))
        self.assertEqual(first.kind, "partial")
        self.assertEqual(first.text, "book")
        self.assertEqual(second.text, "book a")
        self.assertEqual(asr.partial, "book a")

    def test_silence_produces_nothing(self):
        asr = ScriptedAsr()
        self.assertIsNone(asr.feed(Frame(seq=0, at_ms=0, rms=0.01)))

    def test_final_closes_the_utterance(self):
        asr = ScriptedAsr()
        asr.feed(speech(0, 0, "hello"))
        asr.feed(speech(1, 20, "there"))
        final = asr.final(500)
        self.assertEqual(final.kind, "final")
        self.assertEqual(final.text, "hello there")
        self.assertEqual(final.at_ms, 500)
        self.assertEqual(asr.partial, "")

    def test_reset_throws_away_without_a_final(self):
        asr = ScriptedAsr()
        asr.feed(speech(0, 0, "mm"))
        asr.reset()
        self.assertEqual(asr.partial, "")
        self.assertEqual(asr.final(100).text, "")


if __name__ == "__main__":
    unittest.main()
