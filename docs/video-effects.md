# Real-time Video effects

The Windows DLL's display dispatch at 534f indexes the table at 5354.
Swarm initializes at 1430, Title at 35b6, Editor via 652a, Blank at
35fc, and Warp at 1bea. Credits is a separate screen (index 5).
The browser uses the local original bitmaps for Title and Editor,
and black for Blank. It does not require Unicorn for normal playback.

- **Swarm:** 48 three-pixel dots. Initialization at 14dc–1680 sets
  position, mass, velocity and color. The update at 16a8–1ac5
  follows the pointer with four saved target positions, perturbs one
  dot per update, bounces at the edges and varies intensity. The
  original requests a five-tick minimum between draws (1ad6).
- **Warp:** 12 rectangles that grow as their depth decreases. The
  initializer at 1c50 sets the size and initial depth; 1e14–2037
  steers with mouse motion, recycles near rectangles to the back,
  projects and changes brightness with depth. The original requests
  a three-tick minimum between draws (2048).

A native tick is 10 ms. The browser uses that clock granularity and gates
each draw from the last rendered frame, at 5 and 3 ticks respectively.
It does not advance extra frames to catch up after a slow or hidden
browser paint. It draws into a 640×480 canvas scaled to the window and
uses a separate deterministic random state for visuals so they cannot
change the audio sequence. It does not reproduce the original Windows
palette/brush handling, incremental erasing or timer jitter. A working
native run is still needed for a visual comparison.

## Reproduce the geometry comparison

The local tracer runs the original particle updates, supplying a
640×480 rectangle and synthetic pointer moves. It does not start
Windows. It bypasses Win16 graphics calls and compares Swarm's prepared
draw records and Warp's projected rectangle arguments with the same
model used by Canvas. The optional browser-model check uses GJS
(SpiderMonkey); Chrome exercises the actual display and button wiring.

```sh
for effect in swarm warp; do
  for seed in 1 911 74022; do
    PYTHONPATH=work/unicorn-2.1.4 python3 tools/trace_video_effects.py \
      ~/nwo-staging/game/NWO.DLL "$effect" --frames 240 --seed "$seed" --check-browser gjs
  done
done
```

All 1,440 frame comparisons matched (43,200 position, size and color
records), including sudden movements to the edges. Chrome verified
visible Swarm and Warp animation, black Blank mode, and return to
Editor. The synthetic trace does not establish pixel parity with an
actual Windows session.
