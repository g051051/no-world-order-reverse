#!/usr/bin/env python3
"""Trace Swarm and Warp geometry from the original DLL without a Windows display."""

import argparse
from hashlib import sha256
import json
from pathlib import Path
from struct import pack
from subprocess import check_output
from tempfile import TemporaryDirectory

from unicorn import UC_HOOK_CODE
from unicorn.x86_const import UC_X86_REG_AX, UC_X86_REG_ES, UC_X86_REG_IP, UC_X86_REG_SP

from reference_plans import WINDOWS_CD_DLL
from trace_original_selector import CODE, OriginalSelector, Settings

WIDTH, HEIGHT = 640, 480
UI = Path(__file__).resolve().with_name("sample_browser_ui")
FRAME_READY = 0xDF14


class VideoReference(OriginalSelector):
    """Execute particle initialization and motion, replacing only drawing calls."""

    def __init__(self, dll, effect, seed, x, y):
        super().__init__(dll, Settings(), seed)
        self.effect = effect
        self.vm.mem_map(0x30000, 0x10000)
        self.vm.mem_write(0x30000, pack("<4h", 0, 0, WIDTH, HEIGHT))
        self.write(0xD1A0, "H", 0x3000)
        self.write(0x1170, "4h", 0, 0, HEIGHT, WIDTH)
        self.write(0xF6F6, "2h", y, x)
        self.rects = []
        self.previous = (x, y)
        self.vm.hook_add(UC_HOOK_CODE, self._draw)
        self._run(0x1430 if effect == "swarm" else 0x1BEA)

    def _draw(self, vm, address, _size, _user_data):
        ip = address - CODE
        if ip == 0x1E46:
            vm.reg_write(UC_X86_REG_ES, 0x3000)  # replace relocated window bounds
            return
        if ip not in (0x1442, 0x1448, 0x1BF8, 0x1BFE, 0x2007):
            return
        sp = vm.reg_read(UC_X86_REG_SP)
        if ip == 0x2007:
            bottom, right, top, left, colors = [self.read(sp + k * 2, "h") for k in range(5)]
            colors &= 0xffff
            rgb = [self.read(colors + 0xE + 2 * k, "H") >> 8 for k in range(3)]
            self.rects.append([left, top, right - left, bottom - top, *rgb])
        vm.reg_write(UC_X86_REG_AX, 0)
        vm.reg_write(UC_X86_REG_SP, sp + {0x1442: 8, 0x1448: 2, 0x1BF8: 8, 0x1BFE: 2, 0x2007: 12}[ip])
        vm.reg_write(UC_X86_REG_IP, ip + 5)

    def frame(self, x, y):
        old_x, old_y = self.previous
        self.previous = (x, y)
        self.write(0xF6F6, "2h", y, x)
        self.write(0xF63C, "2h", y - old_y, x - old_x)
        self.write(FRAME_READY, "H", 0)
        # Time 0 keeps the final drawing phase from running. This advances
        # geometry once, not the full native timer/repaint sequence.
        self.rects = []
        self._run(0x16A8 if self.effect == "swarm" else 0x1E14)
        if self.effect == "swarm":
            for i in range(48):
                row = 0xD454 + i * 0x38
                x1, y1 = [self.read(row + k, "h") for k in (0x30, 0x32)]
                rgb = [self.read(row + k, "H") >> 8 for k in (0x22, 0x24, 0x26)]
                self.rects.append([x1, y1, 3, 3, *rgb])
        return self.rects


def pointer_path(frames):
    angles = [(320, 240), (499, 0), (0, 479), (639, 479), (639, 0), (213, 173)]
    return [angles[frame // 25 % len(angles)] for frame in range(frames)]


def check_browser_model(effect, seed, path, expected, interpreter):
    name = effect.title() + "Effect"
    trailer = f"""
const model = new {name}({seed}, 320, 240);
const rows = {json.dumps(path)}.map(([x, y]) => model.advance(x, y));
print(JSON.stringify(rows));
"""
    with TemporaryDirectory(prefix="nwo-video-") as temp:
        script = Path(temp) / "test.js"
        script.write_text((UI / "video.js").read_text() + trailer)
        actual = json.loads(check_output([interpreter, script], text=True))
    for frame, (native, browser) in enumerate(zip(expected, actual)):
        if native != browser:
            match = next(((a, b) for a, b in zip(native, browser) if a != b), None)
            raise RuntimeError(f"{effect}, seed {seed}, frame {frame}: "
                               f"{len(native)} native, {len(browser)} browser rectangles; first difference: {match}")
    if len(expected) != len(actual):
        raise RuntimeError(f"expected {len(expected)} frames, got {len(actual)}")
    print(f"{effect}, seed {seed}: {len(actual)} frames and {sum(map(len, actual))} rectangles match")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("dll", type=Path)
    parser.add_argument("effect", choices=("swarm", "warp"))
    parser.add_argument("--frames", type=int, default=10)
    parser.add_argument("--seed", type=int, default=1)
    parser.add_argument("--check-browser", metavar="GJS",
                        help="compare the pure browser model using the gjs JavaScript interpreter")
    args = parser.parse_args()
    dll = args.dll.read_bytes()
    if sha256(dll).hexdigest() != WINDOWS_CD_DLL:
        parser.error("requires the verified Windows CD NWO.DLL")
    if not 1 <= args.frames <= 600:
        parser.error("--frames must be in 1..600")
    vm = VideoReference(dll, args.effect, args.seed, WIDTH // 2, HEIGHT // 2)
    path = pointer_path(args.frames)
    if args.check_browser:
        check_browser_model(args.effect, args.seed, path, [vm.frame(*xy) for xy in path], args.check_browser)
    else:
        for frame, (x, y) in enumerate(path):
            print(json.dumps({"frame": frame, "pointer": [x, y], "rectangles": vm.frame(x, y)}))


if __name__ == "__main__":
    main()
