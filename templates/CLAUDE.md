# CLAUDE.md

This folder makes videos for **{NAME}** ({HANDLE}) with the yt-automation pipeline: research, script,
voice, visuals, render, Shorts, packaging, upload and scheduling, run every night by
`tools/pipeline.py`. The engine's rules and tools are in the file below; this file is the channel's.

@tools/ENGINE.md

## The channel

- Niche: {NICHE}
- What makes a topic, length, structure, closing line: `channel/style.md` (the scout and writer read it).
- Brand: `channel.json` (colors by role, fonts, logo, end-card line).
- Schedule and autonomy: `pipeline-config.json` (`long_slots`, `shorts_schedule`, `auto_topics`,
  `auto_approve`, `require_script_approval`).

## Videos

Add one line per video as it's made: folder, upload title, length, what the angle was and why.
The scout reads this list so it never repeats a topic. An existing channel's earlier uploads are in
`channel/existing-videos.md` (from `tools/youtube/channel_import.py`).
