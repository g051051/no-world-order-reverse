# Original Windows interface

The matching Windows CD `NWO.EXE` enables the original interface and
title screen. Put it alongside `NWO.DLL` and `NWO.SND`. The player attempts
to start live playback on the title. Click the title to open the editor
and unlock the audio if the browser blocked autoplay. Use **Sample browser**
and **Main player** to switch views without restarting playback. With no
matching EXE, the sample browser opens directly. No executable is run and
no art is copied into the repository.

## Asset provenance

The verified `NWO.EXE` SHA-256 is
`e955bd004a3046e42d2136cbf3e388c0590c4fffac16bbceacd6e55be7baa4e8`.
Its Win16 NE resource table holds 144 bitmap resources: 72 original
24-bit DIBs paired with indexed versions. This view wraps the 24-bit
resources in BMP file headers and displays them through the browser's
service worker without uploading them.
The 640×480 title, editor, and credits bitmap IDs are 0x6f9, 0x707,
and 0x715. Button art comes from the same resource table. Control
rectangles were mapped against the full-size bitmaps and the original
manual and run at proportional coordinates as the browser resizes.

## Working controls

- Click a flavor directly, then click its value in the center or use the
  green arrows. Program changes in live playback take effect at a sample
  boundary without restarting. The [editor cues](editor-cues.md) show
  the centered range, idle flash and converging pending-change lights.
  Hover and keyboard focus highlight the actual control
  rather than moving the old CD-i selector. The orange arrows adjust
  any flavor's [range](editor-ranges.md); Program, Form and Direction
  range apply to live playback, and Video range applies in real-time mode.
  Hold an arrow to repeat; a short click changes only one step. Click an already selected flavor to compare its defaults with your settings. Program compares all flavors. Press Shift to toggle exact Hold and back to your prior Direction and range.
- The blue controls play or pause, stop, and skip musical themes in live
  playback. A live skip cuts over once the destination is ready, even if a natural transition occurred during loading. Hold for one second to scan in exact Forward or Reverse; release to restore your prior settings. Live playback started here loops through the script until stopped. In the fixed player, skip moves one queued entry.
- Arrow Up plays or pauses, Down stops, and Left/Right skip or scan. Keys 1–7 adjust this player's volume. These follow the Windows binary, whose Up/Down mapping differs from the printed manual.
- Click the logo to open Credits. Click a memory slot to restore;
  hold it, Shift-click it, or use **Save settings to a slot** to save.
  Slots are local to this browser and origin. Editor returns to the
  controls; Exit stops playback and returns to the sample browser.
- The Help buttons show contextual text and play [original spoken
  Help](spoken-help.md) from the alternate catalog with synchronized
  highlights. The small axis buttons cycle Off, Vertical, and Horizontal. They only control parameters while
  explicitly in real-time mode. The Video setting selects the display
  used in that mode. Title and Editor use the original art, Blank hides
  the visuals, and [Swarm and Warp](video-effects.md) use the original
  motion. Choosing a Video option leaves the editor visible until you
  right-click or use **Enter real-time mode**. With an Exact range, that
  button names the chosen display. With a Video range, each new audible live sample can choose a different display. Right-click again, press Escape, or
  use **Leave real-time mode** to return.

The main remaining parity questions are native device refill, repaint scheduling,
and the precise Win16 hold-to-scan experience across different drivers.
See [project status](status.md) and the [original design](original-design.md)
for the current boundaries.

Chrome testing checked direct pointer interaction and hover, the title,
editor and credits resources, range/selection controls, Help, stored
settings, play/pause, live Previous/Next and Stop, and Exit. Standard
library tests cover resource bounds, pixel preservation, and rejection
of unsupported bitmap layouts. To reproduce the transport, Shift, volume,
settings comparison, and Video timing checks with local media and Chrome:

```sh
tests/browser/check_web.sh
```

## Theme-skip evidence

The transport dispatcher at 5288/528e calls 3ba6/3cd0. These routines walk
until a different normal-row +0x0e tag appears, then adjust the cursor for
the chosen Direction. For example, with Forward on, Next steps to the
next theme, while Previous either restarts the current theme or moves
to the preceding one if already at its beginning. The browser applies
the normal direction step after the transition cursor, and remembers the
fraction and range seed.

With Unicorn 2.1.4, run:
```sh
python3 tools/check_transport_against_dll.py ~/nwo-staging/game/NWO.DLL
```
This checks 8,770 pre-selection cursor results across both buttons, all
five scripts, all script positions, and all fixed Direction settings.
Chrome verified a theme skip from opening TR-I entry 31 past entry 32
to 709 and back, and checked physical pointer holds and single clicks.
The [native transport path](original-design.md#audio-scheduler-and-timing) distinguishes a short gesture from a held scan at one second. The browser follows the native scan gates without emulating the Win16 driver refill delay.
