# No World Order Player

An unofficial local browser player for the Windows CD version of Todd
Rundgren’s *No World Order*. Browse the sound catalog, play the five producer
programs, or use the original-style editor to change the mix while it plays.

**Bring your own files.** This project includes no original music, artwork,
binaries, or Windows files. The player reads your original files as data; it
does not install or run the Windows application.

## Get started

1. Download the player ZIP from [Releases](https://github.com/g051051/no-world-order-reverse/releases) when one is available,
   or download or clone this repository. Extract the whole ZIP if you use one.
2. Install **Python 3.10 or newer** and use a browser with Web Audio support.
   No additional Python packages or emulator are needed for normal playback.
3. Create a `game/` folder next to `play.py`. Copy `NWO.DLL` and `NWO.SND` from
   your matching Windows CD. Add `NWO.EXE` for the original interface artwork.
4. On Windows, double-click `Play.cmd`, or run `py -3 .\play.py` in PowerShell
   (`python .\play.py` if you don't have the `py` launcher). On Linux or macOS,
   run `python3 play.py` in the extracted folder.

The browser opens a local address on `127.0.0.1`. The app is not a hosted
service. With the matching EXE, click the title to enter the player (and
enable audio if your browser blocks autoplay). You can switch to the sample
browser and back without interrupting playback. The [player guide](docs/player.md) has the supported file
fingerprints, commands for files kept elsewhere, and troubleshooting. The
release ZIP includes that same guide as its README.

The release candidate was tested in Chrome on Linux. Native Windows and
macOS launches have not been verified. The player does not emulate the Win16
startup sequence or the reduced-quality modes for legacy sound cards.

A [browser-only edition](docs/web-player.md) also runs from a static website
with a file picker instead of Python. See that guide for local preview,
compatibility, and release-only Pages publishing.

## Explore the reverse engineering

- [Original design and implementation](docs/original-design.md): how the
  Win16 program works, with evidence and differences from the browser player.
- [Whole-program annotated disassembly](docs/disassembly.md): browse the
  checked-in EXE and DLL code listings. See [readable pseudocode](docs/pseudocode.md)
  for an overview and instructions for generating the function-by-function exports.
- [Audio storage](docs/audio-storage.md) and [producer programs](docs/program-playback.md):
  sample catalog, decoder, and scripted order.
- [Selector parity](docs/selector-reference.md) and [project status](docs/status.md):
  validation against the original and remaining limitations.
- [Toolchain setup](docs/toolchain.md): Ghidra and optional research tools.
  These are **not** required to play.

See [contributing and reporting issues](CONTRIBUTING.md) and
[release packaging and checks](docs/releasing.md) for maintenance.

## License

The project-authored software and documentation are licensed under the
[MIT License](LICENSE). This license does not cover the original *No World
Order* music, artwork, binaries, or other third-party material. The MIT license
covers the project's annotations, not the original code shown in the listings.
