import unittest

from voice_loop.tts import ScriptedTts


class ScriptedTtsTest(unittest.TestCase):
    def test_words_stream_on_the_clock(self):
        tts = ScriptedTts(words_per_second=3.0)
        tts.start("one two three", 0)
        self.assertEqual(tts.due(0), ["one"])
        self.assertEqual(tts.due(340), ["two"])
        self.assertTrue(tts.speaking)
        self.assertEqual(tts.due(1000), ["three"])
        self.assertFalse(tts.speaking)
        self.assertEqual(tts.spoken, "one two three")

    def test_nothing_is_due_before_start(self):
        tts = ScriptedTts()
        self.assertEqual(tts.due(500), [])
        self.assertFalse(tts.speaking)

    def test_cancel_keeps_what_was_already_played(self):
        tts = ScriptedTts(words_per_second=3.0)
        tts.start("one two three four five", 0)
        tts.due(340)
        tts.cancel()
        self.assertTrue(tts.cancelled)
        self.assertFalse(tts.speaking)
        self.assertEqual(tts.spoken, "one two")
        self.assertEqual(tts.due(5000), [])

    def test_restart_clears_the_previous_reply(self):
        tts = ScriptedTts(words_per_second=3.0)
        tts.start("old reply", 0)
        tts.due(1000)
        tts.start("new reply", 2000)
        self.assertEqual(tts.spoken, "")
        self.assertFalse(tts.cancelled)
        self.assertEqual(tts.due(2000), ["new"])


if __name__ == "__main__":
    unittest.main()
