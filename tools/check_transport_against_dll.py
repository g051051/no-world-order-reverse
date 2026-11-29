#!/usr/bin/env python3
"""Compare the original theme-skip subroutines without running Win16."""

import argparse
from pathlib import Path
from struct import pack, unpack

from unicorn import Uc, UC_ARCH_X86, UC_MODE_16
from unicorn.x86_const import (UC_X86_REG_CS, UC_X86_REG_DS, UC_X86_REG_IP,
                              UC_X86_REG_SP, UC_X86_REG_SS)

from nwo_catalog import NORMAL_BASE, ne_segment
from nwo_direction import Direction
from nwo_preferences import read_tags
from nwo_programs import PROGRAM_BOUNDARIES, read_programs
from nwo_transport import theme_skip_cursor

CODE, DATA, STACK = 0x10000, 0x20000, 0x60000
STOP = 0x9000


def check(dll):
    original = ne_segment(dll, 3)
    count = unpack("<H", original[NORMAL_BASE:NORMAL_BASE+2])[0] + 1
    tags, programs = read_tags(dll, count), read_programs(dll, count)
    vm = Uc(UC_ARCH_X86, UC_MODE_16)
    for address, register in ((CODE, UC_X86_REG_CS), (DATA, UC_X86_REG_DS),
                              (STACK, UC_X86_REG_SS)):
        vm.mem_map(address, 0x10000)
        vm.reg_write(register, address >> 4)
    vm.mem_write(CODE, ne_segment(dll, 1))
    vm.mem_write(DATA, original)

    def write(fmt, address, *values):
        vm.mem_write(address, pack("<" + fmt, *values))

    write("H", DATA + 0xCC7A, 0x12B4)
    write("H", DATA + 0xF6F0, NORMAL_BASE)
    checks = 0
    for program, table in zip(programs, PROGRAM_BOUNDARIES):
        write("H", DATA + 0xF638, table)
        themes = tuple(tags[i].family for i in program.samples)
        for direction in Direction:
            write("H", DATA + 0x12E4, direction)
            for position in range(len(themes)):
                for step, start in ((1, 0x3BA6), (-1, 0x3CD0)):
                    write("I", DATA + 0xF6FA, position)
                    write("H", STACK + 0xFF00, STOP)
                    vm.reg_write(UC_X86_REG_SP, 0xFF00)
                    vm.emu_start(CODE + start, CODE + STOP, count=5000)
                    if vm.reg_read(UC_X86_REG_IP) != STOP:
                        raise RuntimeError(f"skip did not return: {program.name}, {position}, {step}")
                    cursor = unpack("<I", vm.mem_read(DATA + 0xF6FA, 4))[0] % len(themes)
                    expected = theme_skip_cursor(themes, position, step, direction)
                    if cursor != expected:
                        raise RuntimeError(f"{program.name}, {direction.name}, {position}, "
                                           f"{step}: {cursor} != {expected}")
                    checks += 1
    return checks


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("dll", type=Path)
    print(f"{check(parser.parse_args().dll.read_bytes()):,} original theme-skip cursor checks match")
