#!/usr/bin/env bash
# Keep the deployment limited to the browser player, not the source repository.
set -euo pipefail
cd "$(dirname "${BASH_SOURCE[0]}")/.."
files=(
  .nojekyll LICENSE app.js help.js index.html live.js load-media.js
  media-format.js media-service.js media-worker.js original.css original.js
  selector.js style.css video.js
)
shopt -s dotglob nullglob
entries=(web/*)
if [[ ${#entries[@]} -ne ${#files[@]} ]]; then
  printf 'Unexpected number of files in web/: %s (expected %s)\n' "${#entries[@]}" "${#files[@]}" >&2
  exit 1
fi
for name in "${files[@]}"; do
  if [[ ! -f web/$name || -L web/$name ]]; then
    printf 'Missing or not a regular file: web/%s\n' "$name" >&2
    exit 1
  fi
done
cmp LICENSE web/LICENSE
