from pathlib import Path
import sys
import unittest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "tools"))
from nwo_direction import Direction, program_positions
from nwo_live import next_cursor


class LiveCursorTests(unittest.TestCase):
    def test_unchanged_settings_walk_same_positions_as_fixed_player(self):
        for direction in Direction:
            if direction == Direction.HOLD:
                continue
            with self.subTest(direction=direction):
                state = next_cursor(356, direction)
                positions = []
                while state is not None:
                    positions.append(state[0])
                    state = next_cursor(356, direction, *state)
                self.assertEqual(tuple(positions), program_positions(356, direction))

    def test_switching_direction_uses_the_current_position_and_fraction(self):
        self.assertEqual(next_cursor(356, Direction.HOLD, 7, 230), (7, 230))
        self.assertEqual(next_cursor(356, Direction.REVERSE, 7, 230), (6, 230))
        self.assertEqual(next_cursor(356, Direction.FAST, 7, 230), (9, 89))
        self.assertIsNone(next_cursor(356, Direction.REVERSE, 0, 230))
