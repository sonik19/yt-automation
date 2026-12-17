#!/usr/bin/env bash
# Set up the YouTube pipeline on an Ubuntu server (22.04 or newer). Run it as the user that will own the
# pipeline (not root), from inside the project folder, after copy-to-server.sh has copied the files:
#
#   cd ~/yt-videos && bash tools/server/setup.sh
#
# For moving an existing channel folder from a Mac. (A new channel on a blank server: docs/vps-setup.md.)
# It runs bootstrap.sh (system packages, browser, Claude CLI, linger), checks the copied files, and installs the
# four systemd user timers from tools/schedule.py (times from pipeline-config.json "jobs", in its time zone). Safe to run again: each step checks what's already there.
set -euo pipefail
ROOT="$(cd "$(dirname "$0")/../.." && pwd)"
cd "$ROOT"
say() { printf '\n== %s\n' "$*"; }
[[ "$(id -u)" != 0 ]] || { echo "Run this as your normal user (it uses sudo where needed)." >&2; exit 1; }
[[ -f tools/pipeline.py ]] || { echo "Run it from the project folder (tools/pipeline.py not found)." >&2; exit 1; }

bash tools/server/bootstrap.sh
export PATH="$HOME/.local/bin:$PATH"

say "Files the pipeline needs (copied from the Mac, not in git)"
missing=0
for f in channel.json pipeline-config.json .env .youtube-token.json music "$HOME/.claude/skills" "$HOME/.claude/youtube"; do
  if [[ -e "$f" ]]; then echo "  ok   $f"; else echo "  MISSING $f"; missing=1; fi
done
chmod 600 .env .youtube-token.json 2>/dev/null || true
[[ $missing == 0 ]] || echo "  Run tools/server/copy-to-server.sh on the Mac first, then this again."

say "Quick checks"
python3 tools/pipeline.py status || true
bash tools/screenshot.sh videos/thumbnails/"$(ls videos/thumbnails 2>/dev/null | grep '\.html$' | tail -1)" /tmp/pipeline-shot-test.png 1280 720 \
  && echo "  headless Chrome works" || echo "  screenshot test skipped or failed (no thumbnail HTML yet?)"

say "Scheduled jobs (systemd user timers)"
python3 tools/schedule.py install

cat <<EOF

Done. Still to do by hand:
  1. Sign the Claude CLI in to your claude.ai account, once:   claude     (then /login, follow the link)
     If .youtube-token.json wasn't copied:  python3 tools/youtube/upload.py auth --no-browser
  2. Phone alerts: install the ntfy app, subscribe to a hard-to-guess topic name, and add
     NTFY_TOPIC=<that name> to .env. Test:  python3 -c "import sys; sys.path.insert(0,'tools'); import check_setup as c; c.notify('Pipeline', 'server test')"
  3. Make the server the only machine that runs: set "run_on": "$(hostname)" in pipeline-config.json
     (here and on the Mac), then remove the Mac's launchd jobs (see tools/server/README.md).
Logs: logs/ in this folder, and  journalctl --user -u <slug>-pipeline   (slug: channel.json)
Timers:  python3 tools/schedule.py status
EOF
