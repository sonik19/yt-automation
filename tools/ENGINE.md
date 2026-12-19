# The yt-automation engine

How the pipeline in `tools/` works, for Claude and for the creator. A channel folder's `CLAUDE.md`
imports this file; the channel's own rules are in `channel/style.md` and `channel.json`.

## Folder layout

- `channel.json`: name, slug, handle, niche, colors by role (background, text, primary, accent, dark),
  fonts (headline and body, a Google Fonts CSS URL, the headline TTF for Pillow captions), logo,
  end-card line, YouTube category, optional `model_video`.
- `channel/style.md`: what makes a topic, length, structure, closing line. The scout, writer,
  fact-check and audit read it. `channel/pronunciation.json`: respellings for the voice.
- `pipeline-config.json`: time zone, publish slots, Shorts timetable, autonomy switches, budgets, job
  times (`jobs`), `run_on`. Missing keys take the defaults at the top of `tools/pipeline.py`.
- `.env`: keys (`ELEVENLABS_*`, `PIXABAY_API_KEY`, `YOUTUBE_CLIENT_*`, optional `PEXELS_API_KEY`,
  `NTFY_TOPIC`, `CLAUDE_CODE_OAUTH_TOKEN`). The creator fills it in. Never ask for keys in chat, and
  report them only as filled or empty. `.youtube-token.json` holds the YouTube refresh token; never print it.
- `scripts/NN-name/`: one video: `outline.md` or `topic.md`, `script.md`, `sources.md`,
  `build_visuals.py` (writes `visuals.json`), `shorts.json`, `description.txt`, `upload.json`,
  `pipeline.json` (state), `writer-report.md`, `verify-report.json`.
- `build/NN-name/`: disposable cache (voice, media, overlays, beats). `videos/`: finished mp4s,
  `.srt`, chapters, credits, descriptions, tags, `thumbnails/`, `shorts/` (and `shorts/upload.md`).
- `music/`: background tracks (`make_music.py`), `research/`, `audits/`, `analytics/`, `logs/`.

## Commands

```bash
python3 tools/check_setup.py                         # check the keys; makes a ~50-credit voice clip in output/
python3 tools/init_channel.py check .                # what's missing in this channel folder
python3 tools/make_music.py NAME SECONDS "PROMPT"    # Eleven Music instrumental -> music/NAME.mp3 (+ .txt prompt)
tools/screenshot.sh in.html out.png [width] [height] # headless Chrome render; TRANSPARENT=1 for transparency

# one video by hand, in order (NAME = e.g. 01-first-video)
python3 tools/video/voiceover.py NAME                # one TTS request per segment -> build/NAME/voice/ + timeline.json
python3 tools/video/pixabay.py sheet OUT.png "q" ... # contact sheet for picking clips by eye
python3 tools/video/commons.py search "query" ...    # Wikimedia photos with licenses (only PD/CC0/CC BY)
python3 tools/video/fetch_media.py NAME              # download every clip/photo named in visuals.json
python3 tools/video/graphics.py NAME [cards]         # badges, number cards, full-screen cards, photo stills
python3 tools/video/render.py NAME                   # -> videos/NAME.mp4 + .srt + chapters + credits
python3 tools/video/shorts.py NAME [id ...]          # vertical Shorts from shorts.json -> videos/shorts/
python3 tools/video/qc.py NAME [--fast]              # pass/fail checks + build/NAME/qc/report.md

# YouTube (scripts/NAME/upload.json is the plan; upload-state.json records what happened)
python3 tools/youtube/upload.py auth                 # one-time Google sign-in -> .youtube-token.json
python3 tools/youtube/upload.py check NAME [-v]      # validate, send nothing
python3 tools/youtube/upload.py upload NAME [item]   # upload as PRIVATE + thumbnail, captions, playlist
python3 tools/youtube/upload.py status NAME
python3 tools/youtube/upload.py replace NAME [item]  # delete the tool's own private, unscheduled drafts

# the pipeline
python3 tools/pipeline.py new NAME "topic"           # make scripts/NAME/topic.md and queue it
python3 tools/pipeline.py queue NAME [--approved]    # queue a folder with outline.md/topic.md/script.md
python3 tools/pipeline.py run [NAME] [--dry-run]     # (scout) write verify preflight voice visuals render shorts package thumbnail qc upload schedule
python3 tools/pipeline.py run --resume-only          # catch-up: only finish failed/waiting videos
python3 tools/pipeline.py retry NAME [--stage S]     # forget step S and later ones, clear stuck, run again
python3 tools/pipeline.py status                     # every video + the next free publish slots
python3 tools/pipeline.py approve NAME [--now|--at T]
python3 tools/pipeline.py audit [--force]            # monthly yt-audit -> audits/YYYY-MM-audit.md + audits/guidance.md
python3 tools/schedule.py install|remove|status      # the four scheduled jobs (launchd or systemd)
python3 tools/cleanup.py [--dry-run]                 # over the size limit: delete oldest published media
python3 tools/youtube/channel_import.py              # existing channel: read it (read-only) -> channel/import/, channel/existing-videos.md
python3 tools/research/youtube.py search OUT.json "q" ...   # YouTube search results (public page, API fallback)
python3 tools/research/youtube.py channels IN.json OUT.json # channels' recent uploads, for yt-viral's swipe.py
python3 tools/youtube/stats.py [--out DIR]           # channel numbers + thumbnail sheets -> analytics/DATE/
```

