#!/usr/bin/env python3
"""Produce isolated Win16 sample-selection traces; no game or OS startup."""

import argparse
from dataclasses import asdict
import json
from pathlib import Path
from struct import calcsize, pack, unpack

from unicorn import Uc, UC_ARCH_X86, UC_MODE_16, UC_HOOK_CODE, UcError
from unicorn.x86_const import (UC_X86_REG_CS, UC_X86_REG_DS, UC_X86_REG_ES,
                              UC_X86_REG_IP, UC_X86_REG_SP, UC_X86_REG_SS)

from nwo_catalog import ne_segment
from nwo_programs import read_programs
from selector_settings import Settings

CODE, DATA = 0x10000, 0x20000
STACK_TOP, RETURN = 0xFF00, 0x9000
INIT, SELECT, POLL = 0x37A6, 0x39F4, 0x4A20


class OriginalSelector:
    """Model the selector island; the single poll interception supplies no user input."""

    def __init__(self, dll, settings, seed=1):
        if not 1 <= seed < 0x7fffffff:
            raise ValueError("seed must be in 1..2147483646")
        self.code = ne_segment(dll, 1)
        self.data = ne_segment(dll, 3)
        self.programs = read_programs(dll, 933)
        self.vm = Uc(UC_ARCH_X86, UC_MODE_16)
        self.vm.mem_map(CODE, 0x10000)
        self.vm.mem_map(DATA, 0x10000)
        self.vm.mem_write(CODE, self.code)
        self.vm.mem_write(DATA, self.data)
        for reg, addr in ((UC_X86_REG_CS, CODE), (UC_X86_REG_DS, DATA),
                          (UC_X86_REG_ES, DATA), (UC_X86_REG_SS, DATA)):
            self.vm.reg_write(reg, addr >> 4)
        self.polls = 0
        self.vm.hook_add(UC_HOOK_CODE, self._poll, begin=CODE + POLL, end=CODE + POLL)
        self._run(INIT)
        self.write(0xCC7A, "H", 0x12B4)
        self.write(0xF700, "I", seed)
        self.set_controls(settings)
        self.step = 0

    def set_controls(self, settings):
        for slot, (size, current, slack) in enumerate(settings.records()):
            self.write(0x12C0 + 32 * slot, "6H", size, size, current, current, 0, slack)

    def write(self, offset, fmt, *values):
        self.vm.mem_write(DATA + offset, pack("<" + fmt, *values))

    def read(self, offset, fmt):
        return unpack("<" + fmt, self.vm.mem_read(DATA + offset, calcsize("<" + fmt)))[0]

    def _poll(self, engine, _address, _size, _unused):
        self.polls += 1
        sp = engine.reg_read(UC_X86_REG_SP)
        engine.reg_write(UC_X86_REG_SP, sp + 2)
        engine.reg_write(UC_X86_REG_IP, self.read(sp, "H"))

    def _run(self, offset):
        self.vm.reg_write(UC_X86_REG_SP, STACK_TOP)
        self.write(STACK_TOP, "H", RETURN)
        try:
            self.vm.emu_start(CODE + offset, CODE + RETURN, count=250_000)
        except UcError as exc:
            where = self.vm.reg_read(UC_X86_REG_IP)
            raise RuntimeError(f"DLL selector failed at code {where:04x}: {exc}") from exc
        if self.vm.reg_read(UC_X86_REG_IP) != RETURN:
            where = self.vm.reg_read(UC_X86_REG_IP)
            raise RuntimeError(f"selector instruction budget exhausted at {where:04x}")

    def snapshot(self):
        return bytes(self.vm.mem_read(DATA, 0x10000)), self.vm.context_save(), self.step

    def restore(self, snapshot):
        data, context, self.step = snapshot
        self.vm.mem_write(DATA, data)
        self.vm.context_restore(context)

    def skip(self, step):
        if step not in (-1, 1):
            raise ValueError("invalid theme skip")
        self._run(0x3BA6 if step == 1 else 0x3CD0)

    def next(self):
        self._run(SELECT)
        program = self.read(0xE82E, "H")
        cursor = self.read(0xF6FA, "I")
        source = self.programs[program].samples[cursor % len(self.programs[program].samples)]
        selected = self.read(0xE826, "H")
        preview = self.read(0xE830, "H")
        if any(not 0 <= row < 933 for row in (source, selected, preview)):
            raise RuntimeError("selector returned a non-catalog result")
        row = {
            "step": self.step,
            "program": program,
            "direction": self.read(0xE82C, "H"),
            "form": self.read(0xE82A, "H"),
            "cursor": cursor,
            "fraction": self.read(0xF660, "B"),
            "scripted": source,
            "selected": selected,
            "preview": preview,
            "score": self.read(0xE828, "h"),
            "previewScore": self.read(0xE832, "h"),
            "seed": self.read(0xF700, "I"),
        }
        self.step += 1
        return row


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("dll", type=Path)
    parser.add_argument("--steps", type=int, default=12)
    parser.add_argument("--seed", type=int, default=1)
    for name, default in asdict(Settings()).items():
        parser.add_argument("--" + name.replace("_", "-"), type=int, default=default)
    args = parser.parse_args()
    values = vars(args)
    setting = Settings(**{name: values[name] for name in asdict(Settings())})
    if args.steps < 1:
        parser.error("--steps must be positive")
    try:
        oracle = OriginalSelector(args.dll.read_bytes(), setting, args.seed)
        print(json.dumps({"settings": asdict(setting), "seed": args.seed,
                          "rows": [oracle.next() for _ in range(args.steps)],
                          "stationaryPolls": oracle.polls}, indent=2))
    except (ValueError, OSError, RuntimeError) as exc:
        parser.exit(1, f"{exc}\n")


if __name__ == "__main__":
    main()
