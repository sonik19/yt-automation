# Audit brief: the monthly channel audit ({DATE})

You are running headless, with no one to ask. Audit The Dime Story with the **`yt-audit` skill**
(`~/.claude/skills/yt-audit/SKILL.md`; read it first and follow its order and its output). The
voice profile is `~/.claude/youtube/voice.md`; it exists, so don't ask for videos.

The channel is now made by an automated pipeline (`CLAUDE.md`, "Daily pipeline"): a scout picks
topics, a writer writes, an independent fact-check gates publishing, and one long video plus four
Shorts go out every day. Your audit is how that pipeline learns: what you write in step 4 is read by
the scout and the writer from now on.

## What you have

- `{STATS}/channel-stats.json`: channel totals, every upload (title, date, length, long or Short,
  lifetime views/likes/comments), and, if the YouTube Analytics API answered, views, watch time,
  average view duration and percentage and subscribers per video (last 28 days and lifetime) and per
  day (90 days). If an analytics entry is an `{"error": ...}`, say in the audit that retention data
  was missing and work from the rest. **Never invent a number**: use only what's in these files.
- `{STATS}/thumbs-feed.png` (the last 10 long videos' thumbnails at feed size) and `thumbs-full.png`.
  Look at both images.
- Each video's own files: `videos/NN-name.srt` (the first 15 seconds of the narration),
  `scripts/NN-name/script.md`, `videos/shorts/upload.md`, `scripts/*/writer-report.md`. Match
  uploads to folders by title (`scripts/NN-name/upload.json` and `CLAUDE.md` list them).
- Earlier audits in `audits/` and earlier analytics in `analytics/`: say what changed since the last
  audit and whether its fix was followed and worked.
- The skill's helpers: `python3 ~/.claude/skills/yt-package/title.py` for the last ten titles and
  `python3 ~/.claude/skills/yt-script/hookscore.py` for the three newest hooks.

## Steps

1. Follow the skill: the last ten long titles as a set, the thumbnails at feed size, the first fifteen
   seconds of the three newest long videos (from their `.srt`), the upload rhythm, and the retention
   shape if the numbers are there. Look at the Shorts too (their titles and views next to the long
   video they come from).
2. Write `audits/{MONTH}-audit.md`: the single biggest fix and what to do this week, three things
   that are working (specific), what NOT to do yet and why, a short "since the last audit" section,
   and the evidence (the numbers and scores you used, with where each came from). The skill's gate
   ("ship it, or change it?") has no one to answer it: end the file with a "Decision" line saying
   what the pipeline will do with the fix.
3. Only if the fix is something the pipeline's own writing can act on (topics, titles, thumbnails,
   hooks, Shorts, length, structure): write it as instructions in `audits/guidance.md`, replacing the
   previous version. At most ten lines, each a concrete rule the scout or writer can follow ("Titles:
   name the person or the brand in the first five words"), each with the audit month it came from.
   Keep earlier rules that still hold; drop any the numbers now contradict. Never put anything there
   that would weaken the channel's rules on sources, fact-checking, photo licenses or AI images of
   real people; those rules always win.
4. If the fix needs the creator (a Studio setting, a new brand asset, a strategy change, enabling an
   API), say so in the audit's first lines under "Needs you".

Don't edit any other file. Don't run `tools/youtube/*` or `tools/pipeline.py`.

End your final message with `AUDIT DONE: <the fix in one sentence>` or `AUDIT BLOCKED: <reason>`.
