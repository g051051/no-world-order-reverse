#!/usr/bin/env python3
"""Compare browser playback policies against the isolated Windows selector."""

import argparse
from dataclasses import dataclass
from pathlib import Path

from reference_plans import ReferencePlans
from trace_original_selector import OriginalSelector, Settings


@dataclass(frozen=True)
class Case:
    name: str
    tempo: int | None
    mood: int | None
    mix: int | None
    form: int = 1
    weighted: bool = False

    def original(self, program):
        # The browser's unconstrained controls are not named values in the DLL;
        # open the corresponding original slack to 100 instead.
        return Settings(program=program, form=self.form,
                        tempo=3 if self.tempo is None else self.tempo,
                        tempo_slack=100 if self.tempo is None else 0,
                        mood=2 if self.mood is None else self.mood,
                        mood_slack=100 if self.mood is None else 0,
                        mix=2 if self.mix is None else self.mix,
                        mix_slack=100 if self.mix is None else 0)


CASES = (
    Case("open-controls", None, None, None),
    Case("karaoke", None, None, 0),
    Case("fast-sad-karaoke-strict", 2, 3, 0),
    Case("fast-sad-karaoke-weighted", 2, 3, 0, weighted=True),
    Case("fast-creative", 2, None, None, form=0, weighted=True),
    Case("fast-conservative", 2, None, None, form=2, weighted=True),
)


def check_live_branches(dll):
    reference = ReferencePlans(dll)
    # program, direction, form, tempo, mood, mix, tempo/mood/mix ranges
    cases = (
        (2, 2, 1, 2, 3, 0, 0, 0, 0),
        (1, 0, 2, None, 4, 2, 0, 50, 25),
        (3, 4, 0, 5, 0, None, 25, 0, 0),
        (4, 3, 1, None, None, None, 0, 0, 0),
    )
    checked = 0
    for first in range(5):
        controls = (first, *cases[0][1:])
        oracle = OriginalSelector(dll, reference._settings(*controls))
        anchor = None
        for step in range(120):
            if step >= 12:
                controls = cases[(step // 12) % len(cases)]
            ranges = dict(program_slack=25, direction_slack=25, form_slack=50) if step >= 72 else {}
            oracle.set_controls(reference._settings(*controls, **ranges))
            jump = 1 if step % 11 == 3 else -1 if step % 17 == 4 else 0
            if jump:
                oracle.skip(jump)
            expected = oracle.next()
            actual = reference.live(*controls, anchor=anchor, jump=jump, **ranges)
            repeated = reference.live(*controls, anchor=anchor, jump=jump, **ranges)
            anchor = actual.pop("selectorState")
            repeated.pop("selectorState")
            if actual != repeated or actual["sample"] != expected["selected"] or any(
                actual[key] != expected[key] for key in ("program", "cursor", "fraction", "direction", "form")
            ):
                raise RuntimeError(f"live branch mismatch, starting program {first}, step {step}")
            checked += 1
    return checked


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("dll", type=Path)
    args = parser.parse_args()
    total = check_live_branches(args.dll.read_bytes())
    print(f"{total} live branches and repeated requests match the continuous selector")


if __name__ == "__main__":
    main()
