#!/usr/bin/env bash
# Screenshot a local HTML file with headless Chrome: screenshot.sh in.html out.png [width] [height]
# Chrome sometimes keeps running after writing the PNG, so stop it once the file appears.
# Works on macOS (Google Chrome.app) and Linux (google-chrome or chromium; CHROME=/path overrides).
in="$1"; out="$2"; w="${3:-1200}"; h="${4:-1000}"
chrome="${CHROME:-}"
if [[ -z "$chrome" ]]; then
  for c in "/Applications/Google Chrome.app/Contents/MacOS/Google Chrome" google-chrome-stable google-chrome \
           chromium chromium-browser; do
    if [[ -x "$c" ]] || command -v "$c" >/dev/null 2>&1; then chrome="$c"; break; fi
  done
fi
[[ -n "$chrome" ]] || { echo "no Chrome or Chromium found (set CHROME=/path)" >&2; exit 1; }
extra=()
# Chrome refuses to start as root without --no-sandbox (a server running the pipeline as root)
[[ "$(id -u)" == 0 ]] && extra+=(--no-sandbox)
profile="${TMPDIR:-/tmp}/chrome-screenshot-$$"
url="file://$(cd "$(dirname "$in")" && pwd | sed 's/ /%20/g')/$(basename "$in" | sed 's/ /%20/g')"
rm -f "$out"
# TRANSPARENT=1 keeps the page background transparent (for logo PNGs).
"$chrome" --headless=new --disable-gpu --hide-scrollbars --no-first-run --user-data-dir="$profile" \
  --force-device-scale-factor=1 ${TRANSPARENT:+--default-background-color=00000000} "${extra[@]}" \
  --window-size="$w,$h" --virtual-time-budget=4000 --screenshot="$out" "$url" >/dev/null 2>&1 &
pid=$!
for i in {1..60}; do [[ -s "$out" ]] && break; sleep 0.5; done
sleep 0.5; kill $pid 2>/dev/null; pkill -f "user-data-dir=$profile" 2>/dev/null; rm -rf "$profile"
[[ -s "$out" ]] && echo "saved $out" || { echo "no screenshot for $in" >&2; exit 1; }
