# Tempo and Mood presets (Windows CD)

The [portable selector](selector-reference.md) now implements the complete
verified Windows CD selection path. Sections below describing a bounded
browser policy document the older fallback, not the verified CD default.

The original scores candidates by their stored tags. Tempo is a category,
not a request to resample the existing audio. One sample can have multiple
Mood tags.

## Verified from the DLL

Offsets are relative to the normal row in the [Windows CD catalog](audio-storage.md).
The selector at code 42ea–42ff reads Tempo from +0x10. At 4329–4396 it
reads Mood from +0x1a, +0x1c and +0x1e, skips absent secondary tags
(-1), and uses the best score. The selection helper addresses rows two
bytes past their starts, so its operands are two less than these offsets.
Labels are in the pointer tables at DS:1334 (Tempo) and DS:1354 (Mood).
These BPM values are UI labels, not measurements of individual samples.

There are no normal rows tagged **Faster (126 bpm)**. Its list starts
with -1 at DS:b5a4; the original tests for that marker at 42d2 and
enforces a minimum slack of 25 at 42dd, even if the setting appears
narrow. The browser now applies the same floor, using Narrow even when
its range menu says Exact. The UI calls out that exception.

## Browser selection policy

- The option labeled with the selected program’s name leaves that setting
  unconstrained. Set Tempo or Mood before fixed playback or change them
  live. Direction selects script positions first.
- A sample already matching the requested tags stays in place unless the
  selected Mix yields a same-run substitute that also matches. Otherwise
  the browser searches catalog rows in the same phrase class (+0x12).
  The original checks this field during its first candidate search
  (4224–422e); the browser does not reproduce the original's broader
  search, probabilistic weighting, slack, or look-ahead. Optional
  [Form presets](form.md) adjust the ranking inside the browser’s search.
- By default, both requested tags must match. If the same phrase class
  has no joint match, the scripted sample remains. **Allow partial
  Tempo/Mood matches** instead tries the largest positive score. At Exact
  this means Tempo-only (100) before Mood-only (50). With a wider Tempo
  range, weak Tempo-only scores can lose to a Mood-only score. Either way,
  the search remains in the same phrase class, and the option has no
  effect when fewer than two tags are requested.
- Among candidates of the same match tier, the browser prefers the
  requested Mix and applies Form and other existing tie-breaks. The
  100:50 weights come from the original's first scoring stage, but the
  exact-first tiers, limited search, and deterministic tie-breaks are
  browser policy, not a recreation of the full interactive selector.
- The fixed player shows counts for within-range, Tempo-only, Mood-only,
  and scripted results. The live player shows the result for the current step.
- Nothing is pitch-shifted or time-stretched. The playback plan and one
  seekable WAV stream use the same sequence, without disk extraction.

## Tempo range

Tempo range exposes five settings: Exact (0), Narrow (25), Medium (50),
Wide (75), and Any tempo (100). These are samples of the original's
continuous slack control. The DLL measures circular distance between its
seven category slots, not the difference in BPM. For example, at Narrow
the 132 and 86 slots are neighbors. The browser keeps a scripted sample
that is already within range and meets the selected Mood. Otherwise it
considers candidates with positive scores and, within that search, prefers
higher scores. This is deterministic rather than the original's random
acceptance based on the score.

## Mood range

Mood uses the same five range settings as Tempo. The original scores each
stored Mood tag with the five-slot circular distance and uses the best of
the scores. At Narrow, neighboring slots receive a score of 2; thus Dark
and Bright are neighbors in the original's scoring, not a statement
that the moods sound similar. The browser treats positive scores as
eligible. The original uses a chance proportional to the score; the
browser deterministically uses half the score for the Mood contribution
to candidate ranking. At Exact this retains the original 100:50
Tempo-to-Mood weighting for exact matches.

## Reproduce

```sh
python3 -m unittest discover -s tests -v
python3 tools/check_preferences_against_dll.py ~/nwo-staging/game/NWO.DLL
python3 tools/check_tempo_slack_against_dll.py ~/nwo-staging/game/NWO.DLL
```

The DLL checks require Unicorn 2.1.4 (see [decoder setup](audio-storage.md)).
It checks 29,856 scores: seven Exact Tempo values and five Mood values
at each of five range settings for all 933 normal rows. It isolates strict scoring; it excludes the minimum-slack
override, final selection, and the rest of Win16 playback. Chrome checks
cover unchanged defaults, the combined presets, fallback reporting, a
continuous boundary, and seeking on the resulting program.

The combined score was checked against the original DLL in 8,397 controlled
cases. A local Chrome test verified both policies with the TR-I script at
Fast (120 bpm) and Sad, including toggling the option during live playback
and scheduling the next sample at the existing boundary.

The range check compares 245 scores (every pair of seven Tempo categories
at five slack values) plus 35 cases through the original clamp branch.
Chrome testing includes the 126-bpm exception and changes to the range
during live playback.