The project may live on a path with spaces: always quote paths, and use `%20` in `file://` URLs.

## How a video is made

- **Scout** (queue empty and `auto_topics` on): headless Claude with `tools/writer/scout.md` runs
  `yt-viral`, a competition check and an outline in `scripts/NN-scout/`, renamed to `NN-<slug>`.
- **Writer** (`tools/writer/brief.md`, `claude -p`, capped by `writer.max_budget_usd`): research
  first (primary or contemporary sources for every figure; Wikipedia only as a lead), then script,
  sources, voice, visuals plan, Shorts, packaging, `upload.json`, using the YouTube skills at their
  steps (`yt-script`, `yt-shorts`, `yt-package`, `yt-seo`, `yt-chapters`, from youtube-agent-skill in
  `~/.claude/skills/`). It copies formats from the model video (`channel.json` `model_video`, else the
  newest complete video, else `tools/writer/example/`). With `require_script_approval`, the run stops
  after writing until `queue NAME --approved`.
- **Verify** (`tools/writer/verify.md`): an independent fact-check that judges the title, thumbnail,
  hook, Shorts and description hardest. A fail goes to `revise.md` and back, up to `max_revisions`;
  still failing, the video is `held` and never published.
- **Voice** (ElevenLabs `/with-timestamps`): one request per `## ` segment; the character timings
  become the captions. Hard words are respelled in `channel/pronunciation.json` (an ordered `"written": "said"`
  object, applied to the narration only; captions keep the script's spelling).
- **Visuals**: `build_visuals.py` times cuts and number cards to the spoken words. Pixabay works
  best with plain one-word queries; pick clips from contact sheets. A reused clip starts further in
  each time; pin it with a shot's `"at"`. Commons rate-limits: preview sparingly, and don't download
  photos you won't use (every photo in `credits.json` ends up in the credits).
- **Cards** (`graphics.py`, rendered with headless Chrome in the channel's colors and fonts): quote,
  statement, dates, route, ledger, bars, names, curve, designers, models, list, shelftag, and frame
  (an empty picture frame with a name plate, for a person with no usable photo). `badge_sec` keeps
  the dark badge off a light card; a number card's `"to"` ends it early; `"crops"` crops a photo.
  Headlines, number cards and Shorts hooks that are too wide shrink to fit (`FIT_JS`), so a card's
  `"size"` is the largest it may be.
  `graphics.py` never deletes overlays: after removing a `"tag"`, delete its `badge_<beat>.png`.
- **Render**: shots, beats, music mix. Each music track is 2:00, so no segment should run past about
  1:55 under one track. The mix targets -14 LUFS with the true peak under -1.2 dBTP (it measures the
  encoded file and lowers the limiter until it is). Every step caches by a hash of its inputs.
- **Shorts** reuse the long video's media with their own voice lines, a new first line and a last
  line that loops back. Captions are Pillow images in the headline TTF (this ffmpeg needs no
  `drawtext`). Keep text between about 220 px and 1500 px from the top, clear of the right-hand buttons.
  `"fill": true` crops a photo to the full frame; `"hook_top"` moves the hook text down. Their cards
  can be quote, statement, names, frame, dates, ledger or list, not the long video's other types;
  `shorts.py NAME --check` says what can't be drawn, and the pipeline runs it before the fact-check.
- **QC** fails on: loudness off -14 ±1 LUFS or peak over -1 dBTP, black over 3 s, silence over
  2.5 s, a non-PD/CC0/CC BY photo, missing files, bad chapters, a Short not 1080x1920 or over 3:00,
  an invalid `upload.json`. Failures are routed back to the step that can fix them. QC failing for
  `qc.override_after_hours` lets the video through (logged in `qc_overrides`, notified), except a
  disallowed license or a missing file.
- **Upload** is always private first; **schedule** sets `publishAt` into the next free slot after the
  fact-check passed (`auto_approve`), or waits for `approve`. Content ID can't be read through the
  API, so a claim shows up in Studio after the fact. `contains_synthetic_media` must be set; a cloned
  or synthetic narrator means `true`.

## Unattended runs

- `tools/schedule.py install` writes the jobs: 01:00 run, 10:00 catch-up, 11:00 audit (does nothing
  while this month's audit exists), cleanup on the 1st at 03:00. launchd on macOS (Mac local time;
  a run missed while asleep happens on wake), systemd user timers on Linux (the channel's time zone,
  linger on). `tools/server/` sets up an Ubuntu server.
- Failures: a glitch (network, 5xx/429, overloaded) is retried in the run after 1, 5 and 15 minutes;
  out of budget (Claude usage limit, ElevenLabs below `min_elevenlabs_left`, YouTube quota) waits for
  the next run and counts nothing; a real error counts against its step, which is `stuck` after 3.
  A video failing for `retry.give_up_after_hours` is set `stuck` so the next run moves on.
  `pipeline.py retry NAME --stage S` starts a step again.
- **Disk** (`cleanup` in `pipeline-config.json`): a video takes about 2–2.5 GB while it's made and
  0.3–0.5 GB finished. Before each video (preflight) and monthly, `cleanup.py` deletes files of videos
  published at least `min_age_days` ago, oldest first (`build/` caches, then finished media), until the
  folder is under `max_gb` and the disk has `min_free_gb` free; never text, scripts, research, music or
  anything unpublished. Still no room: the video waits (counted as out of budget) and an alert goes out.
- **Existing channels**: `channel_import.py` writes `channel/existing-videos.md`, which the scout and
  writer read so no topic repeats. Scheduling reads the channel's own schedule on YouTube and never puts
  a long video on a day that already has one (`respect_youtube_schedule`, default on).
- `PIPELINE_PAUSED` in the folder stops runs and uploads; a lock stops overlapping runs. `run_on` in
  `pipeline-config.json` names the only machine allowed to run, so two copies never both upload.
- Notifications: a macOS banner on a Mac, and a push to the ntfy app when `.env` has `NTFY_TOPIC`.
- Headless Claude draws on the creator's claude.ai plan; a usage limit pauses the video until the
  next run. `upload.py` and `pipeline.py` refuse to run inside the writer (`YT_PIPELINE_WRITER`).
- Re-voicing: for pipeline-written videos, changed segments are moved to `voice/stale-<time>/` and
  re-voiced; unchanged ones are reused.
- YouTube pages fetched with `urllib` need the cookie `SOCS=CAI` in the EU, or they redirect to the
  consent screen. Pixabay's key goes in the query string: never print or log its request URLs.

## Rules that never bend

- Every claim in the narration has a source in `sources.md`; never invent a number, date, quote or source.
- Real people appear only in archival photos (PD/CC0/CC BY), never as AI images.
- Credit "Stock footage: Pixabay" and each Commons photo (the credits file does this).
- Audit guidance (`audits/guidance.md`) never overrides these.
