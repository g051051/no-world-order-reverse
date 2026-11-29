# Contributing and reporting issues

## Report a player problem

Include the release version or commit, operating system, Python version,
browser version, and the shortest steps that reproduce the issue. Run
`play.py --check` with the Python command for your system and include its
output after removing any private paths. For playback differences, specify
the Program, relevant presets, and, if known, the sample or control. Separate
what you heard or saw in the original Windows program from what the web
player did.

Do not upload original files, screenshots containing original graphics,
music clips, media dumps, or generated disassembly as issue attachments.
Offsets, file hashes, and a description are enough to start.

## Work on the project

- `play.py` and `Play.cmd` are the supported player entry points.
- `tools/` contains the Python player, analysis tools, and browser frontend
  (`tools/sample_browser_ui/`).
- `docs/` and `analysis/` hold written findings and disassembly annotations.
  `ghidra-scripts/` contains helper scripts for generating the local listings.
- `tests/` contains the unit tests and optional browser smoke checks.

From the repository root run `python3 -m unittest discover -s tests` (on
Windows, use `py -3` or `python` instead of `python3`). The unit tests do not
require game files. To validate with your own media, follow the
[release checks](docs/releasing.md). Keep tests proportionate to the change.
When reporting reverse-engineering findings, identify the tested build and
which parts you observed, inferred, or could not verify.

Keep original files outside Git, even in private forks. The ignored
`game/` folder is convenient for a local install; alternatively use
`--game-dir`. Do not commit game or Windows system files, extracted audio or
art, Ghidra projects, or personal workspace details. Keep generated research
outputs local except for the two reviewed
[annotated code listings](docs/disassembly.md).
