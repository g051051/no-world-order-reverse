from pathlib import Path
import sys
import unittest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "tools"))
from nwo_form import Form, recent_mix, score_form
from nwo_preferences import Preferences, Tags


class FormTests(unittest.TestCase):
    def setUp(self):
        self.tags = [
            Tags(1, 3, 2, 2, (0,), 0, 0, 0),
            Tags(2, 2, 2, 2, (0,), 0, 0, 0),
            Tags(2, 2, 2, 1, (0,), 0, 6, 2),
            Tags(2, 2, 2, 1, (1,), 0, 6, 2),
        ]

    def test_creative_similarity_penalty_and_repeated_mix(self):
        src, similar, different, _ = self.tags
        self.assertEqual(score_form(Form.CREATIVE, 100, src, similar, None), 76)
        self.assertEqual(score_form(Form.CREATIVE, 100, src, similar, 2), 38)
        self.assertEqual(score_form(Form.CREATIVE, 100, src, different, None), 97)

    def test_standard_is_neutral_and_conservative_doubles_repeated_mix(self):
        src, similar, different, _ = self.tags
        self.assertEqual(score_form(Form.STANDARD, 50, src, similar, 2), 50)
        self.assertEqual(score_form(Form.CONSERVATIVE, 50, src, different, 1), 100)
        self.assertEqual(score_form(Form.CONSERVATIVE, 50, src, different, 2), 50)

    def test_form_uses_recent_window_and_original_thresholds(self):
        self.assertEqual(recent_mix(self.tags, [0, 2, 3, 0], Form.CONSERVATIVE), 1)
        self.assertIsNone(recent_mix(self.tags, [0, 2, 3, 0], Form.CREATIVE))
        self.assertEqual(recent_mix(self.tags, [0, 1, 1, 2], Form.CREATIVE), 2)
        self.assertIsNone(recent_mix(self.tags, [1, 0, 2, 1, 3], Form.CREATIVE))

    def test_form_ranks_eligible_substitutes_without_overriding_exact_controls(self):
        prefs = Preferences(self.tags)
        mix_matches = [(i,) * 5 for i in range(len(self.tags))]
        self.assertEqual(prefs.select(0, 2, 0, None, mix_matches, Form.STANDARD), 1)
        self.assertEqual(prefs.select(0, 2, 0, None, mix_matches, Form.CREATIVE), 2)
        self.assertEqual(prefs.select(0, 2, 0, None, mix_matches, Form.CONSERVATIVE, [2, 2]), 2)
        self.assertEqual(prefs.select(0, 2, 0, 2, mix_matches, Form.CREATIVE), 1)
        self.assertEqual(prefs.select(0, None, None, None, mix_matches, Form.CREATIVE), 0)
