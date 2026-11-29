# Original spoken Help

The four original Help controls use alternate `NWO.SND` entries. The
browser reads their one-based sample IDs from the local DLL and serves
their decoded PCM continuously; it does not bundle the audio. Text
Help remains visible while narration plays.

| Original control | Call path in DLL code | One-based alternate list |
| --- | --- | --- |
| Flavors, left | 5970 → 5a38 → 5d12 | DS:cc94, 5 IDs |
| Current flavor, center | 5a5c → 5c14 → 5d12 | DS:cd1c, 8 IDs; third is replaced with 7 + current flavor index |
| Transport, right | 5c46 → 5cf4 → 5d12 | DS:ce12, 7 IDs |
| Credits | 5d34 → 5ec6 → 5f20 | DS:ce84, 2 IDs if no memory slots exist, otherwise 3 |

The editor dispatcher at 595c uses the selected column; a Help branch
is reached independently per column. The matching Credits branch
uses its memory-slot count at DS:f706. All four calls reach 666c, which
sets the alternate-queue pointer and length. At 4875–48a4 the queue
subtracts one from each byte to index the alternate table. These
sequences collectively use all 26 alternate entries.

The browser pauses ongoing music during Help and resumes it afterward,
unless you stop or exit. **Stop spoken help** closes the narration and
resumes music.

## Animated demonstrations

Unlike a producer's playback list, a Help demonstration is a small
interpreted command stream. The third argument to 666c points to one
zero-terminated command list per narration clip:

| Help | Command table |
| --- | --- |
| Flavors | DS:cc9a |
| Current flavor | DS:cd24 |
| Transport | DS:ce1a |
| Credits | DS:ce88 |

The DLL starts the next list at 4ada and dispatches at 4b75. Timer
setup at 26e3–2700 requests a periodic 10 ms callback; 21ac increments
the tick counter. At 4b33–4b69 it converts elapsed ticks to tenths
of a second. Commands are:

| Byte | Operands | Operation |
| --- | --- | --- |
| 0 | None | End this clip's list |
| 1 | Deadline | Wait, without pressing |
| 2 | Column, row | Point at an editor or Credits control |
| 3 | Deadline | Hold the synthetic left button until the deadline |
| 4 | None | Restore the original pointer target |
| 5 | Flavor, value | Set a demo preset |
| 6 | Flavor, width | Set a demo range |

Deadlines are absolute within the current clip. The native queue checks
the clip's predicted audible start at 49d1–4a09, not its decode start.
The browser aligns to the corresponding WAV frame boundary and advances
the command clock in 10 ms ticks. Highlights and demo values carry
across clips until replaced or restored, and the Help control flashes
on the phase derived at 4d8c. The browser draws highlights and the demo
values without changing the real controls or switching pages. It also
uses the original Credits saved-slot wait and target patches (4bca and
5eef), mapping occupied browser slots by number. This does not reproduce
the Win16 audio device's pause/refill behavior.

Reproduce the isolated command-dispatch comparison:

```sh
PYTHONPATH=work/unicorn-2.1.4 python3 tools/check_help_against_dll.py \
  ~/nwo-staging/game/NWO.DLL
```

All 155 commands across the four groups matched the Win16 poll loop
in the controlled clock test. This includes hold intervals, timer
deadlines, pointer writes, and value and range writes. Chrome verified
the Mood-specific audio and PCM, the visible point and press states,
that real settings stay unchanged, and that Stop and Exit clear the
demo and handle music correctly. A working native runtime is still
needed to compare the original drawing and audio interruption timing.
