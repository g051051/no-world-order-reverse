# Annotated Windows CD disassembly

This deliverable covers the machine code in **both** `NWO.EXE` and
`NWO.DLL`. The EXE is a Win16 launcher; its named import `NWO:_go`
hands off to the DLL, which contains the editor, selector, visualization,
and audio engine. The listings are not recovered source and are not
intended to reassemble.

| Binary | Executable NE segments | Covered bytes | Recovered instructions | Unclassified bytes |
| --- | ---: | ---: | ---: | ---: |
| NWO.EXE | 1 | 1,900 | 843 | 0 |
| NWO.DLL | 1 | 36,657 | 13,066 | 2 |

Numbers are from a fresh Ghidra 12.2 import and analysis (with verified runtime entries, indirect display branches, and the multimedia callback explicitly seeded) of the
fingerprinted Windows CD binaries. All addresses in the hand notes are
near offsets within the first code segment. For example, `DLL +29BA`
is the Ghidra location `1000:29ba`. Ghidra labels are automatic, not
original source symbols. **VERIFIED** notes identify work traced from
the binaries or checked in isolation. **STRUCTURE** notes label
observed boundaries or operations without claiming complete semantics.
The coverage count distinguishes known instructions and data from unclaimed
runs of `00h` and `90h`, which are displayed as fill rather than
disassembled as code. Classification says what bytes look like in context,
not that every routine or data field has a known purpose.

The final gap review started with 372 unclassified bytes. It identified
runtime prologues, failure and return fragments, the six-word display jump
table at DLL +568E, and four header words following the `CDD` signature
(their meanings are still unknown). The only bytes still marked unclassified are DLL +8F2E–+8F2F. With the
following zero byte, `CA 02 00` decodes as `RETF 2`, but there is no
established entry or caller. The bytes are not promoted to code solely
because they can be decoded.

## Read the listings

- [NWO.EXE annotated listing](../analysis/disassembly/NWO.EXE.asm)
- [NWO.DLL annotated listing](../analysis/disassembly/NWO.DLL.asm)

These research listings cover executable code segments, not bitmap
resources, audio, or the complete binary files. They're tracked in Git but
not included in the downloadable player ZIP.

## Regenerate and compare

With the local [Ghidra toolchain](toolchain.md) and GNU objdump available:

```sh
python3 tools/export_nwo_disassembly.py ~/nwo-staging/game
```

The tool checks both SHA-256 fingerprints, runs a fresh headless NE
import, and generates these files in `evidence/disassembly/`:

- `NWO.EXE.asm` and `NWO.DLL.asm`: recovered instructions, code/data
  boundaries, labels, and the hand annotations from
  `analysis/disassembly-notes.tsv`. Every code-segment byte is either
  represented by a defined listing item or accounted for by a range.
- `NWO.EXE.linear.asm` and `NWO.DLL.linear.asm`: independent raw
  segment disassembly. This is useful when Ghidra leaves a gap, but
  embedded data may decode as false instructions. Decode restarts at
  the annotated anchors to avoid carrying misalignment across them.
- `ghidra-export.log`: import and coverage provenance.

Use `--output DIR` for a different destination. The stock NE loader
applies its fixups in the Ghidra view; the linear view shows unrelocated
operands. Neither listing disassembles bitmap resources, original
audio, non-executable data segments, or Windows system DLLs. To compare
with the checked-in listings, strip trailing spaces and tabs from the
generated annotated files. For example, from the repository root:

```sh
for name in NWO.EXE NWO.DLL; do
  sed 's/[[:blank:]]*$//' "evidence/disassembly/$name.asm" |
    diff -u "analysis/disassembly/$name.asm" -
done
```

The raw linear listings, generated pseudocode, and exporter logs are local
research outputs and are not tracked.

## Reading by subsystem

For an end-to-end map of the program, start with the [original design and implementation](original-design.md). For control flow in a more readable form, see [pseudocode](pseudocode.md).

| Question | First address | Analysis |
| --- | --- | --- |
| How do keyboard and transport gestures work? | DLL +2BC0, +4FD0, +5FFC | [Original design and timing](original-design.md) |
| How are settings stored? | DLL +5E24, +69D0, +6BC0, +6CCA | [Settings memory](original-design.md#settings-memory) |
| What starts the game? | EXE +0018, +0760; DLL +2176 | [Imports](initial-findings.md) |
| Where does it choose the next sample? | DLL +39F4, +3A6C, +401E | [Selector](selector-reference.md) |
| How does editing show a range or pending change? | DLL +2D4E, +29BA, +4DDC | [Editor cues](editor-cues.md) |
| How does the spoken demo run? | DLL +4A20, +666C | [Spoken Help](spoken-help.md) |
| How do Swarm and Warp move? | DLL +1430, +1BEA | [Video effects](video-effects.md) |
| How does it find and decode a sample? | DLL +7820, +79A6, +7B3E | [Audio storage](audio-storage.md) |
