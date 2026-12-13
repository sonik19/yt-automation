# Repair brief: one targeted fix for video {NAME}

You are running headless, with no one to ask. The daily pipeline stopped on video {NAME} at one
specific problem, described below. Fix **only that problem**, in as few edits as possible. Don't
rewrite the script, re-research the story, re-voice anything, or render the video: the pipeline
re-runs the affected steps itself after you finish.

Read `CLAUDE.md` (already loaded) and `tools/writer/brief.md` for the channel's rules (sources, photo
licenses, thumbnails, `upload.json` shape). Look at `scripts/{NAME}/` and the files the problem names.

## The problem

{TASK}

## Rules

- Keep every claim, title and wording that isn't part of the problem exactly as it is.
- Photos only PD/CC0/CC BY (check with `python3 tools/video/commons.py`); never AI images of real
  people. If no allowed photo exists, use a `frame` or text card instead.
- Don't run `tools/youtube/*`, `tools/pipeline.py`, `voiceover.py` or `render.py`, and don't edit
  `CLAUDE.md` or other videos' folders.
- Add one line to a "Repairs" section at the end of `scripts/{NAME}/writer-report.md`: the date, the
  problem and what you changed.

End your final message with `REPAIR DONE` or `REPAIR BLOCKED: <reason>`.
