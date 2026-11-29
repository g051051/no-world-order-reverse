#!/usr/bin/env bash
set -euo pipefail
project=$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)
if [[ $# != 2 ]]; then
  echo "Usage: $0 RELEASE.zip GAME_DIRECTORY" >&2
  exit 2
fi
bundle=$(realpath "$1")
media=$(realpath "$2")
scratch=$(mktemp -d)
cleanup() {
  kill "${chrome:-}" "${server:-}" 2>/dev/null || true
  wait "${chrome:-}" "${server:-}" 2>/dev/null || true
  rm -rf -- "$scratch"
}
trap cleanup EXIT
(cd "$(dirname "$bundle")" && sha256sum -c "$(basename "$bundle").sha256")
unzip -q "$bundle" -d "$scratch"
cd "$scratch/$(basename "$bundle" .zip)"
mkdir "$scratch/empty-home"
if HOME="$scratch/empty-home" python3 play.py --check > "$scratch/missing.log" 2>&1; then
  echo "Missing files were not rejected"; exit 1
fi
grep -q 'Pass --game-dir' "$scratch/missing.log"
mkdir game
ln -s "$media/NWO.DLL" game/nwo.dll
ln -s "$media/NWO.SND" game/Nwo.snd
python3 play.py --check | grep -q 'Original interface: unavailable'
ln -s "$media/NWO.EXE" game/nwo.exe
python3 play.py --check | grep -q 'Original interface: available'
python3 play.py --port 0 --no-open > "$scratch/http.log" 2>&1 &
server=$!
"${CHROME:-google-chrome}" --headless --no-first-run --no-default-browser-check --disable-background-networking --autoplay-policy=document-user-activation-required \
 --remote-debugging-port=0 --user-data-dir="$scratch/chrome" about:blank > "$scratch/chrome.log" 2>&1 &
chrome=$!
for _ in {1..100}; do
  if [[ -s "$scratch/chrome/DevToolsActivePort" ]] && grep -q 'Sample browser:' "$scratch/http.log"; then break; fi
  sleep .1
done
url=$(sed -n 's/^Sample browser: //p' "$scratch/http.log")
python3 - "$url" <<'PY'
import json
import sys
from urllib.request import Request, urlopen
from urllib.error import HTTPError

base = sys.argv[1]
catalog = json.load(urlopen(base + "catalog.json"))
assert catalog["originalArt"] and catalog["portableSelector"]
assert (len(catalog["normal"]), len(catalog["alternate"]), len(catalog["programs"])) == (933, 26, 5)
for uri, marker in [("audio/normal/31.wav", b"RIFF"), ("program/2.wav", b"RIFF"), ("help/flavors.wav", b"RIFF"),
                    ("art/6f9.bmp", b"BM")]:
    with urlopen(Request(base + uri, headers={"Range": "bytes=0-43"})) as response:
        assert response.read(8).startswith(marker)
for uri in ("game/nwo.exe", "game/Nwo.snd", "game/nwo.dll"):
    try:
        urlopen(base + uri)
    except HTTPError as e:
        assert e.code == 404
    else:
        raise AssertionError("Raw asset route unexpectedly available")
print("Extracted package: catalog, PCM sample, fixed program, Help and artwork routes work; no raw file routes")
PY
python3 "$project/tests/browser/native_controls_smoke.py" "$(head -n1 "$scratch/chrome/DevToolsActivePort")" "$url"
