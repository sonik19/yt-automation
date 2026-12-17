---
name: update
description: Bring a channel folder's copy of the yt-automation engine up to the installed plugin's version, after a plugin update. Use for "update the pipeline", "update the engine", or after /plugin update.
disable-model-invocation: true
---

# Update the engine in a channel folder

Each channel folder runs its own copy of the engine (`tools/`), so a plugin update doesn't change it
until you copy it over. Channel files, keys, videos and drafts are never touched.

1. Find the channel folder (the one with `channel.json`; ask if unsure). Read `tools/VERSION` there and
   `${CLAUDE_PLUGIN_ROOT}/.claude-plugin/plugin.json`'s `version`.
2. Make sure no run is in progress (`ls .pipeline.lock` plus `pgrep -f pipeline.py`); if one is, wait.
3. If the creator edited engine files by hand (their pronunciations live in `channel/pronunciation.json`,
   not the engine, so those are safe), diff them first: `diff -r "${CLAUDE_PLUGIN_ROOT}/tools" tools`, and carry their changes over after.
4. ```bash
   python3 "${CLAUDE_PLUGIN_ROOT}/tools/init_channel.py" update .
   ```
5. `python3 tools/init_channel.py check .` and `python3 tools/pipeline.py run --dry-run`.
   If `tools/schedule.py` changed, reinstall the jobs: `python3 tools/schedule.py install`.
6. Tell them the old and new version and anything that changed that affects them.
