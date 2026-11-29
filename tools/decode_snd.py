#!/usr/bin/env python3
"""Decode a block-aligned excerpt using the DLL's unshifted stereo PCM path."""

import argparse
from contextlib import nullcontext
from pathlib import Path
import struct
import sys
import wave

from nwo_catalog import BLOCK_BYTES, BLOCKS_PER_CHUNK, FRAMES_PER_BLOCK, read_catalog
RATE = 37_800
COEFFICIENTS = ((0, 0), (240, 0), (460, -208), (392, -220))


def signed16(n):
    return ((n + 32768) & 0xffff) - 32768


class StereoDecoder:
    """Predictor history is carried across blocks, initially zero."""

    def __init__(self):
        self.history = [(0, 0), (0, 0)]

    def decode(self, block):
        if len(block) != BLOCK_BYTES:
            raise ValueError("expected a complete 116-byte block")
        samples = []
        for pair in (0, 2):
            for frame in range(28):
                for ch in (0, 1):
                    parameter = block[pair + ch]
                    shift = (8 - (parameter & 0x0f)) & 31
                    c1, c2 = COEFFICIENTS[(parameter >> 4) & 3]
                    x = block[4 + pair + frame * 4 + ch]
                    x = x if x < 128 else x - 256
                    recent, older = self.history[ch]
                    # The DLL shifts AX, then sign-extends it before prediction.
                    excitation = signed16(x << shift)
                    y = excitation + ((c1 * recent + c2 * older) >> 8)
                    y = max(-32768, min(32767, y))
                    self.history[ch] = y, recent
                    samples.append(y)
        return struct.pack("<112h", *samples)


def write_wav(src, dst, start, frames):
    """Write exactly the requested frames, without materializing a full source file."""
    src.seek(start * BLOCK_BYTES)
    decoder = StereoDecoder()
    with wave.open(dst, "wb") as out:
        out.setparams((2, 2, RATE, frames, "NONE", "not compressed"))
        left = frames
        while left > 0:
            pcm = decoder.decode(src.read(BLOCK_BYTES))
            out.writeframesraw(pcm[:min(left, FRAMES_PER_BLOCK)*4])
            left -= FRAMES_PER_BLOCK


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("input", type=Path)
    parser.add_argument("output", type=Path, help="new WAV file or - to stream WAV to stdout")
    parser.add_argument("--start-block", type=int)
    parser.add_argument("--blocks", type=int)
    parser.add_argument("--dll", type=Path, help="companion NWO.DLL for catalog-based extraction")
    table = parser.add_mutually_exclusive_group()
    table.add_argument("--segment", type=int, help="zero-based normal-table index")
    table.add_argument("--alternate", type=int, help="zero-based alternate-table index")
    args = parser.parse_args()
    with args.input.open("rb") as src:
        src.seek(0, 2)
        size = src.tell()
        if size % BLOCK_BYTES:
            parser.error("input size is not a multiple of 116 bytes")
        if args.segment is not None or args.alternate is not None:
            if args.dll is None or args.start_block is not None or args.blocks is not None:
                parser.error("indexed extraction needs --dll and no block arguments")
            try:
                normal, alternate = read_catalog(args.dll.read_bytes(), size)
            except ValueError as exc:
                parser.error(str(exc))
            entries, index = ((normal, args.segment) if args.segment is not None
                              else (alternate, args.alternate))
            if not 0 <= index < len(entries):
                parser.error(f"index must be in 0..{len(entries) - 1}")
            entry = entries[index]
            start, frames = entry.chunk * BLOCKS_PER_CHUNK, entry.frames
        else:
            if args.dll is not None:
                parser.error("--dll is only needed with --segment or --alternate")
            start = args.start_block if args.start_block is not None else 0
            blocks = args.blocks if args.blocks is not None else 180
            if start < 0 or blocks <= 0:
                parser.error("need a nonnegative start block and a positive block count")
            frames = blocks * FRAMES_PER_BLOCK

        blocks = (frames + FRAMES_PER_BLOCK - 1) // FRAMES_PER_BLOCK
        if (start + blocks) * BLOCK_BYTES > size:
            parser.error("requested block range is out of bounds")
        target = (nullcontext(sys.stdout.buffer) if str(args.output) == "-"
                  else args.output.open("xb"))
        with target as dst:
            write_wav(src, dst, start, frames)


if __name__ == "__main__":
    main()
