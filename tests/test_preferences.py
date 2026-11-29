from pathlib import Path
import sys
import unittest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "tools"))
from nwo_preferences import Preferences, Tags


class PreferenceTests(unittest.TestCase):
    def setUp(self):
        self.tags = [
            Tags(1, 3, 2, 2, (0, 1), 0),
            Tags(2, 2, 2, 2, (2,), 0),
            Tags(2, 2, 2, 0, (2, 4), 0),
            Tags(1, 3, 2, 0, (0,), 0),
            Tags(2, 2, 3, 0, (3,), 0),
        ]
        self.prefs = Preferences(self.tags)
        self.mix = [(3, 0, 0, 0, 0), (2, 1, 1, 1, 1), (2,) * 5, (3,) * 5, (4,) * 5]

    def test_no_tempo_or_mood_preserves_existing_behavior(self):
        self.assertEqual(self.prefs.select(0, None, None, None, self.mix), 0)
        self.assertEqual(self.prefs.select(0, None, None, 0, self.mix), 3)

    def test_match_secondary_mood_and_tempo_together(self):
        self.assertEqual(self.prefs.select(0, 2, 4, None, self.mix), 2)
        self.assertEqual(self.prefs.select(0, 3, 1, 0, self.mix), 0)

    def test_requested_mix_breaks_tie_between_qualified_candidates(self):
        self.assertEqual(self.prefs.select(0, 2, 2, None, self.mix), 1)
        self.assertEqual(self.prefs.select(0, 2, 2, 0, self.mix), 2)

    def test_does_not_fall_back_to_wrong_phrase_class_or_ignore_sought_tempo(self):
        self.assertEqual(self.prefs.select(0, 2, 3, None, self.mix), 0)
        self.assertEqual(self.prefs.select(0, 3, 4, None, self.mix), 0)

    def test_weighted_fallback_prefers_tempo_if_no_joint_match(self):
        tags = [
            Tags(1, 3, 2, 2, (0,), 0),
            Tags(2, 2, 2, 0, (0,), 0),
            Tags(1, 3, 2, 2, (3,), 0),
            Tags(1, 2, 3, 2, (3,), 0),
        ]
        prefs = Preferences(tags)
        mix_matches = [(i,) * 5 for i in range(len(tags))]
        self.assertEqual(prefs.select(0, 2, 3, 2, mix_matches), 0)
        self.assertEqual(prefs.select(0, 2, 3, 2, mix_matches, weighted=True), 1)
        self.assertEqual(prefs.select(0, 5, 3, 2, mix_matches, weighted=True), 2)
        self.assertEqual(prefs.select(0, 5, 4, 2, mix_matches, weighted=True), 0)

    def test_weighted_runs_only_when_both_controls_have_no_exact_match(self):
        self.assertEqual(self.prefs.select(0, 2, 4, None, self.mix, weighted=True), 2)
        self.assertEqual(self.prefs.select(0, 5, None, None, self.mix, weighted=True), 0)
        self.assertEqual(self.prefs.select(0, None, None, 0, self.mix, weighted=True), 3)
