# Local toolchain

The initial analysis baseline is stock [Ghidra 12.2](https://github.com/NationalSecurityAgency/ghidra/releases/tag/Ghidra_12.2_build) and 64-bit Java 25. Use the launch scripts below from the Linux VM. They scope the Java selection to Ghidra and do not modify the system Java configuration.

- Desktop: `tools/ghidra`
- Headless: `tools/ghidra-headless <project-dir> <project-name> [arguments]`

The defaults are under `~/opt/nwo`. Set `NWO_GHIDRA_HOME` or `NWO_JAVA_HOME` to override the checked installation paths.

Keep Ghidra projects in the ignored `ghidra-projects/` directory or elsewhere outside version control. Before importing the game, record the inputs, their hashes, Ghidra version, the chosen loader and language, and how each import was resolved.

## Verified local baseline (2026-11-28)

- Ghidra 12.2 public archive, SHA-256 `2c2cd776db3c1f6a097ba418922378ac3649cadd5e844a6f5f088ae628a7be67`.
- Temurin 25.0.5.1+2 Linux x64 JDK, SHA-256 `760f91b22c3efc9bd1b64ff950598231be82928cc807e30691a0e7a2995a62c0`. Both archives were checked against publisher metadata before extraction.
- Headless startup, import, analysis, and save passed with a three-byte synthetic raw x86 image. Pass the processor as `-processor 'x86:LE:16:Protected Mode'` and the compiler spec separately as `-cspec default`. Ghidra rejects project paths containing components that begin with a dot.
- This qualifies the headless launcher and installed analysis language, not the NE loader on the game, the GUI, or playback. No original inputs were staged at this check.
- The local smoke log is at `evidence/ghidra-12.2-headless-smoke.log` and is not tracked.
