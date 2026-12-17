#!/usr/bin/env bash
# Copy the project from this Mac to the Ubuntu server, everything the pipeline needs that isn't in git:
# .env, the YouTube token, scripts/, research/, music/, brandkit/, videos/, analytics/, audits/, the git
# history, and your YouTube skills (~/.claude/skills, ~/.claude/youtube). build/ (a disposable cache,
# ~30 GB) is left out unless you pass --with-build.
#
#   tools/server/copy-to-server.sh user@server [remote-folder]      (default remote folder: yt-videos)
#
# Safe to run again: rsync only sends what changed. Nothing on the Mac is deleted or changed.
# Stop the Mac's own runs before the last copy, or the two copies drift apart (see README.md).
set -euo pipefail
with_build=0; args=()
for a in "$@"; do [[ "$a" == "--with-build" ]] && with_build=1 || args+=("$a"); done
host="${args[0]:?usage: copy-to-server.sh user@server [remote-folder] [--with-build]}"
dest="${args[1]:-yt-videos}"
[[ "$dest" != *" "* ]] || { echo "Pick a remote folder without spaces." >&2; exit 1; }
ROOT="$(cd "$(dirname "$0")/../.." && pwd)"
excludes=(--exclude '.DS_Store' --exclude '__pycache__/' --exclude '.pipeline.lock' --exclude '._*')
[[ $with_build == 1 ]] || excludes+=(--exclude '/build/')

echo "Copying $ROOT -> $host:$dest"
ssh "$host" "mkdir -p '$dest' ~/.claude"
rsync -az --progress "${excludes[@]}" "$ROOT/" "$host:$dest/"
for d in skills youtube; do
  [[ -d "$HOME/.claude/$d" ]] && rsync -az --exclude '.DS_Store' "$HOME/.claude/$d/" "$host:.claude/$d/"
done
ssh "$host" "chmod 600 '$dest/.env' '$dest/.youtube-token.json' 2>/dev/null; true"
echo
echo "Copied. On the server:  cd ~/$dest && bash tools/server/setup.sh"
