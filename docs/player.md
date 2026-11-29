# No World Order Player

An unofficial browser player for the original Windows CD release of Todd Rundgren’s *No World Order*. It can browse the sound catalog, play each of the five producer programs, or make live selections with the original-style editor.

## Quick start

Open the player on HTTPS (or [preview it on localhost](web-player.md#preview-and-test)).
Use a current browser with Web Audio and module service workers. Chrome
on Linux has been tested; Firefox versions before 147 lack module service
workers. The hosted player requires no installation.

In a supported browser, use **Choose and remember CD folder** and select
the folder containing `NWO.DLL`, `NWO.SND`, and optionally `NWO.EXE` for
the original interface. On your next visit the player opens directly if
the browser still grants access. If it asks for permission again, click
**Reconnect CD folder**. If files moved or went missing, choose their
current folder. **Forget CD files** returns to the chooser and clears the
saved folder without changing the original files or your Credits slots.

You can also select the individual files together for one visit. Use that
option in browsers without folder access. File names are case-insensitive.
Your CD files are read on your device, never uploaded or copied into site
storage. Only the folder reference is remembered.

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
Use the file's actual name if it is lowercase. The player checks the
files as soon as you select them.

The installer, welcome movie, Windows system files, and the Video for Windows add-on are not needed.

## Using the player

Playback starts with TR-I in live mode as soon as the browser allows it.
With the matching `NWO.EXE`, a new selection shows the original title until
you click it. A remembered selection opens the main player directly. If autoplay was blocked, that click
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

The browser plays full-quality audio and does not emulate the original’s old sound-card compatibility modes, startup, or exact device refill timing.

## Troubleshooting

- **Picker unavailable:** open the page over HTTPS or localhost, not by double-clicking the HTML file. If the picker asks you to refresh, reload once.
- **Missing files:** select both required files in the same picker.
- **Unsupported DLL or catalog size mismatch:** check that the DLL fingerprint matches and the SND is a complete copy from the same CD.
- **Original interface button missing:** sample playback still works. Supply the matching `NWO.EXE` to enable the original artwork.
- **No sound immediately:** click the title, **Start audio**, or a sample. Some browsers require a user gesture to start audio.

## License

The player source and project-authored documentation are licensed under the
[MIT License](../LICENSE). The license does not cover
the original music, artwork, binaries, or other third-party material.
