from pathlib import Path
import sys
from tempfile import TemporaryDirectory
import unittest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'tools'))
from browse_samples import game_files, requested_range


class RangeTests(unittest.TestCase):
    def test_closed_open_and_suffix_ranges(self):
        self.assertEqual(requested_range('bytes=2-5', 10), (2, 5))
        self.assertEqual(requested_range('bytes=3-', 10), (3, 9))
        self.assertEqual(requested_range('bytes=-4', 10), (6, 9))
        self.assertEqual(requested_range('bytes=9-100', 10), (9, 9))

    def test_rejects_empty_reversed_and_out_of_bounds_ranges(self):
        for value in ('bytes=-', 'bytes=-0', 'bytes=5-1', 'bytes=10-', 'bytes=0-1,7-8'):
            with self.subTest(value=value), self.assertRaises(ValueError):
                requested_range(value, 10)

    def test_reference_live_rejects_portable_cursor_and_unknown_parameters(self):
        from browse_samples import Samples
        samples = Samples.__new__(Samples)
        for state in ("state=bad", "state=00&state=01", "at=1", "jump=1&other=2", "jump=hi", "continuous=0", "continuous=1&continuous=1"):
            with self.subTest(state=state), self.assertRaises(ValueError):
                samples.original_live_step(2, None, 2, None, None, 1, state,
                                            slack=0, mood_slack=0, mix_slack=0)


class GameFilesTests(unittest.TestCase):
    def test_media_names_are_case_insensitive(self):
        with TemporaryDirectory() as tmp:
            root = Path(tmp)
            (root / "nwo.dll").touch()
            (root / "Nwo.Snd").touch()
            self.assertEqual({k: p.name for k, p in game_files(root).items()},
                             {"NWO.DLL": "nwo.dll", "NWO.SND": "Nwo.Snd"})

    def test_missing_media_has_a_setup_message(self):
        with TemporaryDirectory() as tmp:
            with self.assertRaisesRegex(ValueError, "Missing NWO.DLL, NWO.SND"):
                game_files(Path(tmp))
