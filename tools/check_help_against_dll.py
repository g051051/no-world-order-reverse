#!/usr/bin/env python3
"""Check the Help demo parser against the original poll loop with a synthetic clock."""

import argparse
from hashlib import sha256
from pathlib import Path

from unicorn import UC_HOOK_CODE
from unicorn.x86_const import UC_X86_REG_AX, UC_X86_REG_IP, UC_X86_REG_SP

from nwo_help import DEMO_OFFSETS, HELP_OFFSETS, read_demo
from reference_plans import WINDOWS_CD_DLL
from trace_original_selector import CODE, OriginalSelector, Settings

SCREEN = 0x12B4
POLL, AFTER_DEMO = 0x4A20, 0x4C8F


class DemoPoll(OriginalSelector):
    def _poll(self, *_args):
        # Keep the original poll active for this check.
        pass

    def __init__(self, dll, name, offset):
        super().__init__(dll, Settings())
        self.write(SCREEN, "H", 5 if name == "credits" else 2)
        self.write(0xE8C0, "H", 1)
        self.write(0xE8D8, "H", 1)
        self.write(0xE8B8, "H", offset)
        self.write(0xE8B4, "2H", 12, 13)
        self.write(0xF706, "H", 5)
        self.vm.hook_add(UC_HOOK_CODE, self._input_and_render_stub)

    def _input_and_render_stub(self, vm, address, _size, _user_data):
        ip = address - CODE
        if ip not in (0x2B58, 0x2BC0, AFTER_DEMO):
            return
        sp = vm.reg_read(UC_X86_REG_SP)
        if ip == 0x2B58:
            for arg, fmt in ((2, "I"), (4, "H"), (6, "H")):
                self.write(self.read(sp + arg, "H"), fmt, 0)
        elif ip == 0x2BC0:
            vm.reg_write(UC_X86_REG_AX, 0)
        else:
            # Leave 4a20 after dispatch, before the renderer makes OS calls.
            sp += 0x14
        vm.reg_write(UC_X86_REG_SP, sp + 2)
        vm.reg_write(UC_X86_REG_IP, self.read(sp, "H"))

    def execute(self, offset):
        commands = []
        for tick in range(2551):
            self.write(0xDF22, "I", tick)
            while self.data[offset]:
                opcode = self.data[offset]
                self._run(POLL)
                cursor = self.read(0xE8B8, "H")
                if cursor == offset:
                    assert self.read(0xE8C8, "H") == int(opcode == 3)
                    break
                if opcode == 2:
                    args = (self.read(SCREEN + 4, "H"), self.read(SCREEN + 2, "H"))
                elif opcode == 4:
                    assert (self.read(SCREEN + 4, "H"), self.read(SCREEN + 2, "H")) == (13, 12)
                    args = ()
                elif opcode in (5, 6):
                    flavor = self.data[offset + 1]
                    field = 0x10 if opcode == 5 else 0x16
                    args = (flavor, self.read(SCREEN + flavor * 32 + field, "H"))
                else:
                    args = (self.data[offset + 1],)
                commands.append((tick, opcode, *args))
                offset = cursor
            if self.data[offset] == 0:
                return offset + 1, commands
        raise RuntimeError("Help demo did not terminate within 255 timer units")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("dll", type=Path)
    dll = parser.parse_args().dll.read_bytes()
    if sha256(dll).hexdigest() != WINDOWS_CD_DLL:
        parser.error("requires the verified Windows CD NWO.DLL")
    actions_checked = 0
    for name, start in DEMO_OFFSETS.items():
        vm = DemoPoll(dll, name, start)
        clips = read_demo(vm.data, start, HELP_OFFSETS[name][1])
        for clip in clips:
            # Reset the synthetic lane clock as the original does at a clip transition.
            vm.write(0xE8B8, "H", start)
            vm.write(0xEACA, "I", 0)
            start, actual = vm.execute(start)
            tick = 0
            expected = []
            for opcode, *args in clip:
                if opcode in (1, 3):
                    tick = args[0] * 10
                expected.append((tick, opcode, *args))
            assert actual == expected, (name, expected, actual)
            actions_checked += len(actual)
    print(f"{actions_checked} Help demo commands match the original poll loop")


if __name__ == "__main__":
    main()
