#!/usr/bin/env python3
"""Check the non-preview Program switch and cursor advance in the original DLL."""

import argparse
from pathlib import Path
from struct import pack, unpack

from unicorn import Uc, UC_ARCH_X86, UC_MODE_16
from unicorn.x86_const import (UC_X86_REG_CS, UC_X86_REG_DS, UC_X86_REG_IP,
                              UC_X86_REG_SP, UC_X86_REG_SS)

from nwo_catalog import ne_segment
from nwo_direction import Direction, RANGE_SEED
from nwo_live import continue_live
from nwo_programs import PROGRAM_BOUNDARIES, read_programs

CODE, DATA, STACK = 0x10000, 0x20000, 0x60000
STOP = 0x9000


def check(dll):
    programs = read_programs(dll, 933)
    vm = Uc(UC_ARCH_X86, UC_MODE_16)
    for address, register in ((CODE, UC_X86_REG_CS), (DATA, UC_X86_REG_DS),
                              (STACK, UC_X86_REG_SS)):
        vm.mem_map(address, 0x10000)
        vm.reg_write(register, address >> 4)
    vm.mem_write(CODE, ne_segment(dll, 1))
    vm.mem_write(DATA, ne_segment(dll, 3))

    def write(fmt, address, *values):
        vm.mem_write(address, pack("<" + fmt, *values))

    def read(fmt, address, size):
        return unpack("<" + fmt, vm.mem_read(address, size))[0]

    write("H", DATA + 0xcc7a, 0x12b4)
    write("5H", DATA + 0xf662, *PROGRAM_BOUNDARIES[:5])
    checked = 0
    for source, source_table in enumerate(PROGRAM_BOUNDARIES[:5]):
        length = len(programs[source].samples)
        for target, target_table in enumerate(PROGRAM_BOUNDARIES[:5]):
            if source == target:
                continue
            program = programs[target]
            for direction in Direction:
                for raw in (0, 1, length // 2, length - 1, length, 2 * length + 17):
                    fraction = 230
                    write("H", DATA + 0xf638, source_table)
                    write("I", DATA + 0xf6fa, raw)
                    write("B", DATA + 0xf660, fraction)
                    write("H", DATA + 0xe840, 1)  # playback already started
                    write("H", DATA + 0xe842, 0)  # no saved preview
                    write("6H", DATA + 0x12c0, 5, 5, target, target, 0, 0)
                    write("6H", DATA + 0x12e0, 0, 5, direction, direction, 0, 0)
                    vm.reg_write(UC_X86_REG_SP, 0xff00)
                    write("HH", STACK + 0xff00, STOP, 0)
                    vm.emu_start(CODE + 0x3a6c, CODE + STOP, count=5000)
                    if vm.reg_read(UC_X86_REG_IP) != STOP:
                        raise RuntimeError("original switch routine did not return")
                    position, cursor, next_fraction, _, _ = continue_live(
                        len(program.samples), direction, 0, raw, fraction, RANGE_SEED, wrap=True)
                    actual = (read("H", DATA + 0xf638, 2), read("I", DATA + 0xf6fa, 4),
                              read("B", DATA + 0xf660, 1), read("H", DATA + 0xe826, 2))
                    if actual != (target_table, cursor, next_fraction, program.samples[position]):
                        raise RuntimeError(f"unexpected switch from {source} to {target}: {actual}")
                    checked += 1
    return checked


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("dll", type=Path)
    print(f"{check(parser.parse_args().dll.read_bytes()):,} DLL program switches match")
