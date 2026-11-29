# Prepare a player release

The public candidate is a portable source ZIP for people who already have the matching Windows CD. It is not a new game installer or an executable build, and it does not make original media available.

## Build and validate

Run this from a clean checkout:

```sh
python3 -m unittest discover -s tests
python3 tools/package_player.py 0.1.0-rc.2
```

The builder uses an explicit allowlist of UTF-8 source and the public guide. It excludes game and system files, art, sound, generated assembly/pseudocode, research evidence, and repository metadata. It writes the ZIP and a matching SHA-256 file in `dist/`. The working checkout and analysis directories are not the release package. Rebuilding with the same source and compression implementation produces the same ZIP.

On Linux with Chrome, the owned media and a fresh extraction can be exercised with:

```sh
tests/check_player_archive.sh dist/no-world-order-player-0.1.0-rc.2.zip ~/nwo-staging/game
```

For a manual check, unzip into a fresh directory and check:

1. A missing media directory reports how to fix it.
2. `python3 play.py --game-dir "<owned media directory>" --check` reports 933 normal samples, 26 alternate samples, and five programs.
3. Launch from the extracted copy with `--port 0`, then open the printed address. Check sample playback, fixed and live playback, the original editor, and the absence of published asset files.
4. On native Windows, extract the ZIP to a path with spaces. Run `Play.cmd`
   from Explorer; play a sample with only DLL/SND present, then add EXE and
   open the original editor. On macOS, smoke-test the terminal instruction.
   Record the platform and browser actually tested. Do not claim untested
   platforms passed.
5. Check the archive checksum after any manual transfer. Do not add the original files to the ZIP.

## Before making the repository public

- Review the full Git history, author and committer information, branches,
  and tags, not just the current checkout. Review release assets, issues,
  pull requests and Actions logs or artifacts separately. Changing visibility
  may expose more than the player ZIP. If history should stay private,
  publish the player source in a clean repository instead.
- Verify that the uploaded ZIP includes the root [MIT License](../LICENSE).
  It applies to the project's own software and documentation, not to the
  original music, artwork, binaries, or other third-party material. Do not
  reuse a draft ZIP built before the license was added.
- Draft the GitHub prerelease against the exact tested commit and attach
  the player ZIP and its `.zip.sha256` file. Point users to the named player
  ZIP, not GitHub’s automatic source archives. Those contain the tracked
  research files, including the commented program listings.
- Repository visibility and publication of a draft are separate decisions.
  Check both before making anything available publicly.

## Suggested GitHub release text

**No World Order Player 0.1.0 release candidate**

An unofficial player for the Windows CD version of Todd Rundgren’s *No World Order*. Browse and play the sample catalog, hear any of the five original producer programs, or interact with live playback in the original-style editor.

Download the player ZIP, extract it, and follow the included README. The player requires Python 3.10+ and the matching `NWO.DLL` and `NWO.SND` from your own Windows CD. Add the matching `NWO.EXE` for the original artwork. It runs locally and does not contain or require installing the original Windows application. No original game assets are distributed.
