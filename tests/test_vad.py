import unittest

from voice_loop.audio import SILENCE_RMS, SPEECH_RMS, Frame
from voice_loop.vad import EnergyVad


def frames(pattern):
    return [Frame(seq=i, at_ms=i * 20, rms=SPEECH_RMS if loud else SILENCE_RMS) for i, loud in enumerate(pattern)]


class EnergyVadTest(unittest.TestCase):
    def test_one_loud_frame_does_not_open_speech(self):
        vad = EnergyVad(start_frames=2)
        self.assertIsNone(vad.feed(frames([1])[0]))
        self.assertFalse(vad.speaking)

    def test_confirmed_loud_frames_open_speech(self):
        vad = EnergyVad(start_frames=2)
        events = [vad.feed(f) for f in frames([1, 1])]
        self.assertEqual(events[0], None)
        self.assertEqual(events[1].kind, "speech_start")
        self.assertTrue(vad.speaking)

    def test_hangover_keeps_speech_open_through_a_pause(self):
        vad = EnergyVad(start_frames=2, end_silence_ms=300)
        [vad.feed(f) for f in frames([1, 1])]
        pause = [vad.feed(f) for f in frames([0] * 10)]
        self.assertTrue(all(event is None for event in pause))
        self.assertTrue(vad.speaking)

    def test_speech_closes_after_the_hangover(self):
        vad = EnergyVad(start_frames=2, end_silence_ms=300)
        [vad.feed(f) for f in frames([1, 1])]
        events = [vad.feed(f) for f in frames([0] * 15)]
        closed = [e for e in events if e is not None]
        self.assertEqual(len(closed), 1)
        self.assertEqual(closed[0].kind, "speech_end")
        self.assertFalse(vad.speaking)

    def test_rejects_nonsense_configuration(self):
        with self.assertRaises(ValueError):
            EnergyVad(start_frames=0)
        with self.assertRaises(ValueError):
            EnergyVad(end_silence_ms=-1)


if __name__ == "__main__":
    unittest.main()
