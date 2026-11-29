#!/usr/bin/env python3
"""Verify the Win16 queue, Help and repaint timing branches in isolation."""

import argparse
from hashlib import sha256
from pathlib import Path
from types import SimpleNamespace

from unicorn import UC_HOOK_CODE
from unicorn.x86_const import (UC_X86_REG_AX, UC_X86_REG_BP, UC_X86_REG_DI, UC_X86_REG_DX,
                              UC_X86_REG_IP, UC_X86_REG_SP)

from decode_snd import RATE
from nwo_help import SpokenHelp
from reference_plans import WINDOWS_CD_DLL
from trace_original_selector import CODE, RETURN, OriginalSelector, Settings

RING_POINTERS = 0xECF6
BLOCKS = 60
BLOCK_FRAMES = 1890
TICK_FRAMES = 378


def hook(vm, ip, action):
    def intercept(engine, _address, _size, _unused):
        action(engine)
    vm.vm.hook_add(UC_HOOK_CODE, intercept, begin=CODE + ip, end=CODE + ip)


def near_return(vm, engine, ax=0, dx=0):
    sp = engine.reg_read(UC_X86_REG_SP)
    engine.reg_write(UC_X86_REG_AX, ax)
    engine.reg_write(UC_X86_REG_DX, dx)
    engine.reg_write(UC_X86_REG_IP, vm.read(sp, "H"))
    engine.reg_write(UC_X86_REG_SP, sp + 2)


def check_queue(dll):
    vm = OriginalSelector(dll, Settings())
    for i in range(BLOCKS):
        vm.write(RING_POINTERS + i * 4, "2H", 0x5000 + 32 * i, 0x2000)
    count = 0
    for queued in range(BLOCKS + 1):
        for i in range(BLOCKS):
            vm.write(0x5010 + 32 * i, "H", int(i >= queued))
        for partial, remaining in ((0, 0), (1200, 0), (1000, 0x4387A), (1889, 557)):
            vm.write(0xEBFA, "I", partial)
            vm.write(0xF650, "I", remaining)
            vm._run(0x72A2)
            actual = vm.vm.reg_read(UC_X86_REG_AX) | vm.vm.reg_read(UC_X86_REG_DX) << 16
            assert actual == (queued * BLOCK_FRAMES + partial + remaining) // TICK_FRAMES
            count += 1

    # Stop immediately before the waveOut pump. Count calls to the erase
    # and selector routines; no OS or decoding code is needed for this gate.
    called = []
    for address, label in ((0x29BA, "erase"), (0x39F4, "select"), (0x72A2, "queued"),
                           (0x780A, "stage PCM")):
        def fake(engine, label=label):
            called.append(label)
            near_return(vm, engine)
        hook(vm, address, fake)
    hook(vm, 0x4965, lambda engine: engine.reg_write(UC_X86_REG_IP, RETURN))

    for remaining in (0, 1, 377, 378, 1889, 1890):
        for busy in (0, 1):
            vm.write(0x12B4, "H", 2)  # Editor screen
            vm.write(0x12BC, "H", 1)  # playing
            vm.write(0xF64E, "H", busy)
            vm.write(0xF650, "I", remaining)
            vm.write(0xE8D6, "H", 1)
            called.clear()
            vm._run(0x47EC)
            ready = remaining == 0 and not busy
            expected = ["erase", "select", "queued", "stage PCM"] if ready else []
            assert called == expected
            assert vm.read(0xE8D6, "H") == (not ready)
            count += 1
    return count


def check_repaint(dll):
    vm = OriginalSelector(dll, Settings())
    events = []
    for mode, start, draw, done, minimum in (
        ("swarm", 0x1ACB, 0x1AEA, 0x1BE5, 5),
        ("warp", 0x203D, 0x205C, 0x2172, 3),
    ):
        def repaint(engine, mode=mode):
            events.append(mode)
            engine.reg_write(UC_X86_REG_IP, RETURN)

        hook(vm, draw, repaint)
        hook(vm, done, lambda engine: engine.reg_write(UC_X86_REG_IP, RETURN))
        for elapsed in range(16):
            vm.write(0xDF22, "I", 4439 + elapsed)
            vm.write(0xDF10, "I", 4439)
            before = len(events)
            vm._run(start)
            assert len(events) - before == int(elapsed >= minimum), (mode, elapsed)
    return 32


def check_help_start(dll):
    vm = OriginalSelector(dll, Settings())
    hook(vm, 0x4A1C, lambda engine: engine.reg_write(UC_X86_REG_IP, RETURN))
    bp = 0xFA00
    vm.vm.reg_write(UC_X86_REG_BP, bp)
    vm.write(bp - 8, "H", 1)
    cases = 0
    for elapsed in (-1, 0, 1, 19, 20, 21, 100):
        for speaking in (False, True):
            vm.write(0xDF22, "I", 1000 + elapsed)
            vm.write(0xE85A, "I", 1000)
            vm.write(0xE8A0, "H", 0)
            vm.write(0xE8A2, "H", 1)
            vm.write(0xE8A4, "H", 0)
            vm.write(0xE8D8, "H", int(speaking))
            vm._run(0x49BD)
            # Future captions never start early. During Help a late poll
            # still starts the narration script for the due clip.
            assert vm.read(0xE8A4, "H") == int(elapsed >= 0 and (elapsed < 20 or speaking))
            cases += 1
    return cases


def check_credits(dll):
    help_data = SpokenHelp(dll, 26)
    entries = [SimpleNamespace(frames=20 * RATE)] * 26
    checked = 0
    for count in range(1, 6):
        vm = OriginalSelector(dll, Settings())
        vm.vm.reg_write(UC_X86_REG_BP, 0xFA00)
        vm.vm.reg_write(UC_X86_REG_DI, 0x12B4)
        vm.write(0xF706, "H", count)
        for ip in (0x5F0F, 0x4C10):
            hook(vm, ip, lambda engine: engine.reg_write(UC_X86_REG_IP, RETURN))
        if count < 5:
            vm._run(0x5EEF)
        points = [item for item in help_data.demonstration("credits", count, entries)[2]["events"]
                  if item["action"] == "point"]
        for column, event in enumerate(points):
            wait = vm.read(0xCE8B + 5 * column, "B")
            vm.write(0xE8B8, "H", 0xCE8C + 5 * column)
            vm._run(0x4BCA)
            assert event["column"] == vm.read(0x12B8, "H")
            assert event["at"] == wait / 10
            checked += 1
    return checked


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("dll", type=Path)
    dll = parser.parse_args().dll.read_bytes()
    if sha256(dll).hexdigest() != WINDOWS_CD_DLL:
        parser.error("requires the verified Windows CD NWO.DLL")
    print(f"{check_queue(dll)} queue checks, {check_repaint(dll)} repaint checks, "
          f"{check_help_start(dll)} Help clock checks and {check_credits(dll)} Credits cues match the original")


if __name__ == "__main__":
    main()
