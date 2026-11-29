#!/usr/bin/env python3
"""Compare the portable sample selector with isolated Win16 execution."""

import argparse
from hashlib import sha256
from pathlib import Path
from random import Random

from compare_original_selector import CASES
from nwo_selector import PortableSelector, SelectorCatalog
from reference_plans import WINDOWS_CD_DLL
from selector_settings import Settings
from trace_original_selector import OriginalSelector


def random_settings(rng):
    sizes = dict(program=5, direction=5, form=3, tempo=7, mood=5, mix=5)
    return Settings(
        **{key: rng.randrange(size) for key, size in sizes.items()},
        **{key + "_slack": rng.choice((0, 0, 0, 25, 50, 75, 100)) for key in sizes},
    )


def compare(dll, catalog, initial, seed, steps, changes=None):
    oracle = OriginalSelector(dll, initial, seed)
    portable = PortableSelector(catalog, initial, seed)
    settings = initial
    for i in range(steps):
        if changes is not None:
            if i and i % 11 == 0:
                settings = random_settings(changes)
                portable.set_controls(settings)
                oracle.set_controls(settings)
            if i % 13 == 7:
                direction = -1 if i % 2 else 1
                portable.skip(direction)
                oracle.skip(direction)
        expected, actual = oracle.next(), portable.next()
        if expected != actual:
            delta = {key: (value, actual[key]) for key, value in expected.items() if value != actual[key]}
            raise RuntimeError(f"seed={seed} step={i} {settings}: DLL vs portable {delta}")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("dll", type=Path)
    parser.add_argument("--series", type=int, default=100)
    args = parser.parse_args()
    dll = args.dll.read_bytes()
    if sha256(dll).hexdigest() != WINDOWS_CD_DLL:
        parser.error("requires the verified Windows CD NWO.DLL")
    if args.series < 0:
        parser.error("series count cannot be negative")
    catalog = SelectorCatalog(dll)
    fixed = 0
    for index, program in enumerate(catalog.programs):
        for case in CASES:
            compare(dll, catalog, case.original(index), 1, len(program.samples))
            fixed += len(program.samples)
    rng = Random(7274)
    for _ in range(args.series):
        seed = rng.randrange(1, 0x7fffffff)
        compare(dll, catalog, random_settings(rng), seed, 150, rng)
    print(f"{fixed:,} fixed steps and {args.series * 150:,} steps with live changes/skips match")


if __name__ == "__main__":
    main()
