#!/usr/bin/env bash
# Set up The Dime Story pipeline on an Ubuntu server (22.04 or newer). Run it as the user that will own the
# pipeline (not root), from inside the project folder, after copy-to-server.sh has copied the files:
#
#   cd ~/yt-videos && bash tools/server/setup.sh
#
# It installs the system packages (sudo), Google Chrome for thumbnails and cards, the Claude CLI, and the
# four systemd user timers (01:00 run, 10:00 catch-up, 11:00 audit, 1st-of-month 03:00 cleanup, all
# Europe/Zurich). Safe to run again: each step checks what's already there.
set -euo pipefail
ROOT="$(cd "$(dirname "$0")/../.." && pwd)"
cd "$ROOT"
say() { printf '\n== %s\n' "$*"; }
[[ "$(id -u)" != 0 ]] || { echo "Run this as your normal user (it uses sudo where needed)." >&2; exit 1; }
[[ -f tools/pipeline.py ]] || { echo "Run it from the project folder (tools/pipeline.py not found)." >&2; exit 1; }

say "System packages"
sudo apt-get update -qq
sudo apt-get install -y -qq python3 python3-pil ffmpeg fonts-dejavu-core rsync curl git ca-certificates gnupg

say "Google Chrome (headless, for thumbnails, cards and logos)"
if ! command -v google-chrome-stable >/dev/null; then
  curl -fsSL https://dl.google.com/linux/linux_signing_key.pub | sudo gpg --dearmor -o /usr/share/keyrings/google-chrome.gpg
  echo "deb [arch=amd64 signed-by=/usr/share/keyrings/google-chrome.gpg] https://dl.google.com/linux/chrome/deb/ stable main" \
    | sudo tee /etc/apt/sources.list.d/google-chrome.list >/dev/null
  sudo apt-get update -qq
  sudo apt-get install -y -qq google-chrome-stable
fi
google-chrome-stable --version

say "ffmpeg"
ffmpeg -hide_banner -version | head -1
for f in loudnorm alimiter ebur128 atempo blackdetect silencedetect; do
  ffmpeg -hide_banner -filters 2>/dev/null | grep -qw "$f" || { echo "ffmpeg lacks the $f filter" >&2; exit 1; }
done

say "Claude CLI"
if ! command -v claude >/dev/null && [[ ! -x "$HOME/.local/bin/claude" ]]; then
  curl -fsSL https://claude.ai/install.sh | bash
fi
"$HOME/.local/bin/claude" --version 2>/dev/null || claude --version

say "Files the pipeline needs (copied from the Mac, not in git)"
missing=0
for f in .env .youtube-token.json music brandkit/fonts/ArchivoBlack-Regular.ttf "$HOME/.claude/skills" "$HOME/.claude/youtube"; do
  if [[ -e "$f" ]]; then echo "  ok   $f"; else echo "  MISSING $f"; missing=1; fi
done
chmod 600 .env .youtube-token.json 2>/dev/null || true
[[ $missing == 0 ]] || echo "  Run tools/server/copy-to-server.sh on the Mac first, then this again."

say "Quick checks"
python3 tools/pipeline.py status || true
bash tools/screenshot.sh videos/thumbnails/"$(ls videos/thumbnails 2>/dev/null | grep '\.html$' | tail -1)" /tmp/dime-shot-test.png 1280 720 \
  && echo "  headless Chrome works" || echo "  screenshot test skipped or failed (no thumbnail HTML yet?)"

say "systemd timers"
mkdir -p "$HOME/.config/systemd/user"
for u in tools/server/units/*; do
  sed -e "s#@ROOT@#$ROOT#g" -e "s#@HOME@#$HOME#g" "$u" > "$HOME/.config/systemd/user/$(basename "$u")"
done
# keep the user's timers running while nobody is logged in
sudo loginctl enable-linger "$USER"
systemctl --user daemon-reload
systemctl --user enable --now dime-pipeline.timer dime-catchup.timer dime-audit.timer dime-cleanup.timer
systemctl --user list-timers 'dime-*' --no-pager

cat <<EOF

Done. Still to do by hand:
  1. Sign the Claude CLI in to your claude.ai account, once:   claude     (then /login, follow the link)
  2. Phone alerts: install the ntfy app, subscribe to a hard-to-guess topic name, and add
     NTFY_TOPIC=<that name> to .env. Test:  python3 -c "import sys; sys.path.insert(0,'tools'); import check_setup as c; c.notify('The Dime Story', 'server test')"
  3. Make the server the only machine that runs: set "run_on": "$(hostname)" in pipeline-config.json
     (here and on the Mac), then remove the Mac's launchd jobs (see tools/server/README.md).
Logs: logs/ in this folder, and  journalctl --user -u dime-pipeline
Run now by hand:  systemctl --user start dime-pipeline   (or python3 tools/pipeline.py run)
EOF
