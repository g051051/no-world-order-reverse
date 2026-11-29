# Producer programs (Windows CD)

The Program screen shows Jerry Harrison, Don Was, TR-I, Hal Willner, and Bob
Clearmountain, in that order. The Windows manual (pp. 5–7) distinguishes the
producer's scripted events from Direction (movement through the script),
Form (decision style), Tempo, Mood, and Mix (density and karaoke). The
Windows screenshot and DLL show **86 bpm** for Slowest; the Wikipedia
overview's 96 bpm is not what this build shows.

## DLL evidence

Offsets below are relative to code segment 1 or data segment 3 of the
Windows CD NWO.DLL (SHA-256
`f467634529a6811244042934edf6025184b5d52c9bab794ad41d35f42357fe5c`).

- DS:12d4 holds the five Program label pointers, in the order seen in the UI.
- Code 37ac–37c4 initializes the five script pointers at DS:f662 through
  DS:f66a. At 3b7d–3b96 the Program setting selects a slot and stores its
  script pointer at DS:f638.
- At 3b52–3b71 the game uses the first word as the count and reads the
  zero-based position modulo that count from the following words. At
  3bbc–3be8 the result is used as a 32-byte normal catalog row index, not an
  audio chunk offset. All five scripts end at the next table boundary and
  all references are valid normal rows. Repeated references are intentional
  entries, not deduplicated.

| Program | DS start | Entries |
| --- | ---: | ---: |
| Jerry Harrison | 8930 | 155 |
| Don Was | 8a68 | 155 |
| TR-I | 8ba0 | 356 |
| Hal Willner | 8e6a | 90 |
| Bob Clearmountain | 8f20 | 121 |

The sample browser reads the names and sequences directly from the user's
local DLL. It starts at the first script entry, plays each sample as stored
at its normal duration, and stops after the final entry. This is an ordered
audition, not a recreation of the interactive sequencing engine: no rule-based
substitutions, tempo changes, fades, or original transitions.

With Direction set to Forward, leave Mix, Tempo, and Mood on the options
labeled with the selected program’s name to hear this exact order. The optional [Mix preset](mix-selection.md) can substitute samples before playback.

The server exposes a program as one seekable WAV stream. One header describes
the total frame count, followed by each decoded sample's PCM in script order
with no added silence or per-sample headers. HTTP byte ranges locate samples
with cumulative frame counts; decoding stays on demand rather than assembling
the whole program. The browser's playhead uses the same boundaries to show
the current sample and to implement Previous/Next. Any silence or abrupt cut
already in the samples is unchanged. No game assets, screenshots, or decoded
audio are bundled.

## Verification

Run `python3 -m unittest discover -s tests -v` for the decoder, program
parser, and HTTP range tests. With the original local DLL and SND, a headless
Chrome run checked the menu against all five scripts, played the opening
TR-I entries, and verified Previous, Next, Stop, and return to single-sample
playback. A short in-memory sequence also exercised an immediate repeat and
stopping after the final sample. This did not require physical audio output
or waiting through all five programs in real time.

The continuous-stream check used the real TR-I program in Chrome. It crossed
a boundary without waiting, stalling, seeking, or opening a new source, then
tested Previous/Next, seeking to the final entry, completion, Stop, and
individual sample playback. Unit tests check exact PCM concatenation, repeats,
and byte ranges across sample boundaries.

## Switching producers during playback

In **Play live**, choose another Program from either interface. The current
sample finishes, and the next selection uses the new producer's script.
The original's non-preview branch at 3b76–3b9f swaps the script pointer
without resetting the running cursor or fractional advance, then calls
the Direction routine. The browser retains the unwrapped cursor and
takes it modulo the *new* script length after that advance. It also
keeps the current presets and recent live history. The default portable
selector models preview reuse and Program range; see
[selector parity](selector-reference.md).

With Unicorn 2.1.4:
```sh
python3 tools/check_program_switch_against_dll.py ~/nwo-staging/game/NWO.DLL
```
The probe exercises 600 switches covering every pair of producers,
five fixed Direction settings, and six cursor positions. It checks the
new script pointer, raw cursor, fraction, and selected sample. Chrome
verified two producer changes through the original interface without
restarting playback, including a scheduled transition at the same
audio boundary. **Play program** still starts a fresh fixed traversal.
