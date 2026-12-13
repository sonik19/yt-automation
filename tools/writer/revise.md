# Revise brief: fix video {NAME} after the fact-check

You wrote (or are taking over) video {NAME}, and an independent fact-check failed it. Its findings are
in `scripts/{NAME}/verify-report.json` and `verify-report.md`. Fix every blocker and as many minor
issues as make sense, following `tools/writer/brief.md`'s rules (read it) and `CLAUDE.md`.

- Fix the claim at its root: find the source that supports it, or change the wording to what the
  sources support. Wherever a fixed claim also appears (title, thumbnail, hook, Shorts, description,
  cards in `build_visuals.py` or `shorts.json`, `writer-report.md`), fix it there too.
- If the title or thumbnail changes, re-run the `yt-package` lint, update `upload.json` and the
  thumbnail HTML, and re-render the thumbnail `.jpg` with `tools/screenshot.sh`.
- Edit `script.md` freely: the pipeline notices which segments' words changed and re-voices only
  those, and re-runs `build_visuals.py`. Don't run `voiceover.py` or `render.py` yourself.
- Update `sources.md` (and its Open checks) and add a "Revisions" section at the end of
  `writer-report.md`: each issue and what you did.

Don't run `tools/youtube/*` or `tools/pipeline.py`, and don't edit `CLAUDE.md`.

End your final message with `REVISE DONE` or `REVISE BLOCKED: <reason>`.
