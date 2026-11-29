from pathlib import Path
from types import SimpleNamespace
import sys
import unittest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "tools"))
from nwo_direction import Direction
from reference_plans import ReferencePlans


class ReferencePlanTests(unittest.TestCase):
    def test_refuses_unverified_binary_before_importing_emulator(self):
        with self.assertRaisesRegex(ValueError, "verified Windows CD"):
            ReferencePlans(b"wrong file")

    def test_unconstrained_browser_values_map_to_open_original_controls(self):
        reference = ReferencePlans.__new__(ReferencePlans)
        reference.dll = b"fixture"
        reference.settings = SimpleNamespace

        def selector(dll, settings):
            self.assertEqual(dll, b"fixture")
            self.assertEqual((settings.program, settings.direction, settings.form), (2, Direction.FORWARD, 1))
            self.assertEqual((settings.tempo, settings.tempo_slack), (3, 100))
            self.assertEqual((settings.mood, settings.mood_slack), (3, 50))
            self.assertEqual((settings.mix, settings.mix_slack), (2, 100))
            values = iter((7, 4))
            return SimpleNamespace(next=lambda: {"selected": next(values)})

        reference.selector = selector
        self.assertEqual(reference._build(2, 2, Direction.FORWARD, 1, None, 3, None, 0, 50, 0), (7, 4))
        with self.assertRaises(ValueError):
            reference._build(2, 2, Direction.HOLD, 1, None, 3, None, 0, 50, 0)

    def test_live_queries_branch_from_audible_state_and_bound_cache(self):
        from collections import OrderedDict
        from threading import Lock
        from unittest.mock import patch

        class Selector:
            programs = (SimpleNamespace(samples=(0, 1, 2, 3)),)

            def __init__(self, _dll, _settings):
                self.cursor = -1

            def snapshot(self):
                return self.cursor

            def restore(self, snapshot):
                self.cursor = snapshot

            def set_controls(self, settings):
                self.settings = settings

            def skip(self, jump):
                self.cursor += 3 * jump

            def next(self):
                self.cursor += 1
                return {"selected": self.settings.mix + self.cursor, "program": 0,
                        "cursor": self.cursor, "fraction": 0, "direction": 2, "form": 1}

        reference = ReferencePlans.__new__(ReferencePlans)
        reference.dll = b"fixture"
        reference.settings = SimpleNamespace
        reference.selector = Selector
        reference._lock = Lock()
        reference._live = reference._initial = None
        reference._states = OrderedDict()

        def live(mix, anchor=None, jump=0):
            return reference.live(0, Direction.FORWARD, 1, None, None, mix, 0, 0, 0,
                                  anchor=anchor, jump=jump)

        # The portable engine keeps standard playback finite but supports
        # the native wrapping cursor in the original interface.
        reference.mode = "portable"
        last = live(0)
        for _ in range(3):
            last = live(0, last["selectorState"])
        self.assertEqual(last["position"], 3)
        token = last["selectorState"]
        self.assertIsNone(live(0, token))
        wrapped = reference.live(0, Direction.FORWARD, 1, None, None, 0, 0, 0, 0,
                                 anchor=token, continuous=True)
        self.assertEqual((wrapped["cursor"], wrapped["position"]), (4, 0))
        reference.mode = "reference"
        reference._states.clear()

        with patch("reference_plans.MAX_LIVE_STATES", 2):
            first = live(0)
            token = first["selectorState"]
            ordinary = live(0, token)
            newer = live(2, token, jump=1)
            self.assertEqual((first["sample"], ordinary["sample"], newer["sample"]), (0, 1, 6))
            self.assertEqual(newer["position"], 0)
            with self.assertRaisesRegex(ValueError, "unknown reference cursor"):
                live(0, ordinary["selectorState"])
            self.assertEqual(live(1, token)["cursor"], 1)
            with self.assertRaisesRegex(ValueError, "invalid reference jump"):
                live(0, jump=1)
