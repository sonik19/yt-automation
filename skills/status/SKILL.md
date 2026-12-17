---
name: status
description: Report on the yt-automation pipeline - what's queued, running, failed, held or scheduled, what went public, the next free slots, and anything that needs the creator. Use for "status", "what's happening with my videos", "did it upload", "what's next".
---

# Pipeline status

Work in the channel folder (the one with `channel.json`).

1. `python3 tools/pipeline.py status`: every video, its state, and the next free publish slots.
2. Today's and yesterday's logs: `logs/pipeline-YYYY-MM-DD.log` (newest first; the last 40 lines of each
   are usually enough). On a Mac, also `~/Library/Logs/<slug>-pipeline.log`; on Linux,
   `journalctl --user -u <slug>-pipeline -n 80` (slug: `channel.json`).
3. For any video that is scheduled or uploaded, `python3 tools/youtube/upload.py status NAME` shows
   YouTube's own view (private/public, processing, publishAt).
4. `python3 tools/schedule.py status`: are the nightly jobs installed?
5. `PIPELINE_PAUSED` in the folder? `run_on` set to another machine?

Report in plain words, newest first: what went out (with links), what's scheduled and when, what's
running or waiting (and for what: usage limit, credits, the creator's approval), and anything failed,
stuck or held with the one-line reason. Note any `qc_overrides` in a video's `pipeline.json` (a video that
went out despite a failed check). End with what, if anything, the creator needs to do; if something is
broken, offer `/yt-automation:doctor`.
