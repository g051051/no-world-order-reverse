#!/usr/bin/env python3
"""Check fixed Tempo slack scores and the Windows DLL's 126-bpm clamp."""

import argparse
from pathlib import Path
from struct import pack, unpack

from unicorn import Uc, UC_ARCH_X86, UC_MODE_16
from unicorn.x86_const import (UC_X86_REG_AX, UC_X86_REG_BP, UC_X86_REG_CS,
                              UC_X86_REG_DS, UC_X86_REG_IP, UC_X86_REG_SP, UC_X86_REG_SS)

from nwo_catalog import NORMAL_BASE, ne_segment
from nwo_preferences import read_tags
from nwo_tempo import TEMPO_SCORES, effective_tempo_slack, tempo_score

CODE, DATA = 0x10000, 0x20000
BP, STOP = 0xFF00, 0x9000


def check(dll):
    data = ne_segment(dll, 3)
    vm = Uc(UC_ARCH_X86, UC_MODE_16)
    for address in (CODE, DATA):
        vm.mem_map(address, 0x10000)
    for register, value in ((UC_X86_REG_CS, CODE), (UC_X86_REG_DS, DATA), (UC_X86_REG_SS, DATA)):
        vm.reg_write(register, value >> 4)
    vm.mem_write(CODE, ne_segment(dll, 1))
    vm.mem_write(DATA, data)

    def words(at, *values):
        vm.mem_write(DATA + at, pack(f"<{len(values)}H", *values))

    def run(start, stop, sp):
        vm.reg_write(UC_X86_REG_BP, BP)
        vm.reg_write(UC_X86_REG_SP, sp)
        vm.emu_start(CODE + start, CODE + stop, count=5000)
        if vm.reg_read(UC_X86_REG_IP) != stop:
            raise RuntimeError("original scorer did not return")
        return vm.reg_read(UC_X86_REG_AX)

    size = len(TEMPO_SCORES[0])
    score_checks = 0
    for slack in TEMPO_SCORES:
        for target in range(size):
            for tag in range(size):
                words(BP, STOP, tag, size, target, slack)
                if run(0x7022, STOP, BP) != tempo_score(tag, target, slack):
                    raise RuntimeError(f"score differs for tag {tag}, target {target}, slack {slack}")
                score_checks += 1

    # Pointer table from code 38e1–3905; each list begins with its signed count.
    words(0xF68A, 0xB44A, 0xB5A4, 0xB5A6, 0xB772, 0xB9BA, 0xBA38, 0xBAE6)
    count, = unpack("<H", data[NORMAL_BASE:NORMAL_BASE+2])
    available = {tag.tempo for tag in read_tags(dll, count + 1)}
    if available != set(range(size)) - {1}:
        raise RuntimeError("catalog Tempo availability differs from the documented build")
    clamp_checks = 0
    for slack in TEMPO_SCORES:
        for target in range(size):
            words(0x1320, 0, size, target, target, 0, slack)
            words(BP - 0x1E, 0x12C0)
            words(BP - 0x4, 0)
            run(0x42C3, 0x42EA, BP - 0xA8)
            actual_slack, = unpack("<H", vm.mem_read(DATA + BP - 8, 2))
            if actual_slack != effective_tempo_slack(target, slack):
                raise RuntimeError(f"original clamp differs for target {target}, slack {slack}")
            clamp_checks += 1
    return score_checks, clamp_checks


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("dll", type=Path)
    scores, clamps = check(parser.parse_args().dll.read_bytes())
    print(f"{scores} DLL Tempo scores and {clamps} clamp-path cases match")
