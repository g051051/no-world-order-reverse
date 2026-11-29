from pathlib import Path
import sys
import unittest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "tools"))
from nwo_direction import Direction, advance_cursor
from nwo_transport import theme_skip_cursor


class TransportTests(unittest.TestCase):
    def setUp(self):
        self.themes = (0, 0, 1, 1, 1, 2, 2)

    def landing(self, cursor, step, direction):
        staged = theme_skip_cursor(self.themes, cursor, step, direction)
        return advance_cursor(direction, staged, 0, False)[0] % len(self.themes)

    def test_forward_transport_moves_to_theme_boundaries(self):
        self.assertEqual(self.landing(0, 1, Direction.FORWARD), 2)
        self.assertEqual(self.landing(3, -1, Direction.FORWARD), 2)
        self.assertEqual(self.landing(2, -1, Direction.FORWARD), 0)

    def test_reverse_and_hold_need_different_preroll(self):
        self.assertEqual(self.landing(4, 1, Direction.REVERSE), 6)
        self.assertEqual(self.landing(2, -1, Direction.REVERSE), 1)
        self.assertEqual(self.landing(2, -1, Direction.HOLD), 0)

    def test_identical_theme_is_a_noop(self):
        self.assertIsNone(theme_skip_cursor((1, 1, 1), 0, 1, Direction.FORWARD))
