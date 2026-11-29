# No World Order status

## Working now

- The local browser reads all 933 normal and 26 alternate sample records
  from the Windows CD DLL. On-demand stereo decoding is byte-checked
  against the DLL; audio and original files stay out of Git.
- All five producer programs play the stored sequence by default on a
  continuous seekable timeline. Fixed and live playback both offer
  Direction, Mix, Tempo, Mood, and Form. Live controls apply between
  samples. Range controls cover all seven flavors in the original
  editor; Program, Form and Direction range apply to live playback,
  and Video range applies in real-time mode. Direction arithmetic and selected scoring paths
  have independent checks against instructions in the original DLL.
- [Original interface](original-interface.md) loads local title, editor,
  credits, and button graphics. It has direct-click/hover navigation,
  functional controls, animated spoken Help, five local settings slots,
  and [DLL-checked editor cues](editor-cues.md).
- The browser now uses a [portable port of the original sample selector](selector-reference.md)
  by default with the verified Windows CD build. Its output was
  checked against the DLL with fixed playback and live changes.

## Original implementation and listings

The [design and implementation document](original-design.md) ties together
the native modules, data records, selector, waveform queue, controls, Help,
visuals, and settings. The [checked-in annotated listings](disassembly.md)
cover the executable code segments in both binaries.

## Remaining verification

1. **Playback fidelity:** an [isolated DLL reference](selector-reference.md)
   now runs the original normal selector, including look-ahead, recent
   history and weighted fallback. It can drive both fixed and gapless
   live playback for comparison. The default portable port matches
   the DLL for the tested playback matrix. The browser now models the
   original Windows CD queue’s selection lead; the physical device
   buffering and native repaint jitter are not emulated.
   [Local runtime probes](native-runtime.md) reached the title but not
   a usable original editor/audio session; a working Windows runtime
   is needed for that comparison. The [spoken Help](spoken-help.md)
   dispatch accounts for all 26 alternate samples, and the browser draws
   demo highlights from the original decoded commands. Native visual and
   audio interruption timing still need a runtime comparison.
2. **Original playback behavior:** the original interface's live transport
   now follows the verified theme-skip cursor. The browser's fixed
   Previous/Next still moves by selected entry. Live Program switching
   uses the DLL’s look-ahead rules in both modes. The browser now follows the native scan gates, Shift Hold, and keyboard transport. Exact native startup is out of scope. The legacy reduced-quality audio modes are not an implementation requirement and will not be pursued. Driver refill timing has not been compared in an original session.
3. **Original interface fidelity:** the original-asset view is now
   available with direct clicks, hover, and live Program switching.
   [Swarm and Warp](video-effects.md) now use DLL-checked motion and
   color records; compare native drawing and timing when a reference
   session is available. Help rendering and original hold timing still
   need that comparison. Verify every
   original button against the Windows manual and reference runtime.
   Do not reproduce the CD-i selector navigation or bundle game art.
