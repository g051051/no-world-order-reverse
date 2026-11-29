# Editor range, idle flash and pending-change cues

These cues come from the Windows CD DLL. The browser keeps direct mouse
clicks and focus instead of emulating the original selector navigation.

- **Idle flash.** DS:df22 is the 10 ms multimedia clock. The branch at
  4ddc–4e06 uses the last input time at DS:e8a8, waits for more than
  100 ticks, then enables the pulse when `clock & 0x78` is zero.
  That's 80 ms every 1.28 seconds on the clock's phase, not a continuous
  flicker. Browser input resets the idle timer; reduced-motion settings
  suppress the animation. The browser uses the hovered control or the
  selected flavor as its target.
- **Range panel.** DS:1178 gives the text rectangle
  (left 267, top 59, right 453, bottom 191). 2d4e and 3014 draw the
  labels cyclically around the chosen setting. 309a, 660e and 7034
  build a symmetric fixed-point range gradient using the curve at
  DS:0010. At Exact, the inner seven scanlines on either side use
  the 1% gradient. The browser reproduces the native RGB ramps at
  the browser's five width settings. It uses browser text rather
  than the original GDI font. Scripted Tempo, Mood and Mix show the
  native center and open range; only the sample browser's dropdowns
  use the producer name for that mode.
- **Pending change.** The editor calls 29ba from 4d0d. 72a2 counts
  remaining audio, including unfinished waveform buffers, in 10 ms
  ticks. 29cf–2a37 draws two yellow seven-pixel strokes at y=191.
  Each can travel up to 89 pixels. They start moving inside the
  13-second mark and are centered with three seconds left. The
  browser counts time to the end of the already committed audio in
  50 ms blocks. Like the DLL, it clears the lights when the new
  selection is committed, before the newly selected sample is heard.
  The original device clock and buffer occupancy are not replayed.
  Stop, pause, and fixed-plan playback have no pending indicator.

## Checks

```sh
PYTHONPATH=work/unicorn-2.1.4 python3 tools/check_editor_against_dll.py \
  ~/nwo-staging/game/NWO.DLL
PYTHONPATH=work/unicorn-2.1.4 python3 tools/check_native_timing.py \
  ~/nwo-staging/game/NWO.DLL
```

330 native color scanlines, 1,601 progress offsets and 1,920 idle-clock
states match the isolated binary routines. A Chrome smoke test checked
the delayed pulse, widening and narrowing the range without moving its
center, and the pending marker. The timing check adds 256 native queue
cases, 32 repaint gates, 14 Help clock cases, and 35 Credits cues. Chrome verified that
a late edit leaves the committed next sample intact, the lights clear
before the changed sample becomes audible, and neither boundary gaps.
