#!/usr/bin/env bash
# Test the static build from a project subpath; the host has only static files.
set -euo pipefail
cd "$(dirname "${BASH_SOURCE[0]}")/../.."
media=$(realpath "${1:-$HOME/nwo-staging/game}")
mode=${NWO_SMOKE_MODE:-blocked}
policy=document-user-activation-required
if [[ "$mode" == allowed ]]; then policy=no-user-gesture-required; fi
scratch=$(mktemp -d)
cleanup() {
  kill "${browser:-}" "${server:-}" 2>/dev/null || true
  wait "${browser:-}" "${server:-}" 2>/dev/null || true
  for _ in 1 2 3; do
    if rm -rf -- "$scratch" 2>/dev/null; then return; fi
    sleep .2
  done
  rm -rf -- "$scratch"
}
trap cleanup EXIT
python3 tools/build_web.py --output "$scratch/site/no-world-order-reverse"
if [[ "$mode" == blocked ]]; then
  python3 tests/browser/web_parity_vectors.py "$media" "$scratch/site/parity.json"
  export NWO_WEB_PARITY=1
fi
python3 -u -m http.server --directory "$scratch/site" --bind 127.0.0.1 0 > "$scratch/http.log" 2>&1 &
server=$!
"${CHROME:-google-chrome}" --headless --no-first-run --no-default-browser-check \
  --disable-background-networking --autoplay-policy="$policy" --remote-debugging-port=0 \
  --user-data-dir="$scratch/profile" about:blank > "$scratch/chrome.log" 2>&1 &
browser=$!
for _ in {1..100}; do
  if [[ -s "$scratch/profile/DevToolsActivePort" ]] && grep -q 'Serving HTTP' "$scratch/http.log"; then break; fi
  if ! kill -0 "$browser" "$server" 2>/dev/null; then cat "$scratch/http.log" "$scratch/chrome.log" >&2; exit 1; fi
  sleep .1
done
port=$(sed -n 's/^Serving HTTP on .* port \([0-9]*\) .*/\1/p' "$scratch/http.log")
files=("$media/NWO.DLL" "$media/NWO.SND")
if [[ "$mode" != no-art ]]; then files+=("$media/NWO.EXE"); fi
python3 tests/browser/native_controls_smoke.py "$(head -n1 "$scratch/profile/DevToolsActivePort")" \
  "http://127.0.0.1:$port/no-world-order-reverse/" "$mode" "${files[@]}"
if grep -q '"\(GET\|POST\|HEAD\) /no-world-order-reverse/media/' "$scratch/http.log"; then
  echo 'Private media requests reached the static server' >&2; exit 1
fi
