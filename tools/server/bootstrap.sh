#!/usr/bin/env bash
# Prepare a blank Ubuntu server (22.04 or newer) for yt-automation: system packages, a headless browser,
# the Claude CLI and systemd "linger" (so the nightly timers run while you're logged out).
# Run it as your normal user with sudo rights, not as root. Safe to run again.
#
#   curl -fsSL https://raw.githubusercontent.com/sonik19/yt-automation/main/tools/server/bootstrap.sh | bash
#
# The full walkthrough is docs/vps-setup.md in the repository.
set -euo pipefail
say() { printf '\n== %s\n' "$*"; }
[[ "$(id -u)" != 0 ]] || { echo "Run this as your normal user, not root (see docs/vps-setup.md, step 2)." >&2; exit 1; }
command -v apt-get >/dev/null || { echo "This script is for Ubuntu or Debian (apt-get not found)." >&2; exit 1; }
arch="$(dpkg --print-architecture)"

say "System packages (sudo)"
sudo apt-get update -qq
sudo DEBIAN_FRONTEND=noninteractive apt-get install -y -qq \
  python3 python3-pil ffmpeg fonts-dejavu-core fonts-noto-color-emoji tzdata rsync curl git tmux ca-certificates gnupg
python3 - <<'PY'
import sys
v = sys.version_info
print(f"  python {v.major}.{v.minor}" + ("" if v >= (3, 9) else "  (too old: need 3.9 or newer)"))
PY

say "Headless browser (renders cards, thumbnails and logos)"
if [[ "$arch" == amd64 ]]; then
  if ! command -v google-chrome-stable >/dev/null; then
    curl -fsSL https://dl.google.com/linux/linux_signing_key.pub | sudo gpg --dearmor --yes -o /usr/share/keyrings/google-chrome.gpg
    echo "deb [arch=amd64 signed-by=/usr/share/keyrings/google-chrome.gpg] https://dl.google.com/linux/chrome/deb/ stable main" \
      | sudo tee /etc/apt/sources.list.d/google-chrome.list >/dev/null
    sudo apt-get update -qq
    sudo DEBIAN_FRONTEND=noninteractive apt-get install -y -qq google-chrome-stable
  fi
  google-chrome-stable --version
else
  # Google Chrome has no Linux build for ARM; Ubuntu's Chromium comes as a snap. Snaps can only read
  # files under your home folder, so keep the channel folder there (the default).
  command -v chromium >/dev/null || command -v chromium-browser >/dev/null || sudo snap install chromium
  (chromium --version || chromium-browser --version) 2>/dev/null || true
  echo "  ARM server: using Chromium. Keep the channel folder under $HOME."
fi

say "ffmpeg filters the pipeline uses"
# read the whole output first: with pipefail, `ffmpeg ... | grep -q` fails when grep stops early (SIGPIPE)
version="$(ffmpeg -hide_banner -version)"; echo "${version%%$'\n'*}"
filters="$(ffmpeg -hide_banner -filters 2>/dev/null)"
for f in loudnorm alimiter ebur128 atempo blackdetect silencedetect; do
  grep -qw "$f" <<<"$filters" || { echo "ffmpeg lacks the $f filter" >&2; exit 1; }
done
echo "  ok"

say "Claude CLI"
if ! command -v claude >/dev/null && [[ ! -x "$HOME/.local/bin/claude" ]]; then
  curl -fsSL https://claude.ai/install.sh | bash
fi
if ! grep -q '.local/bin' "$HOME/.bashrc" 2>/dev/null; then
  echo 'export PATH="$HOME/.local/bin:$PATH"' >> "$HOME/.bashrc"
fi
export PATH="$HOME/.local/bin:$PATH"
claude --version

say "Timers keep running after you log out (linger)"
sudo loginctl enable-linger "$USER"
loginctl show-user "$USER" -p Linger

say "Disk, memory, time zone"
df -h "$HOME" | tail -1 | awk '{print "  disk: " $4 " free of " $2}'
free -h | awk '/Mem:/ {print "  memory: " $2 " (4 GB or more is comfortable)"}'
echo "  server clock: $(timedatectl show -p Timezone --value 2>/dev/null || echo unknown) (the jobs use the channel's own time zone)"

cat <<'EOF'

Done. Next (docs/vps-setup.md, step 4 on):
  1. Start a tmux session, so setup survives a dropped connection:   tmux new -s yt
  2. Sign Claude in:                                                  claude      (then /login)
  3. Add the plugin, inside Claude:   /plugin marketplace add sonik19/yt-automation
                                      /plugin install yt-automation@yt-automation
  4. Restart Claude (/exit, then claude) and run:                     /yt-automation:setup
EOF
