# yt-automation

Tools behind a faceless YouTube channel of narrated business stories: a nightly pipeline that picks a topic, writes and fact-checks the script with headless Claude Code, voices it with ElevenLabs, renders the video and Shorts with ffmpeg, uploads them through the YouTube Data API and schedules them.

## Built on

The writing, packaging and audit steps are based on [youtube-agent-skill](https://github.com/Jakeschincariol/youtube-agent-skill) (MIT), a set of Claude skills for running a YouTube channel. The headless Claude runs use them at each step:

- `yt-viral`: the scout ranks what's working in the niche before picking a topic.
- `yt-script`: hooks written off its formulas and scored with `hookscore.py`, then the full script.
- `yt-shorts`: the Shorts cut from each long video.
- `yt-package`: titles and thumbnail text linted together with `title.py`.
- `yt-seo` and `yt-chapters`: descriptions, tags and chapters.
- `yt-audit`: the monthly channel audit, whose guidance feeds back into the scout and writer.

The skills aren't included here; install them into `~/.claude/skills/`, and keep the voice profile in `~/.claude/youtube/voice.md`.

## Layout

- `tools/pipeline.py`: the daily pipeline (scout → write → verify → voice → visuals → render → shorts → package → qc → upload → schedule). State per video in `scripts/NAME/pipeline.json`.
- `tools/writer/`: briefs for the headless Claude runs (scout, writer, fact-check, revise).
- `tools/video/`: voiceover, stock/Commons media, graphics, render, Shorts, QC.
- `tools/youtube/upload.py`: resumable uploads, thumbnails, captions, scheduling (standard library only).
- `tools/cleanup.py`: monthly disk cleanup, keeps the project under a size limit.
- `launchd/`: macOS LaunchAgents (replace `YOUR_USER`, copy to `~/Library/LaunchAgents/`).
- `scripts/NN-name/build_visuals.py`: per-video shot timing.
- `pipeline-config.json`: slots, Shorts timetable, budgets, autonomy switches.

## Setup

Needs Python 3, ffmpeg, Pillow, and a `.env` in the project root (never committed) with `ELEVENLABS_API_KEY`, `ELEVENLABS_VOICE_ID`, `ELEVENLABS_MODEL_ID`, `PIXABAY_API_KEY`, `YOUTUBE_CLIENT_ID`, `YOUTUBE_CLIENT_SECRET`. Run `python3 tools/check_setup.py`, then `python3 tools/youtube/upload.py auth`.
