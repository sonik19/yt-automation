---
name: setup
description: Onboard a creator onto the yt-automation pipeline, for a new channel or one that already exists - create the channel folder, import an existing channel's videos and look, interview them about their channel, brand, voice, schedule and disk space, walk them through the API keys and YouTube sign-in, make the music, install the YouTube skills, test everything, and switch on the nightly runs. Use for "set up", "onboarding", "start a new channel", "install the pipeline", or the first run of this plugin.
argument-hint: "[channel folder path]"
disable-model-invocation: true
---

# Set up a channel

You are onboarding a creator onto the yt-automation pipeline. It makes a narrated, faceless YouTube video
every publish slot: it picks a topic, researches and writes it with headless Claude, fact-checks it,
voices it with ElevenLabs, builds visuals from Pixabay stock and Wikimedia Commons archival photos,
renders the video and Shorts, uploads them and schedules them.

The engine is in `${CLAUDE_PLUGIN_ROOT}/tools/` (read `${CLAUDE_PLUGIN_ROOT}/tools/ENGINE.md` first). The
setup copies it into the creator's channel folder, which also holds their keys, videos and drafts.

**First question: a new channel, or one that's already running?** Ask it before anything else; it
changes the order:
- **New channel**: steps 1–10 in order (4a is skipped).
- **Existing channel**: steps 1–3, then 5–6 (keys and sign-in) **before** the interview, then
  step 4a (import), then 4 with the answers pre-filled from the import, then 4b and 7–10. Everything on
  YouTube stays as it is: the import only reads, and the pipeline never touches videos it didn't upload.

Keep the tone plain and friendly. One step at a time: say what the step is for, do it, check it, then
move on. Keep a task list of the steps below. If the creator stops partway, `init_channel.py check`
shows where to pick up.

## Hard rules

- **Never ask for API keys, passwords or tokens in chat**, and never print them. The creator pastes
  keys into `.env` themselves (open it for them in their editor if you can). Check keys only as
  filled or empty, and by running `check_setup.py`.
- Never create accounts, accept terms or enter payment details for them. Give them the link and
  what to click; they do it.
- Spending: name the cost before anything that spends credits (the voice test is about 50 ElevenLabs
  credits; music is about 825 credits a minute) and go ahead only on their yes.
- Real people are never shown as AI images; say so when you explain the visuals.

## 0. Before you start

Tell the creator, in a few lines, what they'll need:
- a **Claude Pro or Max** plan (the nightly writer runs on it; roughly $20–45 of usage per video)
- an **ElevenLabs** account with a voice (their own cloned voice or a library voice); a paid plan for
  the API, about 15–20K characters per video, plus music
- a free **Pixabay** account (stock footage)
- a **Google account** that owns the YouTube channel, and about 15 minutes in Google Cloud Console
- **Python 3**, **ffmpeg**, **Google Chrome** (or Chromium) and **Pillow** on the machine that will
  run it, a Mac or a Linux server that stays on at night

## 1. Channel folder

Ask where the channel folder should live (`$ARGUMENTS` if given; suggest `~/youtube/<channel-slug>`;
on a Mac with an external disk, any path works). Avoid the plugin's own folder. Then:

```bash
python3 "${CLAUDE_PLUGIN_ROOT}/tools/init_channel.py" create "<folder>"
```

From here on, work inside that folder (`cd` there; quote the path, it may contain spaces).

## 2. Tools on this machine

Check `python3 --version` (3.10+), `ffmpeg -version`, `python3 -c "import PIL"`, Chrome (`tools/screenshot.sh`
finds Google Chrome or Chromium), and `claude --version`. Install what's missing with their OK:
macOS `brew install python ffmpeg` and `python3 -m pip install pillow`; Ubuntu or Debian: everything at
once with `bash "${CLAUDE_PLUGIN_ROOT}/tools/server/bootstrap.sh"` (it needs their sudo password, so ask
them to run it themselves in a second terminal or tmux window).

