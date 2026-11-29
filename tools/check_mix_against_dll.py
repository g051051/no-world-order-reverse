#!/usr/bin/env python3
"""Check the bounded Mix range pass against original Win16 code in Unicorn."""

import argparse
from pathlib import Path
from struct import pack, unpack

from unicorn import Uc, UC_ARCH_X86, UC_MODE_16
from unicorn.x86_const import (UC_X86_REG_BP, UC_X86_REG_CS, UC_X86_REG_DS,
                              UC_X86_REG_IP, UC_X86_REG_SP, UC_X86_REG_SS)

from nwo_catalog import NORMAL_BASE, NORMAL_STRIDE, ne_segment
from nwo_mix import MIX_LABELS, read_mix_ranges, read_mix_rows
from nwo_slack import five_score

CODE, DATA, STACK = 0x10000, 0x20000, 0x60000
BP = 0xff00
FIRST_ROW = NORMAL_BASE + 2  # original selector addresses rows at +2


def check(dll):
    data = ne_segment(dll, 3)
    normal_count = unpack("<H", data[NORMAL_BASE:NORMAL_BASE+2])[0] + 1
    expected_labels = []
    for index in range(len(MIX_LABELS)):
        pointer = unpack("<H", data[0x1374+2*index:0x1376+2*index])[0]
        expected_labels.append(data[pointer:data.index(b"\0", pointer)].decode("ascii"))
    if tuple(expected_labels) != MIX_LABELS:
        raise ValueError("Mix label order differs from the DLL")

    vm = Uc(UC_ARCH_X86, UC_MODE_16)
    for address, register in ((CODE, UC_X86_REG_CS), (DATA, UC_X86_REG_DS),
                              (STACK, UC_X86_REG_SS)):
        vm.mem_map(address, 0x10000)
        vm.reg_write(register, address >> 4)
    vm.mem_write(CODE, ne_segment(dll, 1))
    vm.mem_write(DATA, data)

    def words(address, *values):
        vm.mem_write(address, pack(f"<{len(values)}H", *values))

    words(DATA + 0xf6f0, NORMAL_BASE)
    words(DATA + 0xe83c, FIRST_ROW, FIRST_ROW + NORMAL_STRIDE * normal_count)
    words(DATA + 0xe82a, 1)  # Standard: no Creative penalties or Conservative bonuses

    def key(at):
        return tuple(data[at+field:at+field+2] for field in (0x0c, 0x10, 0x1e))

    row_mix = [mix for _, mix in read_mix_rows(dll, normal_count)]
    checked = 0
    strict_matches = [0] * len(MIX_LABELS)
    for slack, replacements in read_mix_ranges(dll, normal_count).items():
        for index, choices in enumerate(replacements):
            src = run_start = FIRST_ROW + NORMAL_STRIDE * index
            while run_start > FIRST_ROW and key(run_start - NORMAL_STRIDE) == key(src):
                run_start -= NORMAL_STRIDE
            for mix, actual in enumerate(choices):
                vm.reg_write(UC_X86_REG_BP, BP)
                vm.reg_write(UC_X86_REG_SP, BP - 0xa8)
                words(STACK + BP - 0x0c, run_start)  # fix the candidate run to the source run
                words(STACK + BP - 0x18, src)
                words(STACK + BP - 0x1e, 0x12c0)
                words(STACK + BP + 4, 0)
                words(DATA + 0x1360, len(MIX_LABELS), len(MIX_LABELS), mix, mix, 0, slack)
                vm.emu_start(CODE + 0x43f9, CODE + 0x45b8, count=20_000)
                if vm.reg_read(UC_X86_REG_IP) != 0x45b8:
                    raise RuntimeError(f"first pass did not finish at row {index}, Mix {mix}, slack {slack}")
                score, = unpack("<H", vm.mem_read(STACK + BP - 0x28, 2))
                winner, = unpack("<H", vm.mem_read(STACK + BP - 0x2a, 2))
                if score != five_score(row_mix[actual], mix, slack) or actual != (winner if score else index):
                    raise RuntimeError(f"unexpected result at row {index}, Mix {mix}, slack {slack}")
                if not slack:
                    strict_matches[mix] += bool(score)
                checked += 1
    return checked, strict_matches


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("dll", type=Path)
    checked, matches = check(parser.parse_args().dll.read_bytes())
    print(f"{checked:,} isolated DLL decisions match")
    print(dict(zip(MIX_LABELS, matches)))
