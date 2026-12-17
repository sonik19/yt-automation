---
name: new-video
description: Queue a new video topic for the yt-automation pipeline - shape a topic and angle with the creator, check it isn't a repeat, and add it to the queue (optionally running it now). Use for "make a video about", "queue a topic", "next video", "add this idea".
argument-hint: "[topic idea]"
---

# Queue a new video

Work in the channel folder (the one with `channel.json`; ask if the current folder isn't one).
Read `channel/style.md` and the video list in `CLAUDE.md` first.

1. **Shape the idea** (`$ARGUMENTS`, or ask): the subject, the angle nobody has taken, and why it fits
   the channel's topic rules. If the creator has only a rough idea, offer two or three angles. If
   `research/topic-backlog.md` exists, mention any close candidates from it.
2. **Check it isn't a repeat** against `CLAUDE.md`'s list and `scripts/`. Offer a quick competition
   check with the `yt-viral` skill if they want one (it reads public YouTube listings only).
3. **Name it**: the next free number plus a short slug, e.g. `17-sears-catalog`
   (`ls scripts` for the highest number).
4. **Queue it**:
   ```bash
   python3 tools/pipeline.py new NN-slug "<one paragraph: the subject, the angle, sources they know of>"
   ```
   This writes `scripts/NN-slug/topic.md`; edit it to add anything more they said (beats, sources,
   things to avoid). The writer reads it.
5. **When it runs**: the nightly job picks the first queued video at 01:00 (`python3 tools/pipeline.py status`
   shows the queue and the next free slots). Offer to start it now in the background instead:
   `python3 tools/pipeline.py run NN-slug` (1–3 hours; uses their Claude plan and ElevenLabs credits).
   With `require_script_approval` on, it stops after writing: tell them to read
   `scripts/NN-slug/script.md` and `writer-report.md`, then `python3 tools/pipeline.py queue NN-slug --approved`.
