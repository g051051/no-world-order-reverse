from pathlib import Path
import sys
import unittest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "tools"))
from nwo_mix import strict_mix_matches


class MixTests(unittest.TestCase):
    def test_exact_match_order_and_wrap(self):
        matches = strict_mix_matches([(1, 2), (1, 0), (1, 2), (1, 0)])
        self.assertEqual([m[0] for m in matches], [1, 1, 3, 3])
        self.assertEqual([m[2] for m in matches], [0, 2, 2, 0])

    def test_keep_source_without_exact_match_and_respect_contiguity(self):
        matches = strict_mix_matches([(1, 2), (2, 1), (1, 0)])
        self.assertEqual(matches, [(0,) * 5, (1,) * 5, (2,) * 5])
