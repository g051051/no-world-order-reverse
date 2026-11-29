# Browser-only player

Open the hosted page in a browser and select `NWO.DLL` and `NWO.SND`
together from the matching Windows CD. You can also select `NWO.EXE` for
the original title, editor, and spoken Help controls. Nothing needs to be
installed or run locally. The selected files are not uploaded. Refreshing
the page clears the selection; pick the files again to resume.

The site requires HTTPS (or localhost for development) and a current browser
with Web Audio and module service workers. The browser-only player was tested
in Chrome on Linux. Firefox versions before 147 lack
[module service workers](https://developer.mozilla.org/en-US/docs/Mozilla/Firefox/Releases/147#apis).

If the browser blocks autoplay, click the title or use **Start audio**. Use
**Sample browser** and **Main player** to switch views without restarting
playback. The Python ZIP remains available as a separate option and still
includes the optional Win16 reference selector for research; the browser
version uses the portable selection rules.

## Preview and test

From the repository root:

```sh
python3 tools/build_web.py
python3 -m http.server --bind 127.0.0.1 --directory dist/web 8765
```

Open `http://127.0.0.1:8765/`. Python is only a maintainer tool here: the
server in this example serves static files and does no media processing.

On Linux with Chrome and matching media:

```sh
tests/browser/check_web.sh /path/to/windows-cd-files
NWO_SMOKE_MODE=allowed tests/browser/check_web.sh /path/to/windows-cd-files
NWO_SMOKE_MODE=no-art tests/browser/check_web.sh /path/to/windows-cd-files
```

The normal smoke test compares audio checksums, fixed plans, live selections,
and Help timings against the Python reference, drives the player in a browser
from a project subpath, and checks that virtual media requests never reached
the static server. Record actual OS/browser results; the desktop ZIP's Windows
test does not qualify the browser-only version on Windows.

## How it works

The site shares the desktop player's interface and Web Audio scheduler.
A JavaScript service worker reads the selected file handles, verifies DLL/EXE
fingerprints, and serves the player’s virtual catalog, artwork, and PCM routes
inside the browser. The sound file is read one sample at a time. Byte-range
responses let the fixed program player seek without decoding or storing the
entire program. Live selection carries its state with each request, so normal
worker recycling doesn't invalidate playback. No local media or decoded
audio is saved to browser storage.

## Publish only on a designated release

The owner enables Actions for this repository and selects **GitHub Actions**
as the Pages source, not **Deploy from a branch**. If the `github-pages`
environment uses deployment protection rules, allow the intended version
tags (for example `v*` tags) and review its rules before the first release.
This workflow uses the exact stable release commit; it does not run jobs on
pushes, pull requests, scheduled events, drafts, or published prereleases.
Ordinary desktop-only releases predating the workflow do not publish Pages.

When a web-ready stable release is explicitly published by the owner, the
workflow stages an allowlisted static site and deploys it. Wait for that
release's deployment to succeed, then open the Pages URL signed out and
check the picker and playback. Do not point Pages at a branch as a fallback.
