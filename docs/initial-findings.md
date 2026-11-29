# Initial Windows release findings

## Reference intake

The host shared folder was read only. 220 regular files were copied to `~/nwo-staging`, hash-compared with the source, and made read-only. The local manifest is `evidence/reference-sha256.txt`. The game files and prior IDA/Reko material are not tracked.

`DISK1/SETUP.LST` identifies the installer as **Video for Windows 1.1 Runtime**; the game's local manual describes this as the add-on for watching the welcome movie. `DISK2` contains compressed OLE files. Neither disk supplied standalone KERNEL, GDI, USER or MMSYSTEM binaries in the staged tree. No installer or game code was executed.

## What the game imports

Both binaries imported with stock Ghidra 12.2 as New Executable, `x86:LE:16:Protected Mode`, compiler spec `default`. The values below are Ghidra external-symbol counts, not counts of call sites. Loader labels for system calls came from its ordinal data; matching Windows libraries were not loaded.

| Binary | Bytes | Imported symbols | Selected observations |
| --- | ---: | ---: | --- |
| `NWO.EXE` | 4,825,088 | 19 | Imports `NWO::_go`; no direct MMSYSTEM symbols in this import. |
| `NWO.DLL` | 102,400 | 91 | Imports 15 MMSYSTEM symbols, including waveform playback and timer APIs; also KERNEL file open, seek and read. |

After automatic analysis of the DLL, applied NE ordinal fixups identify `waveOutOpen` at instruction `1000:73d1` and `waveOutWrite` at `1000:7605`, `1000:77db`, and `1000:7a9e`. File calls identified in the same code segment include `_lopen` at `1000:72f8`, `_llseek` at `1000:79f1`, and `_hread` at `1000:7a04`. The addresses are Ghidra's mapping, not disk offsets.

## Playback format and storage are separate

The setup immediately before `waveOutOpen` builds a PCM format structure at DS:`edec`. The disassembly writes format tag 1 at `1000:735e`. The channel count starts at 2, sample depth at 16, and sample rate at `0x93a8` (37,800 Hz); the code right-shifts those values according to three flags and computes the byte rate and block alignment. Thus 37,800 Hz, 16-bit stereo is the unshifted case, not a measured default or proof of the file encoding. The field ordering matches the Microsoft [wave format reference](https://learn.microsoft.com/en-us/windows/win32/api/mmreg/ns-mmreg-waveformatex). The observed candidate formats and fallback sequence still need validation.

`NWO.SND` is 655,644,528 bytes. A complete scan found no literal RIFF marker, so it is not a plain sequence of RIFF/WAVE files. The later [audio storage investigation](audio-storage.md) verified the offsets, compressed layout, and 933 normal plus 26 alternate records. The original full Win16 playback session and its default sound-device settings have not been verified.

## Reproduction

From the repository, with reference files already staged, create a fresh ignored project directory and import using the stock loader:

```sh
mkdir -p ghidra-projects
tools/ghidra-headless "$PWD/ghidra-projects" NwoFresh \
  -import "$HOME/nwo-staging/game/NWO.EXE" "$HOME/nwo-staging/game/NWO.DLL" \
  -noanalysis -scriptPath "$PWD/ghidra-scripts" -postScript DumpNwoImports.java
tools/ghidra-headless "$PWD/ghidra-projects" NwoFresh \
  -process NWO.DLL -analysisTimeoutPerFile 100
tools/ghidra-headless "$PWD/ghidra-projects" NwoFresh \
  -process NWO.DLL -noanalysis -scriptPath "$PWD/ghidra-scripts" -postScript TraceWaveOut.java 4 1
```

The last two arguments are this DLL's MMSYSTEM and KERNEL NE module indices, read from its original module-reference table. The existing import and analysis are saved locally in `ghidra-projects/NwoWin16.gpr`. Raw logs and a separate objdump check of the original first NE code segment are in `evidence/`.

Follow-up: [audio storage and on-demand decoding](audio-storage.md) resolves the on-disk encoding and index for this build.
