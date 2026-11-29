# No World Order: design and implementation of the Windows CD original

This is a reconstruction of how the shipped Win16 application is put together, not recovered source or a claim about the authors' development process. The scope is the fingerprinted Windows CD edition in [the annotated listings](disassembly.md), not CD-i, Macintosh, or later releases. Bare addresses below are offsets into code segment 1 of `NWO.DLL`; EXE addresses are marked separately. `DS:` denotes offsets in the DLL's initialized or runtime data segment. Where the evidence is static rather than a complete original-device run, the text says so.

## Product design: the listener as producer

The CD supplies a repertoire of prerecorded musical events, not stems mixed live and not a synthesizer. A Program establishes a path through that repertoire. The user gives the engine preferences for how to move and which variant to choose, rather than issuing a complete playlist. A tight preference restricts the engine; a broad one gives it options. That combination accounts for two experiences with the same source audio: a producer's recognizable scripted sequence and a changing performance that tries to respect the listener's choices.

| Flavor | Native responsibility |
| --- | --- |
| Program | Select one of five count-prefixed sequences of normal catalog IDs. Program range can vary the selected script. |
| Direction | Advance, reverse, or hold the script cursor. The fast settings skip positions; they do not speed up PCM. |
| Form | Control how the selector favors fidelity to the script versus alternatives during a difficult choice. |
| Tempo and Mood | Score candidates against tags using an exact choice or a circular range around the chosen center. No resampling is implied by Tempo. |
| Mix | Prefer a density or karaoke variant from the prerecorded set; it does not mute a vocal channel in already chosen PCM. |
| Video | Pick the real-time display independently of the sample sent to the output device. |

