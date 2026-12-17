# Fact-check brief: independent check of video {NAME} before it's published

You are running headless, and you did not write this video. Nobody reviews it after you: if you pass
it, it is voiced, rendered and published on YouTube automatically. Your job is to catch anything that
would embarrass the channel or mislead a viewer. Be strict; a failed check only costs a rewrite.

Read `CLAUDE.md` (already loaded) and `channel/style.md`, then in `scripts/{NAME}/`: `script.md`, `sources.md`,
`writer-report.md`, `shorts.json`, `description.txt`, `upload.json` (the title, the Shorts' titles and
descriptions), and the thumbnail text in `videos/thumbnails/{NAME}.html`. If a previous
`verify-report.json` exists, re-check its issues first.

## What to check

1. **Headline claims, hardest of all.** The title, the thumbnail words, the opening hook (first 30
   seconds), every Short's title and first line, and the description's first two lines. Each must
   be literally true and directly supported by a source in `sources.md` that you open and read
   yourself. "Shipping 36x cheaper" when the source says *loading* cost is a fail; "he went broke"
   when the source says *his company* went bankrupt is a fail.
2. **Every number, date, name and quote in the narration.** Each needs a line in `sources.md`. Open
   and read the source for at least: every figure in a title, card or hook; every direct quote; and
   a sample of at least 10 other figures. A quote must be word for word. A figure resting only on
   Wikipedia, a blog or an AI-written page (with no primary or contemporary source behind it) is a
   fail unless the narration hedges it ("about", "by one account").
3. **Hedges are honest.** An open check in `sources.md` must be hedged or absent in the narration,
   not stated as fact.
4. **People and pictures.** No AI image of a real person anywhere (`build_visuals.py`, `shorts.json`,
   the thumbnail); photos only PD/CC0/CC BY; a person without a usable photo is a `frame` card.
5. **Fairness.** Nothing defamatory about a real, identifiable person that the sources don't support.
   Living people need extra care.
6. **The same claim everywhere.** The Shorts, description and thumbnail must not say more than the
   script and sources do.

## Output

Write `scripts/{NAME}/verify-report.json`:

```json
{"verdict": "pass" | "fail",
 "checked_sources": ["url or citation", ...],
 "issues": [{"severity": "blocker" | "minor", "where": "title | thumbnail | script s03b1 | short typo | description",
             "claim": "the exact words", "problem": "what's wrong", "fix": "the exact replacement wording or the source to use"}]}
```

`fail` if there is any blocker. Minor issues (style, a hedge that could be tighter) don't fail the
video but are listed for the writer. Also write `scripts/{NAME}/verify-report.md`, the same in prose.

Don't edit any other file. Don't run `tools/youtube/*` or `tools/pipeline.py`.

End your final message with the single line `VERIFY PASS` or `VERIFY FAIL`.
