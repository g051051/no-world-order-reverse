# Original Win16 runtime check

The full Windows application is still a separate reference from the
[isolated selector](selector-reference.md). On the Ubuntu NWO VM we
installed Ubuntu Wine 9.0's 32-bit packages, Xvfb and xdotool. We used
an ignored, separate 32-bit Wine prefix and an isolated 800×600 virtual
display. Read-only staged game files were linked individually into a
disposable application directory, and the prefix's host-root drive
mapping was removed. No installer or game assets were added to Git.

## Observed results

| Configuration | Observed result |
| --- | --- |
| Wine Win16, inherited shell environment | The application reported “not enough space for environment.” |
| Wine Win16, minimal environment | Passed that failure, then reported “Audio error.” Wine logged a missing 32-bit PipeWire ALSA module. |
| Wine Win16, minimal environment and explicit session Pulse socket | Rendered the title, then aborted on unimplemented `user.exe16.LockInput`. [Wine's API listing](https://source.winehq.org/WineAPI/user.html) also identifies that function as a stub. |
| [otvdm 0.9.0](https://github.com/otya128/winevdm/releases/tag/v0.9.0) nested inside Wine | The regular package raised exception 0xc06d007f. The legacy build initially loaded a conflicting built-in `krnl386.exe16`. |
| Legacy otvdm with its own modules forced for this prefix | Reached the original title and produced a process-error dialog before a working editor was observed. The attempted syscall capture yielded no usable NWO.SND sample trace. |

The title images confirm the original graphics can render; neither
runtime produced a verified original editor/audio session in this VM.
The browser code, the local game staging, and the host remain separate.

## Evidence needed next

The supplied reference photos were taken from the original application
running under otvdm on a separate setup. Use that working environment
or authorized Windows
3.x installation media to build a standalone reference. Capture start-up,
confirmed audio, title-to-editor navigation, theme scan cadence, Help
animation, and Video modes before changing the browser to match.
A bounded file-seek trace can then be cross-checked with the original
catalog and the isolated selector. The existing `DISK1`/`DISK2`
are Video for Windows add-on media, not the Windows operating system.
