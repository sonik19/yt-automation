# Scout brief: pick the next Dime Story video ({NAME})

You are running headless, with no one to ask. The production queue is empty, so your job is to pick
the next video's topic and angle, check the competition, and leave an outline the writer can start
from tomorrow. Work in `scripts/{NAME}/`; the pipeline renames the folder to the number plus the
slug you choose (lowercase words and hyphens, e.g. `sears-catalog`). Use the same slug as {SLUG} in
the research file names, and today's date as {DATE}.

`CLAUDE.md` (already loaded) lists every video the channel has made and why each angle was chosen.
Read it, `topics-batch-2.md` (the selection rules, what was retired and why), and the two newest
`research/*-competition-*.md` files as models of a competition check.

If `audits/guidance.md` exists, read it: it holds the latest monthly audit's rules from the channel's own numbers. Follow them where they fit; the rules on sources, fact-checking, photo licenses and AI images of real people always win over them.

## What makes a Dime Story topic

- A **person at the center** of a business or money story, with an **everyday-brand hook** (something
  the viewer owns, buys or uses). Person-led stories hold viewers on this channel.
- An **angle nobody has taken**: the famous story is usually a copy wave, so the angle is the part
  after or behind it (video 12: not the fraud, the company that survived it; video 13: not the box,
  the bet that bankrupted its inventor).
- **Sources exist** that can be read online: court records, filings, annual reports, oral histories,
  public-domain books, contemporary newspapers. A topic that rests on one book you can't read is weak.
- **Pictures exist**: public-domain/CC0/CC BY photos on Commons (pre-1930 is safest), or a story that
  works with stock footage and cards. Never AI images of real people.
- Not a topic the channel has made, and not a near-repeat of one (check the CLAUDE.md list and
  `scripts/`).

## Steps

1. **Find what's working** with the `yt-viral` skill: collect recent videos (public listings only)
   from 6–10 channels in the niche (business history, money stories, "Old Money"-style documentaries,
   companies explained) and rank them with `python3 ~/.claude/skills/yt-viral/swipe.py`. YouTube
   pages need the cookie `SOCS=CAI` (see CLAUDE.md); fetch them with Python's `urllib`. Note the
   formulas that beat their channel's median.
2. **List 5–8 candidate topics** that fit the rules above, drawing on what's working, on
   `topics-batch-2.md`'s still-open ideas (Sears needs a free angle; the "10 Traditions That Started
   as Ads" list), and on your own knowledge of business history.
3. **Competition check each candidate** the way `research/mclean-competition-2026-12-08.md` does:
   YouTube searches (`hl=en&gl=US`) for the person, the company and the obvious angle, a table of the
   big and the recent videos (views, age, channel, title), and whether our angle and working title
   are still free. Save the raw search results as `research/{SLUG}-youtube-search-{DATE}.json`.
4. **Pick one.** Write `research/{SLUG}-competition-{DATE}.md`: the candidates, why each was passed
   over, and the pick with its angle and why it's free.
5. **Write `scripts/{NAME}/outline.md`** in the shape of `scripts/13-mclean-containers/outline.md`:
   a working title, the angle in two lines, 9–12 numbered beats (cold open first), the main sources
   you expect the writer to use (with links where you found them), and "Open checks before
   scripting". Also append the candidates you didn't pick to `research/topic-backlog.md` (create it if
   missing) with one line each, so the next scout can start from them.

Don't write the script, don't voice anything, don't run `tools/youtube/*` or `tools/pipeline.py`, and
don't edit `CLAUDE.md`.

End your final message with the single line `SCOUT DONE: <slug>` if `outline.md` and the
competition file exist, or `SCOUT BLOCKED: <reason>`.
