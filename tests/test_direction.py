from pathlib import Path
import sys
import unittest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "tools"))
from nwo_direction import Direction, advance_cursor, program_positions


class DirectionTests(unittest.TestCase):
    def test_forward_reverse_and_hold(self):
        self.assertEqual(program_positions(4, Direction.FORWARD), (0, 1, 2, 3))
        self.assertEqual(program_positions(4, Direction.REVERSE), (3, 2, 1, 0))
        self.assertEqual(program_positions(4, Direction.HOLD), (0,))

    def test_fast_preserves_fraction_across_steps(self):
        self.assertEqual(program_positions(13, Direction.FAST), (0, 1, 3, 4, 6, 7, 9, 10, 12))
        self.assertEqual(advance_cursor(Direction.FAST, 1, 230, False), (3, 89))

    def test_very_fast_uses_startup_offset_and_wraps_no_audio(self):
        self.assertEqual(program_positions(121, Direction.VERY_FAST), (45, 91))
        self.assertEqual(program_positions(45, Direction.VERY_FAST), ())
        self.assertEqual(program_positions(356, Direction.VERY_FAST)[-1], 321)
        self.assertEqual(advance_cursor(Direction.VERY_FAST, 459, 250, False), (506, 19))
