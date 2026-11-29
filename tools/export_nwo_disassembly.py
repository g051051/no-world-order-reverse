#!/usr/bin/env python3
"""Generate complete annotated code listings from the original Windows CD files."""

import argparse
from hashlib import sha256
from pathlib import Path
import re
from struct import unpack_from
from subprocess import check_output, run
from tempfile import TemporaryDirectory

from nwo_art import WINDOWS_CD_EXE
from nwo_catalog import ne_segment
from reference_plans import WINDOWS_CD_DLL

ROOT = Path(__file__).resolve().parents[1]
NOTES = ROOT / "analysis/disassembly-notes.tsv"
MODULES = {"NWO.EXE": WINDOWS_CD_EXE, "NWO.DLL": WINDOWS_CD_DLL}


def read_notes():
    notes = {name: {} for name in MODULES}
    for line in NOTES.read_text().splitlines():
        if not line or line.startswith("#"):
            continue
        name, offset, status, comment = line.split("\t", 3)
        notes[name][int(offset, 16)] = f"[{status}] {comment}"
    return notes


def code_indices(dll):
    ne = unpack_from("<I", dll, 0x3c)[0]
    count, = unpack_from("<H", dll, ne + 0x1c)
    table, = unpack_from("<H", dll, ne + 0x22)
    return [i + 1 for i in range(count)
            if not unpack_from("<H", dll, ne + table + i * 8 + 4)[0] & 1]


def export_linear(name, original, output, scratch, notes):
    with output.open("w") as listing:
        print(f"; {name} | SHA-256 {sha256(original).hexdigest()}", file=listing)
        print("; Raw linear fallback. This includes intra-segment data decoded as if it were code.", file=listing)
        print("; Prefer the companion Ghidra listing for recovered instruction boundaries.", file=listing)
        for index in code_indices(original):
            segment = ne_segment(original, index)
            blob = scratch / f"{name}.{index}.bin"
            blob.write_bytes(segment)
            print(f"\n; CODE SEGMENT {index} | +0000..+{len(segment) - 1:04x} ({len(segment)} bytes)", file=listing)
            # Restart decoding at the curated landmarks so instructions after an
            # inline table do not inherit a shifted boundary from the table.
            landmarks = notes if index == 1 else {}
            points = sorted({0, len(segment), *landmarks})
            if points[-1] != len(segment):
                raise ValueError(f"annotation beyond end of {name} segment {index}")
            for start, end in zip(points, points[1:]):
                if start in landmarks:
                    print(f"\n; {name} +{start:04X} {landmarks[start]}", file=listing)
                text = check_output(
                    ["objdump", "-D", "-z", "-b", "binary", "-m", "i386", "-M", "intel,addr16,data16",
                     f"--start-address={start}", f"--stop-address={end}", blob], text=True,
                )
                for line in text.splitlines():
                    if re.match(r"^\s*[0-9a-f]+:", line):
                        print(line, file=listing)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("game_dir", type=Path)
    parser.add_argument("--output", type=Path, default=ROOT / "evidence/disassembly")
    parser.add_argument("--pseudocode", action="store_true", help="also export C-like pseudocode for recovered code functions")
    args = parser.parse_args()
    game_dir = args.game_dir.resolve()
    output = args.output.resolve()
    originals = {name: (game_dir / name).read_bytes() for name in MODULES}
    for name, digest in MODULES.items():
        if sha256(originals[name]).hexdigest() != digest:
            parser.error(f"{name} does not match the Windows CD build used by the comments")
    output.mkdir(parents=True, exist_ok=True)
    notes = read_notes()
    with TemporaryDirectory(prefix="nwo-disassembly-") as temp:
        scratch = Path(temp)
        command = [
            ROOT / "tools/ghidra-headless", scratch, "NwoListing",
            "-import", *(game_dir / name for name in MODULES),
            "-analysisTimeoutPerFile", "60", "-scriptPath", ROOT / "ghidra-scripts",
            "-postScript", "ExportNwoListing.java", output, NOTES,
        ]
        if args.pseudocode:
            command.extend(["-postScript", "ExportNwoPseudocode.java", scratch, NOTES])
        with (output / "ghidra-export.log").open("w") as log:
            run(command, stdout=log, stderr=log, check=True)
        for name, original in originals.items():
            path = output / f"{name}.asm"
            text = path.read_text()
            count = sum(len(ne_segment(original, index)) for index in code_indices(original))
            if not re.search(rf"^; \d+ code block\(s\), {count} bytes covered,", text, re.M):
                raise RuntimeError(f"Ghidra export did not cover the complete code for {name}")
            expected = {f"; {name} +{i:04X} " for i in notes[name]}
            actual = set(re.findall(rf"^; {re.escape(name)} \+[0-9A-F]+ ", text, re.M))
            if not expected <= actual:
                raise RuntimeError(f"Ghidra omitted annotations: {sorted(expected - actual)}")
            export_linear(name, original, output / f"{name}.linear.asm", scratch, notes[name])
            print(path)
            print(output / f"{name}.linear.asm")
            if args.pseudocode:
                pseudo_path = output / f"{name}.pseudo.c"
                staged = scratch / pseudo_path.name
                pseudo = staged.read_text()
                if not re.search(r"^/\* Functions: [1-9]\d* discovered, [1-9]\d* emitted,", pseudo, re.M):
                    raise RuntimeError(f"Pseudocode export incomplete for {name}")
                pseudo_path.write_text(pseudo)
                print(pseudo_path)


if __name__ == "__main__":
    main()
