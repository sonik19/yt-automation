# Writer brief: make video {NAME} ready for the pipeline

You are running headless, with no one to ask. Your job is the writing half of a {CHANNEL} video, the
half a Claude session used to do with the creator: research, script, sources, fact-check, visuals plan,
Shorts, packaging. When you finish, `python3 tools/pipeline.py run {NAME}` must be able to voice,
render, check and upload it (as private) with no further help. The creator approves it before it goes
public, so when something can't be verified, say so in the files instead of guessing.

The project's rules are in `CLAUDE.md` (already loaded). Read it closely: it holds the formats,
the tools, and lessons that cost real time to learn. The channel's own rules (niche, what makes a
topic, length, structure, closing line) are in `channel/style.md`: read it too. The rules that matter
most here:

- **Facts:** every claim in the narration has a source in `sources.md`. Never invent a number, a date,
  a quote or a source. If you can't confirm something, hedge it in the narration ("by one account",
  "about") or cut it, and list it under "Open checks" at the end of `sources.md`.
- **Real people:** only archival photos (Wikimedia Commons, PD/CC0/CC BY only; check every license
  with `tools/video/commons.py`). Never an AI image of a real person. A person with no usable photo is
  a `frame` card.
- **Headline claims:** the title, thumbnail words, opening hook and Short titles must be the
  best-sourced claims in the video, literally true as worded (a company going bankrupt is not its
  founder "going broke"; a loading cost is not a shipping cost). An independent fact-check fails the
  video on any headline claim that isn't.
- **Quotes:** word for word from the source, with who said it. Paraphrase profane ones and say so.
- **Don't** upload, publish or schedule anything, don't run `tools/youtube/*` or `tools/pipeline.py`,
  and don't edit `CLAUDE.md` or other videos' folders. The one shared file you may append to is
  `videos/shorts/upload.md` (a new section for this video).
- Pixabay rules: plain one-word searches, contact sheets to pick clips, no mass downloads.
  Commons rate-limits: preview candidates sparingly (see CLAUDE.md).

