#!/usr/bin/env python3
"""Compare the Python decoder with the original Win16 stereo decode loop."""
import argparse
from pathlib import Path
import struct

from unicorn import Uc, UC_ARCH_X86, UC_MODE_16, UC_HOOK_CODE
from unicorn.x86_const import (UC_X86_REG_CS, UC_X86_REG_DS, UC_X86_REG_ES,
                              UC_X86_REG_SS, UC_X86_REG_SP)
from decode_snd import StereoDecoder
from nwo_catalog import BLOCK_BYTES, BLOCKS_PER_CHUNK, FRAMES_PER_BLOCK, ne_segment, read_catalog


def original_decode(dll, blocks):
    """Run one function fragment, with no OS imports or I/O emulation."""
    count = len(blocks)
    frames = count * FRAMES_PER_BLOCK
    if not 1 <= count <= 128:
        raise ValueError("test run must fit one 16-bit segment")
    vm = Uc(UC_ARCH_X86, UC_MODE_16)
    vm.mem_map(0x10000, 0x10000)  # code
    vm.mem_map(0x20000, 0x10000)  # DLL's automatic data segment
    vm.mem_map(0x40000, 0x30000)  # input, output, stack
    vm.mem_write(0x10000, ne_segment(dll, 1))
    vm.mem_write(0x20000, ne_segment(dll, 3))
    vm.mem_write(0x40000, b''.join(blocks))
    for reg, value in ((UC_X86_REG_CS, 0x1000), (UC_X86_REG_DS, 0x2000),
                       (UC_X86_REG_ES, 0x4000), (UC_X86_REG_SS, 0x6000),
                       (UC_X86_REG_SP, 0xff00)):
        vm.reg_write(reg, value)
    def write(fmt, offset, *values):
        vm.mem_write(0x20000 + offset, struct.pack('<' + fmt, *values))

    # Compressed end pointer, input cursor, input selector, and output cursor.
    write('5H', 0xebd2, count*BLOCK_BYTES, 0x4000, 0, 0x4000, 0)
    # Output selector, paired-plane selector, frame cursor and histories.
    write('7H', 0xebdc, 0x5000, 0, 0, 0, 0, 0, 0)
    write('5B', 0xebf0, 0, 0, 0, 4, 0)  # stereo, 16 bit, full rate, mode 0
    write('I', 0xf650, frames)
    vm.mem_write(0x6ff00, struct.pack('<HI', 0, frames*4))
    finished = False

    def guard(engine, address, _size, _context):
        nonlocal finished
        if address == 0x18d1c:
            finished = True
            engine.emu_stop()
        elif not 0x17ae0 <= address <= 0x17d57:
            raise RuntimeError(f'Decoder escaped its unshifted branch: {address:#x}')

    vm.hook_add(UC_HOOK_CODE, guard)
    vm.emu_start(0x17ae0, 0x18d20, count=3_000_000)
    if not finished or struct.unpack('<H', vm.mem_read(0x2ebda, 2))[0] != frames*4:
        raise RuntimeError('Original decoder did not produce the expected output length')
    return bytes(vm.mem_read(0x50000, frames*4))


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('dll', type=Path)
    p.add_argument('snd', type=Path)
    args = p.parse_args()
    dll = args.dll.read_bytes()
    with args.snd.open('rb') as snd:
        total = snd.seek(0, 2) // BLOCK_BYTES
        normal, alternate = read_catalog(dll, total * BLOCK_BYTES)
        cases = [(0, 32), (1000, 48), (total//2, 48), (total-64, 64)]
        cases += [(entry.chunk*BLOCKS_PER_CHUNK, 48) for entry in (normal[0], normal[-1], alternate[0])]
        for start, count in cases:
            snd.seek(start * BLOCK_BYTES)
            blocks = [snd.read(BLOCK_BYTES) for _ in range(count)]
            decoder = StereoDecoder()
            expected = original_decode(dll, blocks)
            actual = b''.join(decoder.decode(block) for block in blocks)
            if expected != actual:
                sample = next(i//2 for i,(a,b) in enumerate(zip(expected,actual)) if a != b)
                raise RuntimeError(f'Block {start}: mismatch at sample {sample}: '
                                   f'{struct.unpack_from("<h", expected, 2*sample)[0]} vs '
                                   f'{struct.unpack_from("<h", actual, 2*sample)[0]}')
            print(f'Block {start:,}, {count} blocks: {len(actual):,} PCM bytes match')


if __name__ == '__main__':
    main()
