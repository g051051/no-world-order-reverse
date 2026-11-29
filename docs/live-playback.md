# Live playback

**Play program** still builds one fixed, seekable WAV stream. **Play live**
lets you change Direction, Mix, Tempo, Mood, and Form while listening. The
current sample finishes before the change is heard. The live player shows
the current script position, even when it skips entries or moves backward.

Live playback retains the original selector’s cursor, fractional
position, preview, recent samples, and random state. The local server
selects and decodes future samples and the browser schedules them on one
Web Audio clock so buffers join without a gap.

The Windows CD DLL chooses the successor when it finishes *decoding*
the previous sample, not when the speaker finishes playing it. Its
ring holds 60 waveform blocks of 1,890 frames at 37,800 Hz, or up to
three seconds of already selected audio. The browser models that
steady-state queue: a sample is committed about 2.95–3.00 seconds
before its audible boundary, rounded to a 50 ms block. Changes made
earlier affect that boundary. A late change cannot replace already
committed audio; it applies at the next uncommitted boundary. If a
replacement was allowed but downloads too late, the browser keeps
the scheduled audio rather than create a gap.

This models the original selection lead, not the exact device buffer
occupancy or startup. The [timing checks](editor-cues.md#checks) isolate
the DLL’s queue and pending flag separately from the browser playback.

Hold repeats the current script position, not the entire program. Mix and
other preferences can still choose a substitute at that position. On the standard deck, Forward or Reverse stops at the corresponding end with Exact Direction. Live playback started in the original interface loops instead. Widening
[Direction range](direction.md) can vary movement and wraps at the ends.
Switch producers from Program during live playback; the rolling cursor carries over. Live mode supports pause/resume and stop; use
the fixed player for seeking or Previous/Next transport buttons. Clicking
a catalog sample exits live playback.

Both modes use the [verified portable selector](selector-reference.md)
for the Windows CD build. The browser exposes discrete range widths, not
the full continuous native range control. No decoded audio is written to disk.

Validation: Chrome verified both an early change at the next boundary and
a late change one sample later, with contiguous buffers in both cases.
Explicit theme skips and Stop are separate transport actions.
