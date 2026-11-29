from pathlib import Path
from types import SimpleNamespace
import sys
import unittest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "tools"))
from nwo_preferences import Tags
from nwo_selector import PortableSelector
from nwo_programs import Program
from reference_plans import SelectionPlans
from selector_settings import Settings


class PortableSelectorTests(unittest.TestCase):
    def setUp(self):
        # One family, one phrase and one Mix run; both entries are valid
        # outputs, so a center change can choose the other entry without
        # any change to the script cursor.
        tags = tuple(Tags(0, 3, 9, mix, (2,), 0) for mix in (2, 0))
        self.catalog = SimpleNamespace(
            programs=(Program("Fixture", (0, 0)),),
            tags=tags,
            counts=((0,) * 9 + (1,),),
            phrase_start={(0, 9): 0},
            bounds=((0, 2), (0, 2)),
            marker=lambda *_: 0,
        )

    def test_preview_branch_keeps_cursor_and_does_not_consume_twice(self):
        selector = PortableSelector(self.catalog, Settings(program=0))
        self.assertEqual(selector.next()["selected"], 0)
        snapshot = selector.snapshot()
        ordinary = selector.next()
        selector.restore(snapshot)
        self.assertEqual(selector.next(), ordinary)
        selector.restore(snapshot)
        selector.set_controls(Settings(program=0, mix=0))
        changed = selector.next()
        self.assertEqual((changed["cursor"], changed["selected"]), (ordinary["cursor"], 1))

    def test_default_live_stops_at_exact_lap_but_hold_does_not(self):
        engine = SelectionPlans(self.catalog, PortableSelector)

        def live(direction, previous=None):
            return engine.live(0, direction, 1, None, None, None, 0, 0, 0,
                               anchor=previous["selectorState"] if previous else None)

        first = live(2)
        second = live(2, first)
        self.assertEqual((first["position"], second["position"]), (0, 1))
        self.assertIsNone(live(2, second))
        self.assertEqual(live(3, second)["position"], 1)
        reverse = live(4)
        self.assertEqual(reverse["position"], 1)
        last = live(4, reverse)
        self.assertEqual(last["position"], 0)
        self.assertIsNone(live(4, last))
