"""Fixed plans and live snapshots for the portable and Win16 selectors."""

from collections import OrderedDict
from functools import lru_cache
from hashlib import sha256
from threading import Lock
from uuid import uuid4

from nwo_direction import Direction
from nwo_selector import PortableSelector, SelectorCatalog
from selector_settings import Settings

MAX_LIVE_STATES = 128
WINDOWS_CD_DLL = "f467634529a6811244042934edf6025184b5d52c9bab794ad41d35f42357fe5c"


class SelectionPlans:
    mode = "portable"

    def __init__(self, source, selector):
        self.dll, self.selector, self.settings = source, selector, Settings
        self._cached = lru_cache(maxsize=8)(self._build)
        self._lock = Lock()
        self._live = None
        self._initial = None
        self._states = OrderedDict()

    def plan(self, count, program, direction, form, tempo, mood, mix, slack, mood_slack, mix_slack):
        with self._lock:
            return self._cached(count, program, direction, form, tempo, mood, mix,
                                slack, mood_slack, mix_slack)

    def _build(self, count, program, direction, form, tempo, mood, mix, slack, mood_slack, mix_slack):
        if direction == Direction.HOLD and self.mode == "reference":
            raise ValueError("reference playback does not provide an infinite Hold")
        settings = self._settings(program, direction, form, tempo, mood, mix, slack, mood_slack, mix_slack)
        oracle = self.selector(self.dll, settings)
        return tuple(oracle.next()["selected"] for _ in range(count))

    def _settings(self, program, direction, form, tempo, mood, mix, slack, mood_slack, mix_slack, **ranges):
        return self.settings(
            program=program, direction=direction, form=form,
            tempo=3 if tempo is None else tempo, tempo_slack=100 if tempo is None else slack,
            mood=2 if mood is None else mood, mood_slack=100 if mood is None else mood_slack,
            mix=2 if mix is None else mix, mix_slack=100 if mix is None else mix_slack,
            **ranges,
        )

    def live(self, program, direction, form, tempo, mood, mix, slack, mood_slack, mix_slack,
             anchor=None, jump=0, continuous=False, **ranges):
        settings = self._settings(program, direction, form, tempo, mood, mix, slack, mood_slack, mix_slack, **ranges)
        if jump not in (-1, 0, 1) or (jump and anchor is None):
            raise ValueError("invalid reference jump")
        with self._lock:
            if self._live is None:
                self._live = self.selector(self.dll, settings)
                self._initial = self._live.snapshot()
            if anchor is not None:
                if anchor not in self._states:
                    raise ValueError("unknown reference cursor")
                self._states.move_to_end(anchor)
            oracle = self._live
            saved = None if anchor is None else self._states[anchor]
            oracle.restore(self._initial if saved is None else saved[0])
            oracle.set_controls(settings)
            if jump:
                oracle.skip(jump)
            row = oracle.next()
            if (saved is not None and not jump and not continuous and self.mode == "portable" and
                    not ranges.get("direction_slack") and not ranges.get("program_slack")):
                previous = saved[1]
                if previous["program"] == row["program"]:
                    length = len(oracle.programs[row["program"]].samples)
                    crossed = row["cursor"] // length != previous["cursor"] // length
                    reverse_end = direction == Direction.REVERSE and previous["cursor"] % length == 0
                    if (direction <= Direction.FORWARD and crossed) or reverse_end:
                        return None
            token = uuid4().hex
            self._states[token] = (oracle.snapshot(), row)
            if len(self._states) > MAX_LIVE_STATES:
                self._states.popitem(last=False)
            return {
                "selectorState": token, "selectorMode": self.mode,
                "sample": row["selected"], "program": row["program"],
                "position": row["cursor"] % len(oracle.programs[row["program"]].samples),
                "cursor": row["cursor"], "fraction": row["fraction"],
                "direction": row["direction"], "form": row["form"],
            }


class PortablePlans(SelectionPlans):
    def __init__(self, dll, programs, tags):
        super().__init__(SelectorCatalog(dll, programs, tags), PortableSelector)


class ReferencePlans(SelectionPlans):
    mode = "reference"

    def __init__(self, dll):
        if sha256(dll).hexdigest() != WINDOWS_CD_DLL:
            raise ValueError("reference playback requires the verified Windows CD NWO.DLL")
        try:
            from trace_original_selector import OriginalSelector
        except ImportError as exc:
            raise ValueError("reference playback requires Unicorn; see docs/selector-reference.md") from exc
        super().__init__(dll, OriginalSelector)
