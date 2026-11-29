from pathlib import Path
import sys
import unittest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "tools"))
from nwo_mix import mix_matches
from nwo_preferences import Preferences, Tags, preference_weight
from nwo_slack import five_score, mood_score


class SlackTests(unittest.TestCase):
    def test_five_slot_narrow_wrap_and_best_of_multiple_mood_tags(self):
        self.assertEqual(five_score(4, 0, 25), 2)
        self.assertEqual(mood_score((0, 3), 3, 25), 100)
        self.assertEqual(mood_score((0, 3), 2, 25), 2)
        self.assertEqual(mood_score((), 2, 100), 0)

    def test_mix_widens_only_within_the_source_run(self):
        rows = [(0, 0), (0, 4), (0, 3), (1, 2)]
        self.assertEqual(mix_matches(rows, 0)[0][1], 0)
        self.assertEqual(mix_matches(rows, 25)[0][1], 0)  # current tag is within range
        self.assertEqual(mix_matches(rows, 25)[0][2], 2)  # exact exists only in another run
        self.assertEqual(mix_matches(rows, 25)[0][3], 2)  # exact beats nearby
        self.assertEqual(mix_matches(rows, 100)[1][3], 1)  # ties retain source

    def test_mood_range_applies_without_changing_tempo_requirement(self):
        tags = [
            Tags(1, 3, 4, 2, (0,), 0),
            Tags(1, 3, 4, 2, (2,), 0),
            Tags(1, 2, 4, 2, (3,), 0),
        ]
        prefs = Preferences(tags)
        matrix = [(i,) * 5 for i in range(len(tags))]
        self.assertEqual(prefs.select(0, 3, 3, None, matrix), 0)
        self.assertEqual(prefs.select(0, 3, 3, None, matrix, mood_slack=25), 1)
        self.assertEqual(preference_weight(tags[1], 3, 3, mood_slack=25), 101)
