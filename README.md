# yt-automation

Tools behind a faceless YouTube channel of narrated business stories: a nightly pipeline that picks a topic, writes and fact-checks the script with headless Claude Code, voices it with ElevenLabs, renders the video and Shorts with ffmpeg, uploads them through the YouTube Data API and schedules them.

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
