import unittest

from voice_loop.audio import FRAME_MS, SILENCE_RMS, SPEECH_RMS, scripted_frames


class ScriptedFramesTest(unittest.TestCase):
    def test_frames_advance_on_a_fixed_clock(self):
        frames = scripted_frames([(100, "hello world")])
        self.assertEqual(len(frames), 5)
        self.assertEqual([f.at_ms for f in frames], [0, 20, 40, 60, 80])
        self.assertEqual([f.seq for f in frames], [0, 1, 2, 3, 4])
        self.assertEqual(FRAME_MS, 20)

    def test_words_are_spread_over_the_segment_in_order(self):
        frames = scripted_frames([(200, "one two three four")])
        spoken = [f.text for f in frames if f.text]
        self.assertEqual(spoken, ["one", "two", "three", "four"])

    def test_speech_and_silence_carry_different_energy(self):
        frames = scripted_frames([(40, "hi"), (40, "")])
        self.assertEqual(frames[0].rms, SPEECH_RMS)
        self.assertEqual(frames[-1].rms, SILENCE_RMS)
        self.assertTrue(frames[0].is_speech)
        self.assertFalse(frames[-1].is_speech)

    def test_start_offset_moves_the_clock(self):
        frames = scripted_frames([(40, "")], start_ms=1000)
        self.assertEqual(frames[0].at_ms, 1000)

    def test_zero_duration_is_rejected(self):
        with self.assertRaises(ValueError):
            scripted_frames([(0, "hi")])


if __name__ == "__main__":
    unittest.main()
