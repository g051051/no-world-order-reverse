#!/usr/bin/env python3
"""Compare Direction stepping and range draws with the original DLL cursor routine."""

import argparse
from pathlib import Path
from struct import pack, unpack

from unicorn import Uc, UC_ARCH_X86, UC_MODE_16
from unicorn.x86_const import (UC_X86_REG_AX, UC_X86_REG_CS, UC_X86_REG_DS, UC_X86_REG_IP,
                              UC_X86_REG_SP, UC_X86_REG_SS)

from nwo_catalog import ne_segment
from nwo_direction import DIRECTION_LABELS, DIRECTION_SLACK, RANGE_SEED, Direction, advance_value, draw_direction, draw_slot
from nwo_programs import PROGRAM_BOUNDARIES, read_programs

CODE, DATA, STACK = 0x10000, 0x20000, 0x60000
STOP = 0x9000


def check(dll):
    data = ne_segment(dll, 3)
    programs = read_programs(dll, 933)
    for direction, label in zip(Direction, DIRECTION_LABELS):
        at = 0x12f4 + 2 * direction
        pointer, = unpack("<H", data[at:at+2])
        if label != data[pointer:data.index(b"\0", pointer)].decode("ascii"):
            raise ValueError("Direction label order differs from the DLL")

    vm = Uc(UC_ARCH_X86, UC_MODE_16)
    for address, register in ((CODE, UC_X86_REG_CS), (DATA, UC_X86_REG_DS),
                              (STACK, UC_X86_REG_SS)):
        vm.mem_map(address, 0x10000)
        vm.reg_write(register, address >> 4)
    vm.mem_write(CODE, ne_segment(dll, 1))
    vm.mem_write(DATA, data)

    def write(fmt, address, *values):
        vm.mem_write(address, pack("<" + fmt, *values))

    def read(fmt, address, size):
        return unpack("<" + fmt, vm.mem_read(address, size))[0]

    checked = 0
    write("H", DATA + 0xcc7a, 0x12b4)
    for address, program in zip(PROGRAM_BOUNDARIES, programs):
        size = len(program.samples)
        write("H", DATA + 0xf638, address)
        for slack in DIRECTION_SLACK:
            for direction in Direction:
                write("I", DATA + 0xf6fa, 0)
                write("B", DATA + 0xf660, 0)
                write("H", DATA + 0xe840, 0)
                write("I", DATA + 0xf700, RANGE_SEED)
                write("6H", DATA + 0x12e0, 0, 5, direction, direction, 0, slack)
                cursor = fraction = 0
                seed = RANGE_SEED
                for step in range(2 * size):
                    vm.reg_write(UC_X86_REG_SP, 0xff00)
                    write("HH", STACK + 0xff00, STOP, 0xf000)
                    vm.emu_start(CODE + 0x3e9a, CODE + STOP, count=5000)
                    if vm.reg_read(UC_X86_REG_IP) != STOP:
                        raise RuntimeError("original cursor routine did not return")
                    value, seed = draw_direction(direction, slack, seed)
                    cursor, fraction = advance_value(value, cursor, fraction, step == 0)
                    if cursor < 0:
                        cursor += size
                    actual = (read("I", DATA + 0xf6fa, 4), read("B", DATA + 0xf660, 1),
                              read("H", DATA + 0xf000, 2), read("H", DATA + 0xf006, 2),
                              read("I", DATA + 0xf700, 4))
                    expected = (cursor, fraction, program.samples[cursor % size], value // 20, seed)
                    if actual != expected:
                        raise RuntimeError(f"{program.name}, {direction.name}, slack {slack}, "
                                           f"step {step}: {actual} != {expected}")
                    checked += 1
    category_checks = 0
    for size in (3, 5):
        for center in range(size):
            for slack in DIRECTION_SLACK:
                seed = RANGE_SEED
                for _ in range(200):
                    write("I", DATA + 0xf700, seed)
                    write("4H", STACK + 0xff00, STOP, size, center, slack)
                    vm.reg_write(UC_X86_REG_SP, 0xff00)
                    vm.emu_start(CODE + 0x6dc6, CODE + STOP, count=5000)
                    if vm.reg_read(UC_X86_REG_IP) != STOP:
                        raise RuntimeError("original category draw did not return")
                    value, seed = draw_slot(size, center, slack, seed)
                    if (vm.reg_read(UC_X86_REG_AX), read("I", DATA + 0xf700, 4)) != (value, seed):
                        raise RuntimeError(f"category draw differs: {(size, center, slack)}")
                    category_checks += 1
    return checked, category_checks


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("dll", type=Path)
    steps, categories = check(parser.parse_args().dll.read_bytes())
    print(f"{steps:,} DLL cursor steps match")
    print(f"{categories:,} DLL Form/Program range draws match")
