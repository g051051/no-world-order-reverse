# Direction presets (Windows CD)

Direction changes which entries of the producer's script play, not the
sample rate or the direction of the PCM. The manual (p. 6), Direction
screen, and label pointers at DS:12f4 agree on the five settings.

## DLL cursor

For the same DLL documented in [producer programs](program-playback.md),
the routine at code 3e9a reads the Direction setting and calculates
`20 * setting + 10` before applying slack. At zero slack the control
centers are 10, 30, 50, 70, and 90. The index is DS:f6fa and the
fractional byte is DS:f660. For the two fast modes the fraction carries
between selections (3f04–3f78); 3fac–3fdf makes a one-time adjustment for
forward starts. Code 3ff1–4017 resolves the resulting index modulo the
program length. These are the fixed settings with no slack:

| Setting | Effect |
| --- | --- |
| Very Fast Forward | Adds 11,801/256 script positions per selection; first result is position 45 |
| Fast Forward | Adds 371/256 positions per selection; first results are 0, 1, 3, 4, 6, 7, 9 |
| Forward | Begins at position 0 and plays every entry |
| Hold | Stays at the same position |
| Reverse | Steps backward one position; from a fresh cursor it starts at the end |

In the fixed player, choose a Direction before playback. It stops at the end of
one traversal instead of wrapping, except Hold, which loops the starting
sample. Each program still uses one seekable audio stream, and Mix presets
apply after Direction selects the script positions. Reverse keeps each
sample's audio playing normally. [Live playback](live-playback.md) lets you change Direction between samples.
Fixed Hold uses the browser's native loop at the seam. In the original interface, Shift toggles between exact Hold and the previous Direction center and range. The blue transport buttons in live mode jump between themes immediately once the destination is ready; fixed playback still seeks by entry.

## Direction range in Play live

Exact is the default. Narrow, Medium, Wide, and Any sample the original
slack values 25, 50, 75, and 100. The DLL draws a numeric direction from
helper 6dc6; that number controls the precise fractional skip instead of
merely picking one of the five labels. The browser uses the same draw and
cursor arithmetic for those settings, but starts each live session with a
fixed seed and does not share the generator with other controls. It shows
the actual direction category while a range is active.

With a wider range, live playback wraps at either end as the DLL's cursor
does. Switching to Exact returns to the browser's finite traversal;
the saved random state is retained if the range is widened again.
Play program remains fixed and seekable, so Direction range applies
only in Play live.

## Verification

With Unicorn 2.1.4 (see the [decoder setup](audio-storage.md)):

```sh
python3 tools/check_direction_against_dll.py ~/nwo-staging/game/NWO.DLL
```

The checker runs the original routine in isolation without Windows,
checks the cursor and fractional byte, and checks the selected sample.
It compares 43,850 steps across all five programs, Direction settings, and
ranges, including cursor wrap, effective category, and random state.
Browser testing checks a live range change scheduled at the same boundary
and the unchanged fixed player. Earlier checks cover the
preset menu, the skipped entries, a continuous Fast Forward transition
with Mix applied, Reverse order, and Hold looping and stopping.
