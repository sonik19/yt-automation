# Format example (not a real video)

The writer copies **formats** from a finished video. A new channel has none yet, so it copies these.
Everything in square brackets is a placeholder: none of it is a fact, and none of it may be used as one.
Once the channel has a finished video, set `"model_video"` in `channel.json` to its folder name (or leave
it out: the pipeline then uses the newest complete video).

| File | Where the real one lives | What it is |
|---|---|---|
| `outline.md` | `scripts/NN-name/outline.md` | the scout's plan: working title, angle, beats, sources, open checks |
| `script.md` | `scripts/NN-name/script.md` | header notes, `---`, then `## ` segments; each beat is an `[ON SCREEN: ...]` line and its narration |
| `sources.md` | `scripts/NN-name/sources.md` | one line per claim, sections by segment, "Open checks" last |
| `build_visuals.py` | `scripts/NN-name/build_visuals.py` | writes `visuals.json`, timing cuts to the voice |
| `shorts.json` | `scripts/NN-name/shorts.json` | the vertical Shorts: their own narration lines and shots, plus vertical cards |
| `upload.json` | `scripts/NN-name/upload.json` | the YouTube plan for the video and its Shorts |
| `description.txt` | `scripts/NN-name/description.txt` | description template; the pipeline fills `{{chapters}}` and `{{credits}}` |
| `thumbnail.html` | `videos/thumbnails/NN-name.html` | 1280x720 page rendered to the thumbnail jpg |
| `shorts-upload.md` | a section of `videos/shorts/upload.md` | the Shorts' titles, descriptions and days |
