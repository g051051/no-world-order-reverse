#!/usr/bin/env bash
# Opt-in local integration test. Requires Chrome and the staged Windows CD files.
set -euo pipefail
cd "$(dirname "${BASH_SOURCE[0]}")/../.."
scratch=$(mktemp -d)
mode=${NWO_SMOKE_MODE:-blocked}
policy=document-user-activation-required
if [[ "$mode" == allowed ]]; then policy=no-user-gesture-required; fi
cleanup() {
  kill "${browser:-}" "${server:-}" 2>/dev/null || true
  wait "${browser:-}" "${server:-}" 2>/dev/null || true
  rm -rf -- "$scratch"
}
trap cleanup EXIT
tools/browse_samples.py --port 0 --no-open "$@" > "$scratch/http.log" 2>&1 &
server=$!
"${CHROME:-google-chrome}" --headless --no-first-run --no-default-browser-check \
  --disable-background-networking --autoplay-policy="$policy" --remote-debugging-port=0 \
  --user-data-dir="$scratch/profile" about:blank > "$scratch/chrome.log" 2>&1 &
browser=$!
for _ in {1..100}; do
  if [[ -s "$scratch/profile/DevToolsActivePort" ]] && grep -q 'Sample browser:' "$scratch/http.log"; then
    python3 tests/browser/native_controls_smoke.py "$(head -n1 "$scratch/profile/DevToolsActivePort")" \
      "$(sed -n 's/^Sample browser: //p' "$scratch/http.log")" "$mode"
    exit
  fi
  if ! kill -0 "$browser" "$server" 2>/dev/null; then break; fi
  sleep .1
done
cat "$scratch/http.log" "$scratch/chrome.log" >&2
exit 1
