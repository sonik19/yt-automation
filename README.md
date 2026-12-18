# yt-automation

A faceless YouTube channel that runs itself, as a Claude Code plugin. Every night it picks a topic,
researches and writes the script with headless Claude Code, has an independent fact-check judge it,
voices it with ElevenLabs, builds the visuals from stock footage, public-domain archival photos and
branded cards, renders the video and its Shorts with ffmpeg, uploads them through the YouTube Data
API and schedules them into your publish slots. Claude walks you through setting it up.

It was built for, and runs, a channel of narrated business stories; everything about that channel
(name, brand, niche, voice) now lives in each channel's own folder, so it works for any narrated niche.

## Install

In Claude Code:

```
/plugin marketplace add sonik19/yt-automation
/plugin install yt-automation@yt-automation
```

Then start the guided setup:

```
/yt-automation:setup
```

It works for a **new channel** or one that's **already running**. For an existing channel, setup reads it
first (read-only): its videos, so the pipeline never repeats a topic; its rhythm, length and colors, so
the new videos continue what viewers know; and its schedule, so a pipeline video never lands on a day
you already have one.

Setup creates your channel folder, interviews you about the channel (niche, what makes a topic yours,
length, brand colors and fonts, logo, publish schedule, how much disk it may use, how hands-off it should be), walks you through the keys
and the YouTube sign-in, makes your music beds, installs the YouTube writing skills, shows you sample
cards in your brand, and switches on the nightly runs. You paste keys into `.env` yourself; Claude never
asks for them in chat.

### On a server

To run it on a VPS from scratch (Ubuntu, the Claude CLI, the plugin, then setup), follow
**[docs/vps-setup.md](docs/vps-setup.md)**. The short version, as a normal user with sudo:

```bash
curl -fsSL https://raw.githubusercontent.com/sonik19/yt-automation/main/tools/server/bootstrap.sh | bash
```

then `claude` (sign in with your Pro or Max account), install the plugin as above, and run
`/yt-automation:setup`.

## Skills

| Skill | What it does |
|---|---|
| `/yt-automation:setup` | Guided onboarding for a new channel (or to finish one) |
| `/yt-automation:new-video` | Shape a topic and angle with you and queue it |
| `/yt-automation:status` | What's queued, running, failed, scheduled and published |
| `/yt-automation:doctor` | Why a run failed or nothing uploaded, and the fix |
| `/yt-automation:update` | Copy a new engine version into a channel folder after a plugin update |

## What you need

- **Claude Pro or Max**: the writer, fact-check, scout and monthly audit run as headless Claude Code on
  your plan (roughly $20–45 of usage per video; a usage limit just pauses the video until the next night).
- **ElevenLabs**: the narrator (your cloned voice or a library voice) and the music; about 15–20K
  characters per 10-minute video.
- **Pixabay** (free) for stock footage; **Wikimedia Commons** for archival photos (only public domain,
  CC0 or CC BY, checked per photo).
- **YouTube Data API v3**: a Google Cloud project with a Desktop-app OAuth client (free; setup explains it).
- **[youtube-agent-skill](https://github.com/Jakeschincariol/youtube-agent-skill)** (MIT) in
  `~/.claude/skills/`: the writer uses `yt-script`, `yt-shorts`, `yt-package`, `yt-seo` and
  `yt-chapters` at their steps, the scout `yt-viral`, the audit `yt-audit`. Setup installs it.
- A Mac or a Linux server that's on at night, with Python 3.9+, ffmpeg, Pillow and Google Chrome or
  Chromium. On Ubuntu one script installs all of it ([docs/vps-setup.md](docs/vps-setup.md)).
- Optional: the free [ntfy](https://ntfy.sh) app for failure and publish alerts on your phone.

## How it works

```
scout -> write -> verify -> preflight -> voice -> visuals -> render -> shorts -> package -> thumbnail -> qc -> upload -> schedule
```

- **Scout** (when the queue is empty): finds what's working in your niche, checks the competition, and
  writes an outline for an angle nobody has taken.
- **Writer**: research first (primary or contemporary sources for every figure), then the script,
  sources, visuals plan, Shorts, title, thumbnail, description and upload plan.
- **Verify**: a separate Claude run that didn't write the video opens the sources and fails anything
  not literally true, hardest on the title, thumbnail and hook. A video that keeps failing is held,
  never published.
- **Render**: voice timed to the word, cuts timed to the voice, cards in your brand, music beds mixed
  to -14 LUFS, captions, chapters, credits. **QC** checks loudness, black frames, silence, licenses,
  chapters and files before anything uploads.
- **Upload and schedule**: uploads go up private, then get a publish time in your next free slot,
  automatically or after your approval (your choice in `pipeline-config.json`).
- **Disk**: a video needs about 2.5 GB while it's made and 0.3–0.5 GB finished. You set how much the
  folder may use; at the limit, files of published videos are removed oldest first (YouTube keeps the
  videos), never scripts, sources or anything unpublished, and with no room left it waits and alerts you.
- **Never stalls**: glitches retry, usage limits wait for the next night, a failing check is let
  through after a time limit (except license problems and missing files), and a video that keeps
  failing is set aside so the next one starts.

The details for Claude and for you are in [`tools/ENGINE.md`](tools/ENGINE.md).

## Repository layout

- `.claude-plugin/`: plugin and marketplace manifests.
- `skills/`: the five skills above.
- `tools/`: the engine (copied into each channel folder, so scheduled jobs don't depend on the plugin's
  install path): `pipeline.py`, `video/`, `youtube/`, `writer/` (the headless Claude briefs and a format
  example), `schedule.py` (launchd or systemd jobs), `init_channel.py`, `server/` (Ubuntu setup).
- `templates/`: what a new channel folder starts with.

A channel folder holds `channel.json`, `channel/style.md`, `channel/pronunciation.json`,
`pipeline-config.json`, `.env`, `scripts/`, `videos/`, `music/` and the rest. Keep it out of public repos:
it holds your keys.

## Without the plugin

```bash
git clone https://github.com/sonik19/yt-automation.git
python3 yt-automation/tools/init_channel.py create ~/youtube/my-channel
```

then open Claude Code in `~/youtube/my-channel` and ask it to follow
`yt-automation/skills/setup/SKILL.md`.

## Rules it keeps

Every claim in the narration has a source. Real people appear only in archival photos, never as AI
images. Uploads carry YouTube's altered-content disclosure when the narrator is a synthetic or cloned
voice. Stock and archival media are credited in every description.

## Contributing

See [CONTRIBUTING.md](CONTRIBUTING.md). Report security problems privately, as described there.

## License

Apache 2.0. youtube-agent-skill is MIT and is installed separately, not bundled.
