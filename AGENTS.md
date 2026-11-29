# No World Order: coding agent guide

This repository contains a local browser player and reverse-engineering notes
for the Windows CD edition of *No World Order*. Optimize for faithful playback
and small, reviewable changes, not a full Win16 emulator.

## Where to work

- `play.py` and `Play.cmd` are the supported entry points. The Python server and
  decoder live under `tools/`; the browser UI is in `tools/sample_browser_ui/`.
  Keep normal playback on Python 3.10+ without extra packages or a frontend
  build. The browser-only player adds a JavaScript service worker in `web/`;
  `tools/build_web.py` stages a static site. Ghidra and native reference tools
  are optional research dependencies.
- Start fidelity work with [the original design](docs/original-design.md) and
  [known limits](docs/status.md). Cite the tested binary fingerprint and
  routine offset or reproducible observation. Distinguish disassembly-backed
  findings, runtime observations, and inference. Start with stock Ghidra;
  change import definitions only to address an observed problem.
- Preserve gapless playback. Mix and preset changes apply at sample
  boundaries; explicit blue transport skips can interrupt the current sample.
  The title and editor share playback with the sample browser. Do not
  restart playback on view changes or require autoplay to be allowed.
  Use **chunk** for the on-disk audio unit. Exact Win16 startup and legacy
  reduced-quality audio modes are out of scope.

## Validate the change

- Use `git diff --check` for every change. For code, run
  `python3 -m unittest discover -s tests`; it needs no original media.
- For playback or interaction changes, use
  `tests/browser/check-native-controls.sh --game-dir /path/to/owned/files`
  on Linux with Chrome. If the change affects autoplay, also use
  `NWO_SMOKE_MODE=allowed`. Follow [the release checklist](docs/releasing.md)
  to test an extracted ZIP. Report which checks actually ran and what was
  unavailable; do not infer native Windows or macOS results from Linux.
- Keep validation local and proportionate. The only approved GitHub Actions
  use is [Pages deployment](docs/web-player.md) on a designated stable release.
  Do not add push, pull-request, schedule, or CI workflows. Making a release
  public or changing repository visibility requires explicit direction. Never
  add a remote without direction.

## Keep original files local

- Use owned, matching Windows CD files read-only; see
  [the player guide](docs/player.md) for fingerprints. Do not weaken media
  verification, serve raw original files, or bind the player beyond loopback.
- Never commit original game or Windows files, extracted audio or art, raw
  traces, or Ghidra projects. The two reviewed annotated code listings in
  `analysis/disassembly/` are tracked research. Keep other generated files
  local. Follow [the comparison procedure](docs/disassembly.md) when
  refreshing a listing.
- Keep the release packager's explicit allowlist; the player ZIP excludes
  the listings as well as original media.
