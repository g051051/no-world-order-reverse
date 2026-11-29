# Form presets (Windows CD)

The [portable selector](selector-reference.md) now implements the complete
verified Windows CD selection path. Sections below describing a bounded
browser policy document the older fallback, not the verified CD default.

The Form labels **Creative**, **Standard**, and **Conservative** appear in
the original editor and at DS:1314. The manual (p. 6) describes Form as
changing how difficult selection decisions are made. It is not a filter
or audio effect.

## Verified selector behavior

For the catalog and DLL version described in [audio storage](audio-storage.md):

- Code 3a24–3a36 resolves Form and stores it at DS:e82a. Before scoring,
  Creative flags a Mix tag when its recent count exceeds two; Conservative
  flags one when its count exceeds one (40c4–412d). The original considers
  actual and preview choices; its complete history management is outside
  this pass.
- At 4527–4572, Creative compares the candidate's metadata with the scripted
  row. It compares the field at +0x16 via the 12-position coordinate table
  at DS:cc38, and the five-valued field at +0x18 directly. The circular
  similarity scores use slack 50 and are each divided by eight before
  subtraction. The resulting score is halved if its Mix tag (+0x14)
  matches the flagged frequent one. The musical meaning of the two
  comparison fields is not established.
- Standard applies neither adjustment. Conservative doubles the score for
  a flagged Mix tag (4574–4583). Similar adjustments recur in the wider
  fallback search (46b9–4715).
- The earlier selection stage (42ea–43b9) separately awards up to 100 points
  for Tempo and 50 for Mood before applying its Form/history rule. At zero
  slack each award is all or nothing. This is an original-stage weight, not
  the original's full fallback policy. The browser’s optional [partial Tempo/Mood
  matching](tempo-mood.md) uses the same weights within its narrower search.

## Browser scope

Choose Form before **Play program**. Standard preserves the previous
ranking. When the browser needs to choose among Tempo/Mood substitutes,
it keeps the requested tags and gives priority to an available requested
Mix. Form then adjusts the ranking of those candidates. Its repetition
window is the last four planned samples, not the original preview state.
The same phrase-class limit and scripted fallback remain. Form does not
reorder a program or change an otherwise valid scripted sample on its own.

The implementation reuses the verified score adjustments, not the entire
interactive search, weighting logic, or randomized fallback.

## Verify

```sh
python3 -m unittest discover -s tests -v
python3 tools/check_form_against_dll.py ~/nwo-staging/game/NWO.DLL
python3 tools/check_preferences_against_dll.py ~/nwo-staging/game/NWO.DLL
```

The isolated checks use Unicorn 2.1.4. The Form comparison covers 33,282
scores from code 4527–4585 across all Form settings, represented metadata
pairs, three base scores, and flagged versus unflagged Mix tags. The
Tempo/Mood check compares 8,397 combined weights as well as 11,196
individual tag scores. These are code checks, not whole-engine playback
comparisons.
