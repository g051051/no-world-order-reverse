#!/usr/bin/env python3
"""Verify catalog Tempo and Mood tags against the original scoring code."""

import argparse
from pathlib import Path
from struct import pack, unpack

from unicorn import Uc, UC_ARCH_X86, UC_MODE_16
from unicorn.x86_const import (UC_X86_REG_AX, UC_X86_REG_BP, UC_X86_REG_CS,
                              UC_X86_REG_DI, UC_X86_REG_DS, UC_X86_REG_IP,
                              UC_X86_REG_SP, UC_X86_REG_SS)

from nwo_catalog import NORMAL_BASE, NORMAL_STRIDE, ne_segment
from nwo_slack import FIVE_SCORES, mood_score
from nwo_preferences import MOOD_LABELS, TEMPO_LABELS, preference_weight, read_tags

CODE, DATA = 0x10000, 0x20000
STACK = DATA  # the original takes near pointers to stack locals
BP = 0xFF00


def check(dll):
    data = ne_segment(dll, 3)
    count, = unpack("<H", data[NORMAL_BASE:NORMAL_BASE+2])
    for names, pointers in ((TEMPO_LABELS, 0x1334), (MOOD_LABELS, 0x1354)):
        for index, label in enumerate(names):
            at = pointers + 2 * index
            pointer, = unpack("<H", data[at:at+2])
            original = data[pointer:data.index(b"\0", pointer)].decode("ascii")
            if original != label:
                raise ValueError(f"unexpected label {original!r} for {label!r}")

    vm = Uc(UC_ARCH_X86, UC_MODE_16)
    for address, register in ((CODE, UC_X86_REG_CS), (DATA, UC_X86_REG_DS),
                              (STACK, UC_X86_REG_SS)):
        if register != UC_X86_REG_SS:
            vm.mem_map(address, 0x10000)
        vm.reg_write(register, address >> 4)
    vm.mem_write(CODE, ne_segment(dll, 1))
    vm.mem_write(DATA, data)

    def words(at, *values):
        vm.mem_write(at, pack(f"<{len(values)}H", *values))

    tags = read_tags(dll, count + 1)
    checked = 0
    for index, tag in enumerate(tags):
        for labels, offsets, control, mood in (
                (TEMPO_LABELS, (0x42EA, 0x42FF), 0x1320, False),
                (MOOD_LABELS, (0x4329, 0x4396), 0x1340, True)):
            for slack in FIVE_SCORES if mood else (0,):
                for value in range(len(labels)):
                    words(STACK + BP - 0xA, NORMAL_BASE + 2 + index * NORMAL_STRIDE)
                    words(STACK + BP - 0x8, 0)  # strict Tempo slack after the original clamp
                    words(DATA + control, len(labels), len(labels), value, value, 0, slack)
                    for reg, initial in ((UC_X86_REG_BP, BP), (UC_X86_REG_SP, BP - 0xA8),
                                         (UC_X86_REG_DI, 0x12C0)):
                        vm.reg_write(reg, initial)
                    start, stop = offsets
                    vm.emu_start(CODE + start, CODE + stop, count=5000)
                    if vm.reg_read(UC_X86_REG_IP) != stop:
                        raise RuntimeError("original scoring code did not finish")
                    score = (unpack("<H", vm.mem_read(STACK + BP - 2, 2))[0] if mood
                             else vm.reg_read(UC_X86_REG_AX))
                    expected = mood_score(tag.moods, value, slack) if mood else 100 * tag.matches(value, None)
                    if score != expected:
                        raise RuntimeError(f"row {index}, {labels[value]}: score {score} != {expected}")
                    checked += 1
    # Test the combined first-stage score before Form's history adjustment.
    # Skip the exceptional 126-bpm clamp: this probe isolates zero-slack cases.
    weighted = 0
    for index, tag in enumerate(tags):
        for tempo in (0, 2, 3):
            for mood in (0, 2, 3):
                words(STACK + BP - 0x1E, 0x12C0)
                words(STACK + BP - 0xA, NORMAL_BASE + 2 + index * NORMAL_STRIDE)
                words(STACK + BP - 0x8, 0)
                words(STACK + BP - 0xA4, 0)
                words(DATA + 0x1320, 0, len(TEMPO_LABELS), tempo, tempo, 0, 0)
                words(DATA + 0x1340, 0, len(MOOD_LABELS), mood, mood, 0, 0)
                # The percentage draws cannot change a zero- or full-score outcome.
                vm.mem_write(DATA + 0xF700, pack("<I", 1))
                for reg, initial in ((UC_X86_REG_BP, BP), (UC_X86_REG_SP, BP - 0xA8),
                                     (UC_X86_REG_DI, 0x12C0)):
                    vm.reg_write(reg, initial)
                vm.emu_start(CODE + 0x42EA, CODE + 0x43B9, count=5000)
                if vm.reg_read(UC_X86_REG_IP) != 0x43B9:
                    raise RuntimeError("original weighted scoring code did not finish")
                expected = preference_weight(tag, tempo, mood)
                score, = unpack("<H", vm.mem_read(STACK + BP - 0xA2, 2))
                if score != expected:
                    raise RuntimeError(f"row {index}, tempo {tempo}, mood {mood}, weighted score: {score} != {expected}")
                weighted += 1
    return checked, weighted


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("dll", type=Path)
    tag_checks, weight_checks = check(parser.parse_args().dll.read_bytes())
    print(f"{tag_checks:,} individual DLL tag scores match")
    print(f"{weight_checks:,} combined DLL Tempo/Mood weights match")
