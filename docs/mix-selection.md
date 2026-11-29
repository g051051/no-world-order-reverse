# Mix presets (Windows CD)

The [portable selector](selector-reference.md) now implements the complete
verified Windows CD selection path. Sections below describing a bounded
browser policy document the older fallback, not the verified CD default.

Mix refers to sound density, not volume. The Windows manual (p. 7), the
Mix screen, and the DLL's label pointer table at DS:1374 agree on the order:
Karaoke, Thick, Natural, Spacious, Sparse. Program still chooses the producer's
script. A Mix preset can replace the sample for a script step.

## What is verified

For the same Windows CD DLL documented in [producer programs](program-playback.md):

- At code 4507–4519 the selector reads the requested Mix setting and compares
  it with the row's Mix tag using 7022. The tag is at row offset +0x14, or
  +0x12 relative to the pointer used by this routine.
- At 442d–4478 the original walks a contiguous run with the same values at
  row offsets +0x0e, +0x12 and +0x20. The last of these reads the leading word
  of the next row (the declaration is a 32-byte stride); the parser intentionally
  uses the same address. It is not a storage chunk index.
- With Standard scoring, zero Mix slack, and the candidate run fixed to that
  of the starting sample, the scan starts at the source, walks forward and
  wraps once. An exact tag scores 100; every other tag scores zero. The first
  exact match wins. If none match, the original can go on to a wider search.

The browser uses this first pass as an optional preset. At Exact it keeps
the scripted sample when there is no exact match in that run, continuing
on one PCM timeline. Use **Mix range** to widen the preference to Narrow,
Medium, Wide, or Any. The same first pass then chooses the highest positive
original score from the starting run, preserving its scan order for ties.
Like Mood, it uses circular distance over five slots. It does not
recreate the wider search or the original's complete interactions with
Tempo, Mood, and Form. Some samples will
therefore remain unchanged, and Karaoke is not a guarantee of a wholly
vocal-free program. The option labeled with the selected program’s name leaves Mix unconstrained. [Live playback](live-playback.md) applies Mix changes between samples.

## Reproduce

With Unicorn 2.1.4 available (see the [decoder setup](audio-storage.md)):

```sh
python3 tools/check_mix_against_dll.py ~/nwo-staging/game/NWO.DLL
```

The checker isolates code 43f9–45b8 without running the game, DLL imports,
or Windows. It compares 23,325 sample/preset/range decisions: 933 entries times
five Mix settings and five ranges. Exact matches in the source run were 675 Karaoke, 893 Thick,
532 Natural, 86 Spacious, and 863 Sparse. A local Chrome run checked the
unchanged default, Karaoke fallback on TR-I's opening clips, and the
uninterrupted transition to sample 711 (replacing 709).

Chrome also verified a live Spacious range change moved TR-I’s third script step from sample 709 to 710 without inserting a gap.
