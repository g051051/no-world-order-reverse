# Portable selector and Win16 reference

The default browser ports the Windows CD selector in Python. The local
DLL supplies catalog, curve, and script data, but no Win16 instructions
execute in the default player. The port uses the original recent-sample
thresholds, two candidate stages, preview reuse, theme skips and shared
random generator. The portable playback controls are the existing five
discrete range widths.

The isolated Win16 execution is still available for comparison. On this
VM, opt in with the local Unicorn 2.1.4 installation:

```sh
cd ~/dev/no_world_order
PYTHONPATH=work/unicorn-2.1.4 tools/browse_samples.py --reference-selector
```

If Unicorn is installed in the Python environment, the `PYTHONPATH`
prefix is unnecessary. In the sample browser, enable **Run original Win16 DLL for comparison**
and click **Play program** or **Play live**. Uncheck it before starting
playback to use the portable selector. Both use the original fallback
logic; the separate partial-match checkbox is only for the legacy
approximation.
Fixed plans need a finite direction. Reference live playback supports
Hold, loops until stopped, and applies changes between audible samples.

## Live behavior

Each response leaves an in-memory snapshot of the original selector's
history, cursor, preview and random state. An explicit theme skip uses the currently audible sample's snapshot. An ordinary settings edit instead uses the last committed snapshot, which can already include prefetched audio. This lets a replacement branch be prepared without advancing the selector twice. There is no
persistent state to manage; restart playback if its snapshot expires.
The browser maintains the audio schedule and transitions. It does not
replicate the original Windows timer or waveout buffer timing.

## What runs

Only the fingerprinted Windows CD `NWO.DLL` is accepted for this mode.
The utility maps its code and automatic data segments in an isolated
Unicorn x86 instance. It runs table initialization at 37a6 and normal
selection at 39f4, including Program and Direction, preview, history,
Form, both candidate stages, and the shared seeded generator. It uses
editor input records and bypasses the poll entry 4a20 (no native
keyboard, mouse, timer, display, or audio device events). Live direction,
form and producer ranges reach the same selector on each new request. It
does not start Windows or run the full application. The browser streams sample
audio through its existing continuous PCM player, not the original
audio device path. No game file or extracted audio is bundled.

The seed for reference playback is fixed at 1 for repeatability. A
producer-name default for Tempo, Mood, or Mix maps to the respective
original control with slack 100. This is a deliberate test mapping,
not a claim about device start-up defaults. Full-runtime comparison of input events, preview, and audio
transitions remains open. The selector comparison does not exercise the
original device queue, repaint loop, or native startup.

## Reproduce

```sh
PYTHONPATH=work/unicorn-2.1.4 python3 tools/trace_original_selector.py \
  ~/nwo-staging/game/NWO.DLL --steps 12 --tempo 2 --tempo-slack 0 \
  --mood 3 --mood-slack 0 --mix 0
PYTHONPATH=work/unicorn-2.1.4 python3 tools/compare_original_selector.py \
  ~/nwo-staging/game --steps 400
```

The first command emits committed and preview sample IDs, underlying script
cursor, selection scores and random state. The second compares the old browser
approximation (before the port) over full Forward plans (877 total positions across the five producers per case). Seed 1:

| Controls | Browser choices differing from DLL / 877 |
| --- | ---: |
| Open | 0 |
| Exact Karaoke only | 214 |
| Fast + Sad + Karaoke, browser strict | 826 |
| Fast + Sad + Karaoke, browser partial | 528 |
| Fast + Creative | 765 |
| Fast + Conservative | 599 |

The DLL completed all 5,262 comparisons in this controlled matrix. For
TR-I with exact Fast, Sad, and Karaoke, zero-based step 3 selects 454 in
the original versus the scripted 604 in the strict browser. A local
Chrome test checked that the reference plan was reflected in the WAV
header, played, and supported seeking, and that disabling it restored
the portable selector.

The live comparison runs 600 steps, varying controls, Program/Form/Direction
ranges, Hold and Reverse, and exercising both theme skips. For each step
it checks a branch and its repeated request against one continuously
running isolated DLL instance. Chrome also verified original-selector
live playback, a gapless producer switch, forward theme skip, Stop
and restart with the portable selector.

```sh
PYTHONPATH=work/unicorn-2.1.4 python3 tools/compare_original_selector.py \
  ~/nwo-staging/game --live-branches
```

## Default selector verification

```sh
PYTHONPATH=work/unicorn-2.1.4 python3 tools/check_portable_selector.py \
  ~/nwo-staging/game/NWO.DLL
```

The check compares 5,262 fixed steps and 15,000 steps with live control
changes and both theme skips. Each row compares sample IDs, preview,
form/direction, selection scores, cursor, fraction, and RNG state.
In Chrome without Unicorn, the example above selected sample 454 in
the fixed plan and played its PCM from the stream. Live producer changes
still start at the audible sample's end; theme transport remains explicit.
