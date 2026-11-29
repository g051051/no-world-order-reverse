# No World Order Player

An unofficial browser player for the original Windows CD release of Todd Rundgren’s *No World Order*. It can browse the sound catalog, play each of the five producer programs, or make live selections with the original-style editor.

**This package contains no original game files.** Supply files from your own copy of the matching Windows CD. The player reads them locally without installing or running the original Windows application. The browser page and audio are served only on your computer.

## Quick start

1. Extract the whole player archive to a folder. Install **Python 3.10 or newer** if needed, and use a browser with Web Audio support.
2. Make a folder named `game` inside the extracted folder, next to `play.py`. Copy `NWO.DLL` and `NWO.SND` into it. Also copy `NWO.EXE` for the original interface. The filenames can be upper- or lowercase.
3. On **Windows**, double-click `Play.cmd`. Or open a terminal in the extracted folder and run:
   ```powershell
   py -3 .\play.py
   ```
   If Python is installed without the `py` launcher, use `python .\play.py`.
4. On **Linux or macOS**, open a terminal in the extracted folder and run:
   ```sh
   python3 play.py
   ```
5. If a browser tab does not open, visit the address printed in the terminal, normally `http://127.0.0.1:8765/`. To stop the local server, press **Ctrl+C** in its terminal.

No Python packages, Ghidra, Win16 emulator, CD driver, or audio extraction are needed.

### Use media already in another folder

You may point at a folder on a mounted disc, a read-only copy, or files you already copied. Do not put the path to an individual file or to an ISO in `--game-dir`.

```powershell
py -3 .\play.py --game-dir "D:\Games\No World Order"
```

```sh
python3 play.py --game-dir "/path/to/No World Order"
```

Add `--check` to validate media without starting the server, or `--no-open` to open the printed address yourself. If port 8765 is in use, add `--port 0` to choose an available port automatically. Use the printed `127.0.0.1` address, not a network address or `localhost`.

## Which files are supported?

This release targets the **Windows CD build** fingerprinted below. Other platform editions or modified Windows binaries have not been verified.

| File | Requirement |
| --- | --- |
| `NWO.DLL` | Required. SHA-256: `f467634529a6811244042934edf6025184b5d52c9bab794ad41d35f42357fe5c` |
| `NWO.SND` | Required. The matching 655,644,528-byte sound file from the same disc. The media check verifies the catalog against its size, not every audio byte. |
| `NWO.EXE` | Optional. SHA-256: `e955bd004a3046e42d2136cbf3e388c0590c4fffac16bbceacd6e55be7baa4e8`. Supplies the original interface art, read as data only. |

To check the DLL fingerprint manually in PowerShell, run this in the folder containing the DLL:

```powershell
Get-FileHash -Algorithm SHA256 -LiteralPath '.\NWO.DLL'
```

On Linux use `sha256sum NWO.DLL`; on macOS use `shasum -a 256 NWO.DLL`.
Use the file's actual name if it is lowercase. The player's `--check` is
the simplest way to check the whole setup.

The installer, welcome movie, Windows system files, and the Video for Windows add-on are not needed.

## Using the player

Playback starts with TR-I in live mode as soon as the browser allows it.
With the matching `NWO.EXE`, the original title stays on screen until you
click it to open the main player. If autoplay was blocked, that click
also starts the music. Without `NWO.EXE`, the sample browser opens directly;
use **Start audio** if your browser blocks playback.

Use **Sample browser** below the editor and **Main player** above the sample
browser to switch views. Switching does not stop or restart the music.
Clicking a sample or starting a program explicitly changes what is playing.

- **Sample browser:** choose Normal or Alternate, filter by sample number, and click a row to listen. Sort by file position to hear samples in storage order.
- **Play program:** follow one producer’s script on a seekable timeline. The unmodified defaults play its stored order. The program-name options for Mix, Tempo, and Mood mean “as scripted.”
- **Play live:** change presets while listening. Changes affect upcoming musical selections rather than cutting off the current sample. The selector looks ahead, considers recent choices, and broadens its search if it cannot find a preferred match.
- **Main player:** use the original artwork with direct clicks. The blue transport controls can cut to another theme when its audio is ready. Hold a skip button to scan, use Shift for exact Hold, and use keys 1–7 for volume. Click an already selected flavor to compare defaults with your settings. Program compares all flavors.
- **Real-time mode:** right-click the editor or use the button above it. Video choices affect this mode; mouse-linked controls are active here. Press Escape or right-click again to return.
- **Credits:** click a slot to recall it; hold or use the Save button to store settings. Settings are local to the browser and address. A different port or browser profile has separate slots.

The browser plays full-quality audio and does not emulate the original’s old sound-card compatibility modes, startup, or exact device refill timing. Keep the server local. It is not a hosted player, and the license or availability of the original media is separate from this project.

## Troubleshooting

- **Missing files:** run `play.py --check` with the Python command for your system. Ensure the named files are directly in the folder passed to `--game-dir`, not in a subfolder.
- **Unsupported DLL or catalog size mismatch:** check that the DLL fingerprint matches and the SND is a complete copy from the same CD.
- **Original interface button missing:** sample playback still works. Supply the matching `NWO.EXE` to enable the original artwork.
- **No sound immediately:** click the title, **Start audio**, or a sample. Some browsers require a user gesture to start audio.

## License

The player source and project-authored documentation are licensed under the
MIT License (see `LICENSE` in the release archive). The license does not cover
the original music, artwork, binaries, or other third-party material.
