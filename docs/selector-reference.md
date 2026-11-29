# Browser selector and Win16 reference

The browser ports the Windows CD selector to JavaScript. The local DLL
supplies catalog, curve, and script data, but the browser does not execute
Win16 instructions. The port uses the original recent-sample thresholds,
two candidate stages, preview reuse, theme skips, and shared random generator.

## Live behavior

Each live response supplies an in-memory snapshot of the selector's
history, cursor, preview, and random state. An explicit theme skip uses the
currently audible sample's snapshot. An ordinary settings edit instead
uses the last committed snapshot, which can include prefetched audio.
This lets a replacement branch be prepared without advancing the selector
twice. The browser schedules audio transitions but does not replicate the
original Windows timer or waveout buffer timing.

## Isolated Win16 research tools

The optional research tools map the fingerprinted DLL's code and automatic
data segments into an isolated Unicorn x86 instance. They run table
initialization at 37a6 and normal selection at 39f4, including Program,
Direction, preview, history, Form, both candidate stages, and the shared
seeded generator. They use editor input records and bypass the poll entry
4a20. They do not start Windows or exercise the native input, display, or
audio devices. Users of the browser player do not need Unicorn.

With Unicorn installed, run these from the checkout. If it is unpacked
locally instead, set `PYTHONPATH=work/unicorn-2.1.4` as appropriate.

```sh
python3 tools/trace_original_selector.py ~/nwo-staging/game/NWO.DLL \
  --steps 12 --tempo 2 --tempo-slack 0 --mood 3 --mood-slack 0 --mix 0
python3 tools/compare_original_selector.py ~/nwo-staging/game/NWO.DLL
python3 tools/check_portable_selector.py ~/nwo-staging/game/NWO.DLL
```

The trace emits committed and preview sample IDs, script cursor, selection
scores, and random state. The branch check compares 600 steps and repeated
queries against a continuous DLL instance, varying controls and testing both
theme skips. The portable selector check compares 5,262 fixed steps and
15,000 steps with live controls and skips, including selection scores,
cursor, fraction, and RNG state. For example, TR-I with exact Fast, Sad,
and Karaoke selects sample 454 at zero-based step 3 in the original and
the browser.
