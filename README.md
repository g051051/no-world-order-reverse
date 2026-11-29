# No World Order Player

An unofficial browser player for the Windows CD version of Todd
Rundgren’s *No World Order*. Browse the sound catalog, play the five producer
programs, or use the original-style editor to change the mix while it plays.

**Bring your own files.** This project includes no original music, artwork,
binaries, or Windows files. The player reads your original files as data; it
does not install or run the Windows application.

## Get started

[Open the player on GitHub Pages](https://g051051.github.io/no-world-order-reverse/)
in a current browser and select `NWO.DLL` and `NWO.SND`
from your matching Windows CD. Select `NWO.EXE` too for the original title,
editor, and spoken Help. Your files stay on your device.

See the [player guide](docs/player.md) for compatibility, supported file
fingerprints, and controls. To try a checkout locally, follow the
[preview instructions](docs/web-player.md). The static site lives in
`web/` and needs no build step.

## Other ways to play

- **64-bit Windows:** The original Windows release still runs on modern
  64-bit Windows with [otvdm (winevdm)](https://mendelson.org/otvdm.html).
- **Internet Archive:** [Play the original Windows release in your browser](https://archive.org/details/no-world-order-windows)
  using the Archive's emulator.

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
[release checks](docs/releasing.md) for maintenance.

## License

The project-authored software and documentation are licensed under the
[MIT License](LICENSE). This license does not cover the original *No World
Order* music, artwork, binaries, or other third-party material. The MIT license
covers the project's annotations, not the original code shown in the listings.
