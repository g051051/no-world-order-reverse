from pathlib import Path
import sys
import unittest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "tools"))
from nwo_preferences import Preferences, Tags, preference_weight
from nwo_tempo import effective_tempo_slack, tempo_score


class TempoTests(unittest.TestCase):
    def test_exact_narrow_and_wraparound(self):
        self.assertEqual(tempo_score(6, 0, 0), 0)
        self.assertEqual(tempo_score(6, 0, 25), 16)
        self.assertEqual(tempo_score(3, 0, 25), 0)
        self.assertEqual(tempo_score(3, 0, 50), 1)
        self.assertEqual(tempo_score(3, 0, 100), 100)

    def test_126_uses_at_least_narrow(self):
        self.assertEqual(effective_tempo_slack(1, 0), 25)
        self.assertEqual(effective_tempo_slack(1, 75), 75)
        self.assertEqual(effective_tempo_slack(0, 0), 0)
        scoped = [Tags(1, 3, 4, 2, (0,), 0), Tags(1, 2, 4, 2, (0,), 0)]
        prefs = Preferences(scoped)
        mix = [(0,) * 5, (1,) * 5]
        self.assertEqual(prefs.select(0, 1, None, None, mix), 1)
        self.assertEqual(prefs.select(0, 1, None, None, mix, slack=50), 0)

    def test_a_mood_match_can_outscore_weak_tempo_only(self):
        tempo_only = Tags(1, 2, 4, 2, (0,), 0)
        mood_only = Tags(1, 3, 4, 2, (4,), 0)
        self.assertEqual(preference_weight(tempo_only, 1, 4, 25), 16)
        self.assertEqual(preference_weight(mood_only, 1, 4, 25), 50)
        prefs = Preferences([tempo_only, mood_only])
        self.assertEqual(prefs.select(0, 1, 4, None, [(0,) * 5, (1,) * 5], weighted=True), 1)
