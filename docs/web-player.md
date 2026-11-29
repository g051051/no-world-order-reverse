# Browser-only player

See the [player guide](player.md) for supported CD files, browser
requirements, and controls. The complete site is checked into `web/`
and has no build step or server-side playback code.

## Preview and test

From the repository root:

```sh
python3 -m http.server --bind 127.0.0.1 --directory web 8765
```

Open `http://127.0.0.1:8765/`. Python is only a maintainer tool here: the
server in this example serves static files and does no media processing.
Any static HTTP server bound to loopback works instead.

On Linux with Chrome and matching media:

```sh
tests/browser/check_web.sh /path/to/windows-cd-files
NWO_SMOKE_MODE=allowed tests/browser/check_web.sh /path/to/windows-cd-files
NWO_SMOKE_MODE=no-art tests/browser/check_web.sh /path/to/windows-cd-files
NWO_SMOKE_MODE=remember tests/browser/check_web.sh /path/to/windows-cd-files
```

The default smoke test exercises the picker, live controls, spoken
Help, fixed playback and seeking, and worker restart in Chrome under a
project subpath. It also checks that private media requests never reach
the static server. The `remember` mode exercises return visits, permission
denial and reconnection, missing files, and clearing the selection through
the real IndexedDB and service worker. It substitutes a local browser
test directory for the desktop folder dialog. Record the browser and
operating system actually tested.

## How it works

A JavaScript service worker reads the selected file handles, verifies DLL/EXE
fingerprints, and serves the player’s virtual catalog, artwork, and PCM routes
inside the browser. The sound file is read one sample at a time. Byte-range
responses let the fixed program player seek without decoding or storing the
entire program. Live selection carries its state with each request, so normal
worker recycling doesn't invalidate playback. No local media or decoded
audio is saved to browser storage. When the user chooses a remembered
folder, IndexedDB stores only a read-only directory handle and whether
an optional EXE was present. On return the page reopens the expected
files after checking permission. Select individual files for a one-visit
fallback if the browser doesn't support the folder picker.

## Publish only on a designated release

The owner enables Actions for this repository and selects **GitHub Actions**
as the Pages source, not **Deploy from a branch**. If the `github-pages`
environment uses deployment protection rules, allow the intended version
tags (for example `v*` tags) and review its rules before the first release.
This workflow uses the exact stable release commit; it does not run jobs on
pushes, pull requests, scheduled events, drafts, or published prereleases.

When a stable release is explicitly designated for Pages and published, the
workflow checks the `web/` allowlist and deploys the static files. Wait for that
release's deployment to succeed, then open the Pages URL signed out and
check the picker and playback. Do not point Pages at a branch as a fallback.
