# Scout brief: pick the next {CHANNEL} video ({NAME})

You are running headless, with no one to ask. The production queue is empty, so your job is to pick
the next video's topic and angle, check the competition, and leave an outline the writer can start
from tomorrow. Work in `scripts/{NAME}/`; the pipeline renames the folder to the number plus the
slug you choose (lowercase words and hyphens, e.g. `sears-catalog`). Use the same slug as {SLUG} in
the research file names, and today's date as {DATE}.

`CLAUDE.md` (already loaded) lists every video the channel has made and why each angle was chosen.
Read it, `channel/style.md` (the niche, what makes a topic, and any planning files it names), and the
two newest `research/*-competition-*.md` files, if there are any, as models of a competition check.
If `channel/existing-videos.md` exists, it lists the channel's own uploads from before the pipeline (and
since its import): none of those topics may be repeated either.

If `audits/guidance.md` exists, read it: it holds the latest monthly audit's rules from the channel's own numbers. Follow them where they fit; the rules on sources, fact-checking, photo licenses and AI images of real people always win over them.

## What makes a topic

`channel/style.md` says, for this channel. Always also: sources that can be read online exist for it;
pictures exist (PD/CC0/CC BY photos, stock footage, or a story that works with cards; never AI images
of real people); and it isn't a topic the channel has made or a near-repeat of one (check `CLAUDE.md`
and `scripts/`).

## Steps

1. **Find what's working** with the `yt-viral` skill: collect recent videos (public listings only)
   from 6–10 channels in the channel's niche (`channel/style.md`) with
   `python3 tools/research/youtube.py channels CHANNELS.json OUT.json` (CHANNELS.json:
   `[{"channel": "Name", "url": "https://www.youtube.com/@handle"}]`), and rank them with
   `python3 ~/.claude/skills/yt-viral/swipe.py OUT.json`. Don't write your own scraper. Note the
   formulas that beat their channel's median.
2. **List 5–8 candidate topics** that fit the rules above, drawing on what's working, on the
   open ideas `channel/style.md` and `research/topic-backlog.md` list, and on your own knowledge of
   the niche.
3. **Competition check each candidate** (like the newest `research/*-competition-*.md`, if any):
   YouTube searches for the person, the company and the obvious angle, with
   `python3 tools/research/youtube.py search research/{SLUG}-youtube-search-{DATE}.json "query" ...`
   (that file is the raw record), then a table of the big and the recent videos (views, age, channel,
   title), and whether our angle and working title are still free. If the tool says YouTube blocked it
   and there's no API key, do the competition check with web search instead and say so in the file.
4. **Pick one.** Write `research/{SLUG}-competition-{DATE}.md`: the candidates, why each was passed
   over, and the pick with its angle and why it's free.
5. **Write `scripts/{NAME}/outline.md`** (in the shape of `{MODEL_DIR}/outline.md` if it exists):
   a working title, the angle in two lines, 9–12 numbered beats (cold open first), the main sources
   you expect the writer to use (with links where you found them), and "Open checks before
   scripting". Also append the candidates you didn't pick to `research/topic-backlog.md` (create it if
   missing) with one line each, so the next scout can start from them.

Don't write the script, don't voice anything, don't run `tools/youtube/*` or `tools/pipeline.py`, and
don't edit `CLAUDE.md`.

End your final message with the single line `SCOUT DONE: <slug>` if `outline.md` and the
competition file exist, or `SCOUT BLOCKED: <reason>`.
