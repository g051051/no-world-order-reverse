from pathlib import Path
from types import SimpleNamespace
import sys
import unittest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "tools"))
from browse_samples import Samples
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

    def test_live_step_uses_history_and_rejects_invalid_cursor(self):
        player = Samples.__new__(Samples)
        player.programs = [SimpleNamespace(sample_ids=(0, 1, 2))]
        player.tables = {"normal": [None] * 3}
        player.mix_ranges = {0: None}

        def select(source, tempo, mood, mix, matches, form, history, weighted, slack, mood_slack, mix_slack):
            self.assertEqual((source, history, tempo, mood, mix, form), (2, (0, 1), 2, 1, 0, 2))
            return 1

        tag = SimpleNamespace(matches=lambda tempo, mood, slack=0, mood_slack=0: False)
        player.preferences = SimpleNamespace(select=select, tags=[tag] * 3)
        self.assertEqual(player.live_step(0, 0, Direction.FORWARD, 2, 1, 2,
                                         "at=1&fraction=0&history=0%2C1"),
                         {"position": 2, "fraction": 0, "sample": 1, "cursor": 2, "program": 0, "match": "scripted", "mixRange": False})
        for query in ("at=3", "fraction=256", "history=9", "at=1&at=2", "unknown=0"):
            with self.subTest(query=query), self.assertRaises(ValueError):
                player.live_step(0, 0, Direction.FORWARD, 2, 1, 2, query)

    def test_program_switch_uses_unwrapped_position_with_new_script_length(self):
        player = Samples.__new__(Samples)
        player.programs = [SimpleNamespace(sample_ids=(0, 1, 2, 3)),
                           SimpleNamespace(sample_ids=(4, 5, 6))]
        player.tables = {"normal": [None] * 7}
        player.mix_ranges = {0: None}
        tags = [SimpleNamespace(matches=lambda *args: True)] * 7
        player.preferences = SimpleNamespace(tags=tags, select=lambda sample, *args: sample)
        # Raw position 7 resolves to source position 3, then advances to 8 in the new script.
        step = player.live_step(1, None, Direction.FORWARD, None, None, 1,
                                "at=3&from=0&cursor=7&fraction=230&history=3")
        self.assertEqual((step["cursor"], step["position"], step["sample"], step["fraction"], step["program"]),
                         (8, 2, 6, 230, 1))
        # No wrap on a subsequent exact step when the producer was not changed.
        self.assertIsNone(player.live_step(1, None, Direction.FORWARD, None, None, 1,
                                          "at=2&from=1&cursor=8&fraction=230&history=3,6"))
        with self.assertRaises(ValueError):
            player.live_step(1, None, Direction.FORWARD, None, None, 1,
                             "at=2&from=0&cursor=7&history=3")
