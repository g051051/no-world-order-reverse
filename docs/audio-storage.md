# Windows CD audio storage

The Windows build stores the compressed audio in `NWO.SND`. No sample extraction is needed for analysis or playback: seek to one entry and decode it from the original file. Do not commit the sound file, DLL, compiled Ghidra project, or decoded audio.

## On-disk layout

`NWO.SND` is exactly 655,644,528 bytes: 5,652,108 blocks of 116 bytes, or 314,006 chunks of 18 blocks. The normal-table selector in `NWO.DLL` uses DS:`148e` and a 32-byte stride. It reads little-endian dwords at record offsets 6 (start chunk) and 10 (frame count); see code segment 1 at `7842–7868`. At `7820–783f`, the alternate path uses parallel dword arrays at DS:`1010` (frame count) and DS:`1078` (start chunk). The code around `79a6–7a04` uses 18 blocks per chunk, 56 frames per block, and 116 bytes per block to seek and read.

There are **933 normal records and 26 alternate records** in this build. Each has a positive frame count. The chunk ranges of all 959 entries, rounded up at each entry's end, are distinct and tile the complete file without gaps or overlaps. For example, normal entry 488 starts at chunk 0 and spans 423,858 actual frames; alternate entry 0 starts at chunk 143,326 and spans 282,019 frames. File order and table order are not the same. This establishes the entry count and storage boundaries, not that every entry is four bars or that the alternate entries have a particular musical role.

## Decoder

Each block holds four parameter bytes and 112 signed 8-bit excitation values. The first pair of parameters decodes the first 28 stereo frames, the second pair the next 28. Each parameter selects one of four two-tap predictors and an excitation shift. The coefficient pairs read from DS:`ceca` are `(0,0), (240,0), (460,-208), (392,-220)`. The stereo full-rate path at `7b3e–7d55` carries two prior samples per channel, shifts the fixed-point prediction by eight bits, and clamps to signed 16-bit. The output is 37,800 Hz stereo PCM. The other output modes, transitions, and sequencing have not been reconstructed.

## Use and verification

Stream a segment as a WAV to standard output without writing a WAV to disk. Replace `PLAYER` with an installed player that accepts WAV on stdin, or consume the stream in a program:

```sh
tools/decode_snd.py ~/nwo-staging/game/NWO.SND - \
  --dll ~/nwo-staging/game/NWO.DLL --segment 488 | PLAYER
```

Use `--alternate 0` to select the alternate table, or supply `--start-block` and `--blocks` without `--dll` for a raw block excerpt. Arbitrary block starts initialize predictor history to zero, so samples at the start may differ from a continuous decode. An ordinary output filename is optional. It must not already exist.

```sh
python3 -m unittest discover -s tests -v
# Optional: use Unicorn 2.1.4 and the original DLL to check the reconstructed loop:
python3 tools/check_decoder_against_dll.py ~/nwo-staging/game/{NWO.DLL,NWO.SND}
```

The comparison runs only the original Win16 decode instructions with controlled memory buffers, no OS services or device I/O. Seven windows spanning 336 blocks (75,264 PCM bytes) matched byte for byte, including starts from both indexed tables. Two complete indexed excerpts produced the expected WAV lengths, and the stream output for normal entry 488 matched the file output byte for byte. The test WAVs were removed. No full-game playback or listening test was performed.