**On a server over SSH** (Linux with no `DISPLAY`; the creator is following
`${CLAUDE_PLUGIN_ROOT}/docs/vps-setup.md`): there's no browser and no editor window to open for them.
- Keys: they open a second tmux window (Ctrl-b c) and run `nano <folder>/.env`; tell them the exact path.
- YouTube sign-in: `upload.py auth` switches to the paste flow by itself (`--no-browser`): they open the
  link on their own computer, and paste back the address of the page that doesn't load
  (`http://127.0.0.1:8765/...`). Tell them in advance that the page failing to load is expected.
- Sample cards and test clips: you can Read them; for them to see or hear one, give the `scp` command
  to run on their own computer, e.g. `scp "user@server:<path relative to home>" .`.
- Keep the channel folder under their home folder (required for Chromium on ARM servers).

## 3. The YouTube skills

The writer uses youtube-agent-skill (MIT, https://github.com/Jakeschincariol/youtube-agent-skill) and runs
its helper scripts from `~/.claude/skills/`, so they must be installed there (not only as a plugin):

```bash
git clone https://github.com/Jakeschincariol/youtube-agent-skill.git /tmp/youtube-agent-skill
cp -r /tmp/youtube-agent-skill/skills/yt-* ~/.claude/skills/
```

Ask before running it. Then the **voice profile**: every skill reads `~/.claude/youtube/voice.md`.
Copy `/tmp/youtube-agent-skill/templates/voice.md` there and fill it in **with** the creator: ask how
they talk, who the audience is, words they'd never say, and, if they have videos, offer to draft it
from three of their transcripts. Show them the result and let them correct it.

## 4a. Import the existing channel (existing channels only)

After the sign-in (step 6):

```bash
python3 tools/youtube/channel_import.py
```

It reads the channel (read-only, about 10 units of the 10,000 daily API quota) and writes
`channel/import/` (summary, uploads, profile picture, banner, colors) and `channel/existing-videos.md`,
the list the scout and writer check so they never repeat a topic the channel already covered. Read
`channel/import/summary.md` and the two images, then go through step 4 proposing what's already there:
- name and handle as they are on YouTube; the niche from the description and the most viewed videos;
- **length** from the median length (keep what works for them);
- **brand colors** from `palette.json` and the images (assign the five roles with them; confirm), and
  `profile.jpg` as the starting logo if it has a plain or transparent background
  (`brandkit/logo.png`; a photo-like profile picture is better left out: the end card then shows the name);
- **schedule** from the rhythm (days, hour, long videos and Shorts a week), so the pipeline's videos
  continue the pattern their viewers know. Anything they still upload by hand is fine: before scheduling,
  the pipeline reads the channel's schedule on YouTube and never puts a long video on a day that already
  has one (`respect_youtube_schedule`).
- the **first video's number**: the pipeline numbers its own folders from 01; that's only a folder name.

Ask whether they want a channel-specific voice profile drafted from transcripts of their best videos
(step 3) if they haven't done it.

## 4. The channel (interview)

Ask these in small groups, suggest answers from what they've told you (or from the import), and write
the results:

1. **Name, handle, tagline** -> `channel.json` `name`, `handle`, `tagline`; `slug` = the name in
   lowercase letters and digits only (it names the scheduled jobs).
2. **Niche, in one or two sentences**, and **what makes a topic theirs** (e.g. "a person at the center
   of a business story with an everyday-brand hook"; "an angle nobody has taken") -> `channel.json`
   `niche` and `channel/style.md` (replace every `{...}` placeholder there; add their own rules).
3. **Length and shape**: minutes per video (about 155 spoken words a minute), Shorts per video,
   a closing line they'll reuse -> `channel/style.md`.
4. **Brand**: five colors by role (background, text, primary, accent, dark), a headline font and a body
   font from Google Fonts. Offer two or three palettes that suit the niche if they have none; render a
   sample card so they can see it (step 8). -> `channel.json` `colors`, `fonts.headline.family`,
   `fonts.body.family`, `fonts.css` (the Google Fonts CSS2 URL with both families and `display=block`).
   Download the headline font's TTF for the Shorts captions into `brandkit/fonts/headline.ttf`, from
   the google/fonts repository (`https://github.com/google/fonts/raw/main/ofl/<family-lowercase-no-spaces>/<File>-Regular.ttf`;
   check the exact file name in that folder first).
5. **Logo**: a square PNG with a transparent background for the end card -> `brandkit/logo.png`
   (`channel.json` `logo`). No logo yet: the end card shows just the name; suggest making one later.
6. **Where and when** -> `pipeline-config.json`:
   - **time zone** (IANA name, e.g. `Europe/Berlin`); everything below is in it.
   - **publish slots** (`long_slots`, e.g. `["Mon 16:00", "Thu 16:00"]`). Size them to what the machine
     and plans can make, and say so plainly: the nightly run makes **at most one video a night** (1–3
     hours), a Claude **Pro** plan's limits usually carry 2–4 videos a week (Max: daily is realistic),
     and ElevenLabs needs about 15–20K characters per video, so their monthly characters / 18,000 is the
     most videos a month. Suggest 2–3 a week to start; slots the pipeline can't fill just stay empty.
     The hour: when their audience is awake (an existing channel: its usual hour, from the import).
   - **Shorts** (`shorts_schedule`): when each of a video's Shorts goes out, relative to it (day 1 = the
     video's day). Default: Short 1 two hours after the video, then one a day at noon. Fewer Shorts per
     video -> the extra entries are just unused.
   - **job times** (`jobs`): when the nightly run starts (default 01:00, so a video is ready long before
     the day's slot), the catch-up (10:00, finishes anything that failed overnight), the monthly audit
     and cleanup. Move them if the machine is off at those hours.
7. **How hands-off**: the template starts careful: `require_script_approval: true` (the run stops after
   each script so they can read it, then `pipeline.py queue NAME --approved`) and
   `auto_approve: false` (uploads stay private until `pipeline.py approve NAME`). `auto_topics: true`
   lets the scout pick topics when the queue is empty. Explain the trade-off and set what they choose;
   suggest going fully automatic only after two or three good videos.
8. **YouTube category**: 27 Education fits most explainers; 24 Entertainment, 22 People & Blogs, 28
   Science & Technology -> `channel.json` `youtube_category`.

Then fill in the channel's `CLAUDE.md` placeholders (`{NAME}`, `{HANDLE}`, `{NICHE}`).

## 4b. Disk space

Every video needs about **2–2.5 GB while it's being made** (stock footage, voice, rendered pieces in
`build/`) and keeps about **0.3–0.5 GB when finished** (the video, Shorts, thumbnails in `videos/`).
Show them the disk (`df -h "<folder>"`) and ask how much of it the channel may use. Then set, in
`pipeline-config.json` `cleanup`:
- `max_gb`: the folder's limit (at least 15 GB; 50–100 GB keeps months of finished videos).
- `min_free_gb`: free space to always leave on the disk (default 5).
- `min_age_days`: how long after publishing a video's files are kept for fixes (default 7).

What happens at the limit, so they know nothing they need is lost: before every video, and on the
1st of each month, the cleanup deletes files of **published** videos only, oldest first: first their
working files in `build/`, then the finished video files. It never deletes scripts, sources,
descriptions, captions, research, music or anything unpublished, and YouTube keeps the published
videos. If there's still no room, the pipeline waits and sends an alert instead of filling the disk.
On a small laptop disk, suggest an external drive or the server for the folder.

## 5. Keys (`.env`)

Open `.env` for them and walk through each key; they paste, you never see it:
- **ElevenLabs**: https://elevenlabs.io/app/settings/api-keys. A restricted key needs Text to Speech,
  Voices: Read, User: Read and Music Generation. `ELEVENLABS_VOICE_ID`: the voice's ID from the Voices
  page. `ELEVENLABS_MODEL_ID`: `eleven_multilingual_v2` is the stable default.
- **Pixabay**: https://pixabay.com/api/docs/ (signed in, the key is on that page).
- **YouTube** (Google Cloud Console, https://console.cloud.google.com/):
  1. Create a project. 2. APIs & Services -> Library -> enable **YouTube Data API v3** (and, for the
  monthly audit's retention numbers, **YouTube Analytics API**). 3. OAuth consent screen: External,
  add their own Google account as a test user, then **Publish app** ("In production"; no verification
  is needed for their own account, and in "Testing" the sign-in expires after 7 days).
  4. Credentials -> Create credentials -> OAuth client ID -> **Desktop app**. Copy the client ID and
  secret into `YOUTUBE_CLIENT_ID` and `YOUTUBE_CLIENT_SECRET`.
- **Research key (optional; recommended on a server)**: `YOUTUBE_API_KEY`, an API key from a **second**
  Google Cloud project with YouTube Data API v3 enabled (so research never spends the upload quota).
  `tools/research/youtube.py` uses it only when YouTube's public pages block the machine.
- **Phone alerts (optional)**: the free ntfy app (iOS/Android); subscribe to a long random topic name and
  put it in `NTFY_TOPIC`. Anyone who knows the name can read the alerts, so make it unguessable.

When they say it's done: `python3 tools/init_channel.py check .` (filled/empty only), then, with their OK
for about 50 credits, `python3 tools/check_setup.py` (it makes a short test clip in their voice: offer to
play it).

## 6. YouTube sign-in

`python3 tools/youtube/upload.py auth`. A browser opens; they pick the **channel's** account and allow
access. On a server with no browser, it prints a link to open elsewhere. Check `.youtube-token.json` exists
(never print it).

Ask once whether the narration is a cloned or synthetic voice; if so `defaults.contains_synthetic_media`
is `true` in every `upload.json` (YouTube's altered-content disclosure). The writer sets it to true by
default; record their answer in `channel/style.md`.

## 7. Music

An existing channel that already has music it owns can drop those tracks in instead (step below).


Five 2-minute instrumental beds, one per mood, made with Eleven Music (about 825 credits a minute, so
about 8,000 credits for all five; ask first). Write prompts that fit the niche and brand, e.g.:

```bash
python3 tools/make_music.py curious-main 120 "PROMPT"   # most of the narration
python3 tools/make_music.py tension 120 "PROMPT"        # turns, stakes
python3 tools/make_music.py triumphant 120 "PROMPT"     # wins, ends with a 2-3 s fade
python3 tools/make_music.py upbeat-list 120 "PROMPT"    # lists and Shorts
python3 tools/make_music.py warm-outro 120 "PROMPT"     # the close, ends with a 2-3 s fade
```

Prompts: instrumental only, no vocals, steady, low and unobtrusive under a voice, no big drops. They can
also drop their own licensed tracks into `music/` (mp3, about 2:00 each) instead.

## 8. Look at it

Render a sample card in their brand so they see the colors and fonts before the first video:
write a tiny `visuals.json`-style spec through `tools/video/graphics.py`'s card functions, e.g.

```bash
python3 -c "import sys; sys.path[:0]=['tools/video','tools']; import graphics as g, pathlib as p; g.render(g.CARD_TYPES['statement']({'big':['\$1,000,000'],'small':'a sample card','size':220}), p.Path('build/sample/statement.png'), transparent=False); g.render(g.card_close(), p.Path('build/sample/close.png'), transparent=False)"
```

Show both images (Read them). Adjust `channel.json` until they like it.

## 9. Switch it on

1. `python3 tools/init_channel.py check .`: everything required should be ok, and `python3 tools/pipeline.py status`
   shows the next publish slots (on an existing channel, check they skip the days already taken).
2. The first video: either `python3 tools/pipeline.py new 01-<slug> "<topic and angle>"` for a topic they
   choose, or leave the queue empty and let the scout pick (`auto_topics`). Offer to start the first run
   now in the background (`python3 tools/pipeline.py run`, 1–3 hours, uses their Claude plan and about
   15–20K ElevenLabs characters) or let the nightly job do it.
3. `python3 tools/schedule.py install`: the nightly run (01:00), catch-up (10:00), monthly audit (11:00)
   and disk cleanup (1st, 03:00). On a Mac the machine must be on (a run missed while asleep runs on
   wake); for a server, follow `tools/server/README.md`. Ask before installing.
4. If the folder exists on two machines, set `run_on` in `pipeline-config.json` to the one that runs.

## 10. Hand-over

Finish with a short summary: where the folder is, how much disk it may use, which slots it publishes in, what runs when, how they'll hear about it (banner/ntfy),
and the commands they'll use: `/yt-automation:new-video`, `/yt-automation:status`,
`/yt-automation:doctor` (when something's stuck), `/yt-automation:update` (after a plugin update),
and `touch PIPELINE_PAUSED` in the folder to pause everything. Remind them: the first two or three
videos deserve a full watch before they turn on `auto_approve`.
