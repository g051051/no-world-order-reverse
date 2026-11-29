#!/usr/bin/env python3
"""Check range colors, pending geometry and flash thresholds against the Win16 DLL."""

import argparse
from hashlib import sha256
from pathlib import Path
from types import SimpleNamespace

from unicorn import UC_HOOK_CODE
from unicorn.x86_const import UC_X86_REG_AX, UC_X86_REG_BP, UC_X86_REG_DX, UC_X86_REG_IP, UC_X86_REG_SP
from nwo_editor import RANGE_WIDTHS, range_colors
from reference_plans import WINDOWS_CD_DLL
from trace_original_selector import OriginalSelector, Settings, CODE, STACK_TOP, RETURN

def check(dll):
    vm = OriginalSelector(dll, Settings())
    colors = range_colors(dll)
    for width in RANGE_WIDTHS:
        for i in range(66):
            vm.write(STACK_TOP + 2, "4H", 0x6000, 130, i, width or int(i < 7))
            vm._run(0x660E)
            actual = [vm.read(0x6000 + channel * 2, "H") >> 8 for channel in range(3)]
            assert actual == colors[width][66 + i], (width, i, actual, colors[width][66 + i])
    print("330 native RGB scanlines match the browser profiles")

    sim = SimpleNamespace(remaining=0, result=0)
    def geometry_hook(uc, address, _size, _):
        if address == CODE + 0x72A2:
            sp = uc.reg_read(UC_X86_REG_SP)
            uc.reg_write(UC_X86_REG_AX, sim.remaining)
            uc.reg_write(UC_X86_REG_DX, 0)
            uc.reg_write(UC_X86_REG_IP, vm.read(sp, "H"))
            uc.reg_write(UC_X86_REG_SP, sp + 2)
        else:
            bp = uc.reg_read(UC_X86_REG_BP)
            sim.result = vm.read(bp - 4, "I")
            uc.reg_write(UC_X86_REG_IP, RETURN)

    for ip in (0x72A2, 0x2A3B):
        vm.vm.hook_add(UC_HOOK_CODE, geometry_hook, begin=CODE + ip, end=CODE + ip)
    vm.write(STACK_TOP + 2, "H", 1)
    for ticks in range(1601):
        sim.remaining = ticks
        vm._run(0x29BA)
        expected = 89 * max(0, min(1000, ticks - 300)) // 1000
        assert sim.result == expected, (ticks, sim.result, expected)
    print("1,601 native bar offsets match the browser motion")

    # Stop before drawing and use the original counter-reading code at 2b30.
    def flash_hook(uc, _address, _size, _):
        sim.result = uc.reg_read(UC_X86_REG_DX)
        uc.reg_write(UC_X86_REG_IP, RETURN)

    vm.vm.reg_write(UC_X86_REG_BP, 0xF000)
    vm.vm.hook_add(UC_HOOK_CODE, flash_hook, begin=CODE + 0x4E06, end=CODE + 0x4E06)
    checks = 0
    for since in (0, 25, 95, 128, 255):
        for tick in range(since, since + 384):
            vm.write(0xDF22, "I", tick)
            vm.write(0xE8A8, "I", since)
            vm._run(0x4DDC)
            assert sim.result == int(tick - since > 100 and (tick & 0x78) == 0)
            checks += 1
    print(f"{checks:,} native idle-flash ticks match the threshold and duty cycle")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("dll", type=Path)
    dll = parser.parse_args().dll.read_bytes()
    if sha256(dll).hexdigest() != WINDOWS_CD_DLL:
        parser.error("requires the verified Windows CD NWO.DLL")
    check(dll)
