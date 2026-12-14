#!/usr/bin/env bash
set -euo pipefail

# Run under the same isolated X11 display for both apps, at scale 1 and fixed DPI.
: "${DISPLAY:?Run this script through xvfb-run}"
project="$(cd "$(dirname "$0")/.." && pwd)"
output="${1:?Choose a directory for the reference, candidate, and report}"
python="${PYTHON:-python3}"
binary="$project/src-tauri/target/debug/drive-catalog-prototype"
mkdir -p "$output"
xdotool mousemove 1400 880
"$python" "$project/scripts/capture-tk-parity.py" "$output/tk.png"

"$binary" >"$output/tauri.stdout.log" 2>"$output/tauri.stderr.log" &
child=$!
trap 'kill "$child" 2>/dev/null || true' EXIT
ready=0
for _ in $(seq 1 240); do
  if grep -q '^DRIVE_CATALOG_NATIVE_FRAME_READY$' "$output/tauri.stdout.log"; then
    ready=1
    break
  fi
  kill -0 "$child" || { cat "$output/tauri.stderr.log"; exit 2; }
  sleep 0.25
done
test "$ready" -eq 1 || { echo "Timed out waiting for native WebView artwork"; exit 2; }
window="$(xdotool search --onlyvisible --name '^Drive Catalog Native Parity Fixture$' | head -1)"
test -n "$window"
import -window "$window" "$output/tauri.png"
"$python" "$project/scripts/pixel_parity.py" "$output/tk.png" "$output/tauri.png" --diff "$output/diff.png" | tee "$output/report.json"