Rundgren described writing the music so a clean break fell every four to eight bars, sometimes every two, favoring downbeats that could join smoothly in real time. That is a compositional practice, not a fixed rule for the length of every Windows catalog entry. [Rundgren's Broken Record interview (transcript)](https://www.listennotes.com/podcasts/broken-record-with/todd-rundgren-M-EZnuWCVls/).

The concept was first prototyped on a Mac. Andy Davidson, who worked on the CD-i production at Philips Interactive Media, described the shipped CD-i engine as custom C and some assembly by Rundgren and David Levine, not a MediaMogul-authored title. He distinguished that prototype from the subsequent Mac release, based on the finished CD-i version. This does not establish the compiler used for the Windows edition or which source they reused. The implementation sections below are based on the Windows binaries. [Davidson's June 1994 account](https://groups.google.com/g/alt.music.todd-rundgren/c/9ukQQ4SN-64).

The five producer scripts are Jerry Harrison (155 entries), Don Was (155), TR-I (356), Hal Willner (90), and Bob Clearmountain (121). They are counts followed by sample IDs, not executable scripts. Repetition is meaningful. The separate **spoken Help** lists do contain a small interpreted command stream.

## Program layout and startup

```text
NWO.EXE (Win16 NE)                  NWO.DLL (Win16 NE)
  task and C runtime startup         editor, visuals, Help and transport
  Win16 DIB resource pairs   ──────► selection catalog, scripts and policies
  far import of _GO                  sample decoder and waveOut queue
                                                        │
                                    chunk seek and read │
                                                        ▼
                                             NWO.SND (compressed audio)
```

The EXE begins Win16 task setup at EXE +0018, builds runtime environment and arguments, then hands off through the far import at EXE +0760. Code for the actual player is in the DLL. DLL +2176 switches to its stack and enters +478c. That path sets up the session, builds editor range ramps (+309a), initializes selector pointers (+37a6), starts servicing the queue, and waits for the audio state to reach play. The steady loop at +47d8 services audio (+47ec), polls input and updates cues (+4a20), then dispatches editor/real-time behavior (+5384). This is a cooperative foreground loop paired with a periodic multimedia callback, not a separate playback worker per control.

The EXE also carries 144 bitmap resources: 72 24-bit DIBs paired with indexed variants. The 640×480 title, editor, and credits art used in the browser comes from the local 24-bit resources (IDs 06f9h, 0707h, 0715h). Audio is in the separate SND file, while the DLL supplies the mapping from musical IDs to file positions. Installation and the separate welcome movie are outside the main player. Video for Windows media is for viewing that movie, not for decoding the music.

## Data layout

| Native location | Interpretation |
| --- | --- |
| DS:`148e` | Start of the 933 normal catalog rows, 32 bytes per row; fields include start chunk (+06h), frame count (+0ah), family/theme tag (+0eh), and selector tags. |
| DS:`1010`, `1078` | Parallel dword tables for the 26 alternate entries: actual frame counts and start chunks. |
| DS:`8930`–`9013` | Five packed producer scripts. Each begins with a word count followed by normal row IDs as words. |
| DS:`cc7a`, `cc7c` | Pointers to active and comparison editor contexts. Two contexts let the editor show defaults without discarding the user's settings. |
| Active context +`0c` | Seven 32-byte flavor records. Counts and text pointers describe choices; default and current center sit at record +02h/+04h, default and current width at +08h/+0ah. Mouse links sit at +0eh/+10h. |
| DS:`f638`, `f660`, `f6fa` | Active script pointer, fractional Direction carry, and raw running cursor. |
| DS:`e85a` | Four 14-byte musical work-item records: predicted tick (dword), restart/start-offset field (word), sample ID (word), script cursor (dword), script pointer (word). |
| DS:`e8a0`, `e8a2`, `e8a4` | Audible-item head, count of items whose start is pending, and start notification. This is a musical queue, separate from the device buffer ring. |
| DS:`ecf6` | 60 pointer slots for waveform output headers; normal payload is 1,890 stereo frames per entry. |
| DS:`df22` | 32-bit clock incremented by the 10 ms multimedia callback (+21ac). |

The browser reads original data from the local fingerprinted files. Names in these tables and in the listings are analytical labels unless they are visible resource text or exported symbols.

## Selection: from script position to a sample

1. **Choose the movement and decision style.** +39f4 coordinates the pipeline. The selector chooses Form and considers both a current and a preview result. +3a6c reuses a previously computed preview only if it still fits the starting context and settings. The preview is not simply the next raw program entry.
2. **Advance the producer cursor.** +3b76 chooses a Program pointer and passes the existing cursor to +3e9a. A mid-playback Program change retains the raw position and fraction, then resolves modulo the new script length. Forward moves one entry. Fast settings carry a fraction; Hold retains the position, and Reverse moves backward. Near a fast start, a one-time adjustment affects the first position.
3. **Refine the musical result.** +401e implements a two-stage search through candidates. It uses family relationships, musical tags and recent history; Form affects the balance between sticking to the script and exploring alternatives. The preference curves are circular, so the wrap edge is not a hard stop. When there is no strong match, it uses its original weighted fallback instead of always ignoring the user's controls or discarding the piece outright.
4. **Commit state.** Retain the cursor and fraction, selected Program, sample history, scoring state, preview and pseudorandom state. Which choices occur, and how many random draws they consume, depend on the active controls and the earlier sequence.

Narrow Tempo/Mood/Mix settings can conflict. This is a selection engine rather than a guarantee that every event meets all constraints. “As scripted” is shown as the chosen producer's name in the sample browser; in the portable selector the verified open behavior for those controls uses slack 100 rather than an extra musical tag.

See [portable selector](selector-reference.md), [Direction](direction.md), [Form](form.md), [Tempo/Mood](tempo-mood.md), and [Mix](mix-selection.md) for data tables and comparisons. The portable port was compared with isolated Win16 instructions on 5,262 fixed selections and 15,000 live steps, including scores, random state, preview, and transport. That does not run native input, graphics, or sound output.

## Storage and streaming decoder

At +7820 the alternate path reads from the two small arrays. +7842 reads a normal row. Both resolve to a start chunk and actual frame length, not a filename. +79a6 converts sample positions to compressed blocks; +79f1 and +7a04 then seek and read from the single SND file. Each chunk is 18 × 116 bytes. Each compressed block holds four parameter bytes and 112 signed 8-bit excitation bytes for 56 stereo frames. The first two parameters control the first half of the block, the second pair controls the latter half.

The full-rate path at +7b3e keeps two prior samples per channel. Each parameter selects a predictor and excitation shift. The two coefficients multiply the two history terms; the fixed-point prediction is shifted by eight bits, combined with the excitation, then saturated to signed 16-bit. The histories carry across blocks. The checked output is 37,800 Hz, 16-bit stereo PCM. The actual frame count determines where playback ends, even if the final storage chunk has unused space. This is why the browser can seek and decode without extracting hundreds of files. [Storage and decoder checks](audio-storage.md) give the exact layout and differential evidence.

## Audio scheduler and timing

Two queues are involved, with different units:

1. **Musical work items** track sample ID, script identity/position and estimated audible time. +484b selects the next of four records using `(head + pendingCount) & 3`. The normal branch calls the selector; Help takes an indexed alternate ID. +4932 asks how much audio remains and uses that plus the clock to store the predicted start. When the clock reaches it, +49d1/+4a09 advances the audible head and dispatches the start notification if appropriate. Pause bookkeeping converts the four timestamps to offsets and re-adds the clock on resume (+4981/+49b2).
2. **Waveform output** keeps ready PCM in 60 Win16 waveOut headers. The normal block is 50 ms, so payload capacity is up to three seconds. +7648 services the requested state: stopped (reset), paused (preserve/reuse queued data), or running (refill and issue writes). In the refill path around +7740, native code tests for at least 100 ticks of ready audio after excluding undecoded frames. The periodic callback +21a6 increments the 10 ms clock and can service the low-level pump when requested, with a reentry guard. That refill threshold and actual device behavior do not imply a constant one-second delay in every circumstance.

A settings change alters the **next undecided work item**, not the audio already sent to the device. +4815 waits for the previous decode to finish and for its frame count to reach zero. When a new item is committed, +4831 clears the pending flag even if the listener has not yet heard that item. When the waveOut ring is full and behaving steadily, the choice can be committed about three seconds before it is audible. The pending display at +29ba counts remaining audio in 10 ms ticks (+72a2); the pair of seven-pixel strokes moves inward within the last 13 seconds of the countdown and reaches the middle at three seconds. The browser approximates this using its Web Audio schedule and 50 ms commit grid, not by emulating the driver.

**Transport is different.** The blue buttons enter +4fd0. A short gesture requests stopped output, restores the most recently started audible record's script pointer and cursor, then walks the theme tag using +3ba6 (forward) or +3cd0 (backward). It restarts with the next selection rather than waiting for the current preset boundary. This matches the observed instant interruption in the original. A held gesture enters scan after 100 ten-ms ticks (+5117), temporarily forces exact Forward or Reverse, and consults the audible timestamp against a 250-tick threshold (+5084) before restarting from that record. On release it restores the old Direction center and width (+51ce). The timing constants are established statically; the macroscopic cadence depends on sample starts and the Win16 refill path. The browser follows the one-second hold and 2.5-second audible-item rule in live playback. A short click remains a theme jump, while a held scan uses exact Forward or Reverse and leaves the user's presets intact. Web Audio continues to play until the replacement is buffered; the original instead resets and refills its device queue, so the silent interval and timing jitter need not match.

## Editor, real-time visuals, and Help

The native editor was organized around a highlighted coordinate in a Flavors/settings/transport grid, consistent with the old positional navigation. +595c routes a click by the active column. Green arrows move the center cyclically (300 ms between held steps), orange arrows move range width by one point every 30 ms, and axis links cycle Off, Vertical, Horizontal. +59a2 swaps two full editor contexts for a user/default comparison; Program compares all flavors, while another flavor resets only itself. In the initialized context, defaults are TR-I, Forward, Balanced Form, open Tempo/Mood/Mix, and Editor Video. +5ffc implements Shift as a toggle between exact Hold and the user's saved center/width and marks a pending selection change without flushing audio. The binary maps Up to Play/Pause, Down to Stop, and Left/Right to theme skips (+2be1, +2c06–+2c34, +5fe4–+5ff9); the printed Windows manual reverses the Up/Down descriptions. Number keys 1–7 submit equal left/right hardware volume words from 9999h (60%) to FFFFh (100%), at +2c42–+2d02. The browser uses those proportions for its own gain rather than changing the system mixer. The browser keeps direct click and hover, and exposes five range widths rather than the original one-point increments. Held green buttons repeat at 300 ms; each held orange step covers 25 original increments at the corresponding 750 ms rate.

Real-time mode applies mouse-linked controls and draws the Video selection. The native dispatcher +5384 checks the audible-start notification at +53cf, draws a new choice through the range function when the mouse buttons are up, and does not reinitialize the display unless the result changes. Display options are Swarm, Title, Editor, Blank, Warp. Swarm evolves 48 small rectangles with pointer-influenced motion and 50 ms nominal redraw intervals. Warp projects 12 depth-sorted rectangles with a 30 ms nominal interval. A slow repaint does not run extra invisible frames to catch up. See [video effects](video-effects.md) for verified rectangle positions and colors. The browser samples its Video range again at each audible live start; it keeps visual random draws separate from the audio selector, so exact varied display sequences are not claimed.

Spoken Help is a second pair of data sequences: alternate audio IDs and one zero-terminated demonstration per clip. +666c switches to the alternate queue. The renderer begins a clip's demonstration on its predicted audible start, not its decode. +4b75 dispatches six operations expressed here as wait, point, press, restore, set preset and set range. Timing uses tenths of a second derived from the shared 10 ms clock. Credits Help changes the demonstration based on which settings slots are in use. The normal idle pulse and the Help button's blink have different bit masks. See [spoken Help](spoken-help.md) and [editor cues](editor-cues.md).

### Settings memory

Credits offers five user slots. A click recalls a slot; a hold of 100 ticks stores it (+5e24–+5e9e). +69d0 constructs the path using the Windows directory and the name `TRI_NWO.prf` (DS:`d17e`), then initializes/loads the file. The first word is the selected slot or FFFFh. At +6bc0 a recall seeks to `2 + 34 * slot` and decodes seven four-byte flavor records after a six-byte slot header. Save at +6cca writes the reciprocal layout, including the selected flavor, center/range, and axis/link information. The browser stores settings in browser-local slots, not this file; the formats are not interchangeable. It retains Shift-click and an explicit Save button as alternatives to holding.

## Boundaries of the reconstruction

- Static analysis, emulator comparisons of isolated routines, Chrome tests and the user's original on otvdm are different forms of evidence. Native setup and device behavior are not inferred from a correct browser outcome.
- Legacy device compatibility and reduced-quality audio modes are outside the browser requirements. Exact launcher startup, refill and held-transport cadence, GDI scheduling, and some runtime/installer code remain unverified end to end. The original did not reach a usable editor in the VM's Wine probes. See [runtime notes](native-runtime.md).
- The fixed browser player is an ordered, seekable audition on one finite timeline. The original instead treats the program as a running cursor and loops via modulo. The standard portable deck retains a finite exact traversal. Live playback started from the original-style interface or with the optional reference selector uses the wrapping cursor. There is no claim of byte-identical startup state, physical speaker delivery, full original input parity, or source-level recovery.
- Disassembly includes both code segments in full. Padding, jump tables, original resources, and code that automatic analysis did not identify are not all labeled as functions. Consult the gap records and independently decoded linear views before claiming an unexplained region is code.