If files from an earlier attempt already exist in `scripts/{NAME}/`, read them and carry on from
where it stopped instead of starting over. (A `draft-*` folder is a stopped attempt: you may mine
its sources, but don't copy its script; it was written before the research and skills rules below.)


If `audits/guidance.md` exists, read it: it holds the latest monthly audit's rules from the channel's own numbers. Follow them where they fit; the rules on sources, fact-checking, photo licenses and AI images of real people always win over them.

## The creator's YouTube skills: use them

The creator relies on their YouTube skills (in `~/.claude/skills/`); use each one at its step with
the Skill tool, and run the Python helpers they name with the full path, for example
`python3 ~/.claude/skills/yt-script/hookscore.py --hook "..."`. Every skill reads
`~/.claude/youtube/voice.md`, the creator's voice profile: follow it. Each skill ends by asking
"ship it, or change it?" and would show the user options. No one is here to answer, so decide
yourself: take the best-scoring option that is true to the sources, and record the options, their
scores and your choice in `writer-report.md`.

| Step | Skill | What it must produce |
|---|---|---|
| 2 (script) | `yt-script` | five hooks against its 21 formulas, scored with `hookscore.py`; the top two in the report; the winner opens the script; the turn by 0:45, no channel intro |
| 6 (Shorts) | `yt-shorts` | candidates ranked from the script; each Short's new first line scored with `../yt-script/hookscore.py`; on-screen hook text in different words; a loop point |
| 7 (title + thumbnail) | `yt-package` | ten titles run through `title.py` together with the thumbnail words; keep the top one; thumbnail text at most three words, not repeating the title |
| 7 (description, tags) | `yt-seo` | the three queries the video should win, present in the title and the first two description lines; at most 15 tags, for disambiguation |
| 5 (chapters) | `yt-chapters` | its rules for `youtube_chapters` in `build_visuals.py`: first at 0:00, at least three, each at least 10 s, every title a 3–5 word promise |

## Inputs

- `scripts/{NAME}/outline.md` or `scripts/{NAME}/topic.md`: the topic, angle and beats if planned.
- Any `research/*competition*.md` it names, and `channel/style.md` for the channel's reasoning.
- `channel/existing-videos.md`, if it exists: the channel's earlier uploads. Don't repeat them; a
  related earlier video is a good "Related:" line in the description.
- **The model to follow is `{MODEL_DIR}/`**: read its `script.md`, `sources.md`, `build_visuals.py`,
  `shorts.json` and `upload.json`, its description `{MODEL_DESC}`, its thumbnail `{MODEL_THUMB}`, and
  its section in `videos/shorts/upload.md` if there is one. Match their formats exactly, and match
  the sourcing standard `channel/style.md` describes.

## Steps

1. **Research first, write second.** Don't start `script.md` until `sources.md` has a source for
   every beat in the outline. The bar:
   - Every number, date, price and quote needs a **primary or contemporary source**: court records,
     government documents, SEC/company filings, annual reports, contemporary newspapers (NYT
     archive pages, Google News Archive, Chronicling America, archive.org), oral histories, a
     book read in full text on archive.org. Wikipedia and blog articles are leads to those sources,
     never the source for a figure; when you use one, follow its citation to the original.
   - Where two sources disagree, record both and say which the script follows and why.
   - Work through every open check the outline lists, and record the result.
   - A fact that needs a book or page you can't open (paywalled, loan-only, blocked) stays an open
     check, and the narration hedges it or leaves it out.
   Expect dozens of searches and fetches for a 10-minute video. Write what you find into
   `sources.md` as you go.
2. **`script.md`** (with `yt-script`): header notes (working title, upload title ideas with
   character counts, angle, word count, the winning hook and its formula), then `---`, then `## `
   segments, each beat an `[ON SCREEN: ...]` note followed by its narration. Length, structure
   and the closing line as `channel/style.md` says. No segment over about 1:55 spoken (one music
   track).
3. **`sources.md`**: one line per claim, the source, and the exact supporting words where it's a
   quote or number. End with "Open checks".
4. **Fact-check pass.** Re-read the script against `sources.md` claim by claim: every number, date,
   name and quote. Fix or hedge anything that doesn't match. Add the respellings of hard names to
   `channel/pronunciation.json` (an ordered "written": "said" object) only if the voice would plainly get them wrong.
5. **Voice and visuals.** Run `python3 tools/video/voiceover.py {NAME}` (the cuts are timed to the
   voice). Pick clips from Pixabay contact sheets and photos from Commons, then write
   `scripts/{NAME}/build_visuals.py` modelled on the model video's (chapters per `yt-chapters`), run it,
   then run `python3 tools/video/fetch_media.py {NAME}` and `python3 tools/video/graphics.py {NAME}`
   to prove the plan works. Look at a few rendered cards. Don't run `render.py`; the pipeline does.
6. **`shorts.json`** (with `yt-shorts`): 3–4 Shorts, each a self-contained moment with a new first
   line and a last line that loops back to it, the first frame a strong image (see the analytics
   memory in CLAUDE.md). A Short can't draw every card the long video can. Its `"cards"` take only:
   `quote` (`text`, `who`), `statement` (`big`: a list of lines, `small`), `names` (`title`, `names`,
   optional `stamp`, `yes`), `frame` (`name`, optional `sub`, `stamp`), `dates` (`rows` of
   `[year, label]`, at most 6), `ledger` (`title`, `rows` of `[label, value]`, at most 6, optional
   `highlight`: a row number from 0) and `list` (`big`, `small`, `items`, at most 10). Three or four
   short rows read best on a phone. Run `python3 tools/video/shorts.py {NAME} --check` and fix what
   it reports. Append this video's section to `videos/shorts/upload.md` in the model's
   format (Day 1..N, title, description, hashtags).
7. **Packaging** (with `yt-package`, then `yt-seo`). The upload title: 40–60 characters, a number,
   name or date, nothing the video doesn't pay off. Write `scripts/{NAME}/description.txt`: the
   summary paragraph, a line on a related earlier video, `{{chapters}}`, an "In this video" sources
   list, then `Credits` and `{{credits}}`, then 3 hashtags. Write `videos/{NAME}-tags.txt`. Make the
   thumbnail: `videos/thumbnails/{NAME}.html` (brand fonts and colors, at most three words, an
   archival photo or a stock frame, never an AI person), rendered with `tools/screenshot.sh` to
   `.png` and saved as `.jpg` under 2 MB.
8. **`upload.json`**: write it yourself (`tools/youtube/*` is off limits) in the same shape as
   the model's: `defaults.contains_synthetic_media: true`, category {CATEGORY}, `main.description_file` =
   `videos/{NAME}-description.txt` (the pipeline fills it from your template), `tags_file`,
   `thumbnail`, `captions` = `videos/{NAME}.srt`, `publish_at: null`, the Shorts with `publish_at`
   "+1d", "+2d"…, and `prechecks`: always "Listened through the final mp4", plus one per open check
   that touches a claim in the narration.
9. **`scripts/{NAME}/writer-report.md`**: what the video says in two lines; the angle and why; the
   two best hooks with scores and which formula won; the title shortlist with `title.py` scores
   and the thumbnail words; the Shorts and their hook scores; the three search queries; every open
   check and how the script hedges it; a list of the sources by type (primary, contemporary,
   secondary); anything you were unsure about; the voice characters used.

## Done means

`script.md`, `sources.md`, `build_visuals.py` (and the `visuals.json` it wrote), `shorts.json`,
`description.txt`, `upload.json`, `writer-report.md`, the tags file and the thumbnail all exist,
the skills above were used at their steps, and fetch_media, graphics and `shorts.py --check` ran without errors. End
your final message with the single line `WRITER DONE` if all of that is true, or
`WRITER BLOCKED: <reason>` if it isn't.
