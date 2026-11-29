#!/usr/bin/env python3
"""Compare the browser's Form score adjustments with the Windows DLL."""

import argparse
from pathlib import Path
from struct import pack, unpack

from unicorn import Uc, UC_ARCH_X86, UC_MODE_16
from unicorn.x86_const import (UC_X86_REG_BP, UC_X86_REG_CS, UC_X86_REG_DI,
                              UC_X86_REG_DS, UC_X86_REG_IP, UC_X86_REG_SI,
                              UC_X86_REG_SP, UC_X86_REG_SS)

from nwo_catalog import NORMAL_BASE, NORMAL_STRIDE, ne_segment
from nwo_form import FORM_LABELS, FORM_COORDINATES, Form, score_form
from nwo_preferences import read_tags

CODE, DATA, STACK = 0x10000, 0x20000, 0x60000
BP = 0xFF00


def check(dll):
    data = ne_segment(dll, 3)
    count, = unpack("<H", data[NORMAL_BASE:NORMAL_BASE+2])
    tags = read_tags(dll, count + 1)
    for index, label in enumerate(FORM_LABELS):
        at = 0x1314 + 2 * index
        pointer, = unpack("<H", data[at:at+2])
        if data[pointer:data.index(b"\0", pointer)].decode("ascii") != label:
            raise RuntimeError("unexpected Form label order")
    if unpack("<24H", data[0xCC38:0xCC68]) != FORM_COORDINATES:
        raise RuntimeError("unexpected Form coordinates")

    vm = Uc(UC_ARCH_X86, UC_MODE_16)
    for address, register in ((CODE, UC_X86_REG_CS), (DATA, UC_X86_REG_DS),
                              (STACK, UC_X86_REG_SS)):
        vm.mem_map(address, 0x10000)
        vm.reg_write(register, address >> 4)
    vm.mem_write(CODE, ne_segment(dll, 1))
    vm.mem_write(DATA, data)

    # Actual catalog representatives cover every observed Form index/secondary-tag pair.
    representatives = {}
    for index, tag in enumerate(tags):
        representatives.setdefault((tag.form_index, tag.form_tag), index)

    def row(i):
        return NORMAL_BASE + 2 + NORMAL_STRIDE * i

    checked = 0
    for form in Form:
        vm.mem_write(DATA + 0xE82A, pack("<H", form))
        for i in representatives.values():
            for j in representatives.values():
                for base in (0, 50, 100):
                    for repeated in (-1, tags[j].mix):
                        vm.mem_write(STACK + BP - 0x18, pack("<H", row(i)))
                        vm.mem_write(STACK + BP - 0x20, pack("<h", repeated))
                        for register, value in ((UC_X86_REG_BP, BP), (UC_X86_REG_SP, BP - 0xA8),
                                                (UC_X86_REG_DI, base), (UC_X86_REG_SI, row(j))):
                            vm.reg_write(register, value)
                        vm.emu_start(CODE + 0x4527, CODE + 0x4585, count=5000)
                        if vm.reg_read(UC_X86_REG_IP) != 0x4585:
                            raise RuntimeError("Form scoring did not finish")
                        score = vm.reg_read(UC_X86_REG_DI)
                        score = score - 0x10000 if score & 0x8000 else score
                        expected = score_form(form, base, tags[i], tags[j], repeated)
                        if score != expected:
                            raise RuntimeError(f"{form.name}, rows {i}/{j}: {score} != {expected} (base {base}, repeated Mix {repeated})")
                        checked += 1
    return checked


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("dll", type=Path)
    print(f"{check(parser.parse_args().dll.read_bytes()):,} DLL Form scores match")
