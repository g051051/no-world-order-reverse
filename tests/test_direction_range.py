from pathlib import Path
import sys
import unittest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "tools"))
from nwo_direction import Direction, advance_value, draw_direction
from nwo_live import ranged_cursor


class DirectionRangeTests(unittest.TestCase):
    def test_range_is_repeatable_and_exact_does_not_consume_random_state(self):
        self.assertEqual(draw_direction(Direction.FORWARD, 0, 1), (50, 1))
        self.assertEqual(draw_direction(Direction.FORWARD, 100, 1), (76, 16807))
        self.assertEqual(draw_direction(Direction.FORWARD, 100, 16807), (73, 282475249))
        self.assertEqual(draw_direction(Direction.FORWARD, 100, 282475249), (18, 1622650073))

    def test_numeric_movement_preserves_fraction_and_normal_startup(self):
        self.assertEqual(advance_value(18, 0, 0, False), (6, 230))
        self.assertEqual(advance_value(50, 0, 100, True), (0, 100))

    def test_range_wraps_both_ends_and_retains_seed(self):
        self.assertEqual(ranged_cursor(10, Direction.FORWARD, 100, 9, 0, 984943658),
                         (0, 217, 1144108930, 1))
        self.assertEqual(ranged_cursor(10, Direction.REVERSE, 100, 0, 0, 1622650073),
                         (9, 0, 984943658, 4))
