import unittest

from voice_loop.turns import TurnConfig, is_backchannel, is_end_of_turn


class EndOfTurnTest(unittest.TestCase):
    def test_short_silence_is_never_the_end(self):
        self.assertFalse(is_end_of_turn("book a table for two", 300))

    def test_silence_past_the_threshold_ends_the_turn(self):
        self.assertTrue(is_end_of_turn("book a table for two", 700))

    def test_terminal_punctuation_lowers_the_threshold(self):
        self.assertTrue(is_end_of_turn("book a table for two.", 300))
        self.assertFalse(is_end_of_turn("book a table for two.", 100))

    def test_trailing_filler_holds_the_turn_open(self):
        self.assertFalse(is_end_of_turn("remind me to call the dentist and", 900))

    def test_hangover_cap_eventually_ends_it(self):
        config = TurnConfig()
        self.assertTrue(is_end_of_turn("remind me to call the dentist and", config.hangover_cap_ms))

    def test_empty_transcript_is_not_a_turn(self):
        self.assertFalse(is_end_of_turn("   ", 5000))


class BackchannelTest(unittest.TestCase):
    def test_short_acks_are_backchannels(self):
        for text in ("mm", "hmm", "mm hmm", "yeah", "ok", "right"):
            self.assertTrue(is_backchannel(text), text)

    def test_real_speech_is_not(self):
        for text in ("actually just remind me tonight", "no", "wait what about the refund"):
            self.assertFalse(is_backchannel(text), text)


if __name__ == "__main__":
    unittest.main()
