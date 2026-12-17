# From a blank VPS to a running channel

This guide takes a brand-new Ubuntu server to a channel that makes, uploads and schedules videos on
its own every night. It takes about an hour, most of it in accounts and keys. You type commands on the
server over SSH; Claude does the channel setup with you.

Already running the pipeline on a Mac and moving it to a server? Use
[`tools/server/README.md`](../tools/server/README.md) instead.

## What you need

**The server**

| | Minimum | Comfortable |
|---|---|---|
| System | Ubuntu 22.04 | Ubuntu 24.04 LTS |
| Processor | 2 vCPU, **x86_64 (amd64)** | 4 vCPU |
| Memory | 4 GB | 8 GB |
| Disk | 40 GB | 80 GB or more |

- x86_64 is easiest: Google Chrome (used to draw the cards and thumbnails) has no Linux build for
  ARM. ARM servers work with Chromium instead; the setup script handles it.
- Disk: each video takes about 2.5 GB while it's being made and 0.3–0.5 GB when finished. During setup
  you choose how much the channel may use; old published videos' files are cleaned up automatically.
- No open ports are needed besides SSH: the server only makes outgoing connections.
- Servers in data centres are sometimes shown a bot check by YouTube's public pages, which the topic
  research reads. Setup offers an optional **YouTube API key** as a fallback (step 7); the uploads
  themselves always go through the official API and aren't affected.

**Accounts** (make these before you start; Claude never creates accounts or handles payment for you)

- **Claude Pro or Max** (claude.ai). The nightly writer, fact-check and research run on your plan:
  roughly $20–45 of usage per video. Pro usually carries 2–4 videos a week; Max, about one a day.
- **ElevenLabs**, a paid plan with API access: the narrator voice (your cloned voice or a library
  voice) and the music. About 15–20K characters per 10-minute video.
- **Pixabay** (free): stock footage.
- **The Google account that owns the YouTube channel**, plus about 15 minutes in Google Cloud Console
  (free) for the upload permission.
- Optional: the free **ntfy** phone app, for alerts.

**On your own computer**: a terminal with SSH (macOS and Linux have it; on Windows, use PowerShell or
Windows Terminal) and a web browser.

## 1. Create the server and connect

1. At your hosting provider, create a server with **Ubuntu 24.04** and add your SSH public key
   (`~/.ssh/id_ed25519.pub` on your computer; make one with `ssh-keygen -t ed25519` if you have none).
2. Connect as root with the address the provider shows:

   ```bash
   ssh root@SERVER_IP
   ```

## 2. Make your own user

The pipeline runs as a normal user, not root. As root, on the server:

```bash
adduser yt
```

```bash
usermod -aG sudo yt
```

```bash
rsync --archive --chown=yt:yt ~/.ssh /home/yt
```

```bash
ufw allow OpenSSH && ufw --force enable
```

(`adduser` asks for a password: that's the one `sudo` will ask for. The last line is a firewall that
allows only SSH.) Then log out (`exit`) and connect as the new user from now on:

```bash
ssh yt@SERVER_IP
```

## 3. Install everything the pipeline needs

One command installs Python and Pillow, ffmpeg, the headless browser, the Claude CLI, tmux, and
turns on "linger" so the nightly jobs run while you're logged out:

```bash
curl -fsSL https://raw.githubusercontent.com/sonik19/yt-automation/main/tools/server/bootstrap.sh | bash
```

It asks for your password once (for `sudo`). It's safe to run again: it skips what's already installed.
**Check that it finished**: the last lines show the disk space and memory it found and end with
"Done. Next (...)". If it stopped earlier with an error, fix that and run it again before going on;
the nightly jobs need every step. (If a fix was just published and you still get the old error,
GitHub may be serving a cached copy for a few minutes; add `?$(date +%s)` to the address, in quotes,
to get a fresh one.)

Then load the new `PATH` for this session:

```bash
source ~/.bashrc
```

Check that the Claude CLI is there:

```bash
claude --version
```

## 4. Work inside tmux

Setup is a conversation that takes a while. Run it inside **tmux**, so a dropped connection doesn't
end it:

```bash
tmux new -s yt
```

If the connection drops, SSH back in and run `tmux attach -t yt` to continue where you were. Two tmux
keys you'll need: **Ctrl-b c** opens a second window (for editing `.env` in step 7), **Ctrl-b n**
switches between windows.

## 5. Sign Claude in

```bash
claude
```

The first time, it asks a few questions (theme, then how to sign in). Choose your **Claude account
(Pro or Max subscription)**. It prints a link: open it in the browser on your own computer, sign in,
and paste the code it shows back into the server. The nightly runs use this same sign-in.

## 6. Install the plugin

Still inside Claude, type:

```
/plugin marketplace add sonik19/yt-automation
```

```
/plugin install yt-automation@yt-automation
```

Then **restart Claude** so it loads the plugin: type `/exit`, then run `claude` again. Claude only
picks up a newly installed plugin when it starts.

Or do the same from the shell, without opening Claude:

```bash
claude plugin marketplace add sonik19/yt-automation
```

```bash
claude plugin install yt-automation@yt-automation
```

**Check it's installed** (from the shell, after `/exit`):

```bash
claude plugin list
```

It should show `yt-automation@yt-automation` with `Status: ✔ enabled`. If it says disabled:

```bash
claude plugin enable yt-automation@yt-automation
```

Install it as the same user you run Claude and the pipeline as (the one from step 2), without `sudo`;
a plugin installed for another user doesn't show up.

## 7. Set up your channel with Claude

In Claude, type:

```
/yt-automation:setup
```

Claude walks you through the rest, one step at a time. Its first question is whether the channel is
**new** or **already running** (an existing channel is read first, read-only: its videos, rhythm, length
and colors, so the new videos fit in and never repeat a topic). Along the way it:

- creates the **channel folder** (suggest `~/youtube/<channel-name>`; keep it under your home folder);
- installs the YouTube writing skills and drafts your **voice profile** with you;
- interviews you about the **channel**: name, niche, what makes a topic yours, video length;
  **brand**: colors, fonts, logo; **schedule**: time zone, publish days and hours, Shorts timing;
  **disk space**: how much the folder may use; and **how hands-off** it should be;
- has you fill in the **keys**;
- signs in to **YouTube**, makes your **music**, shows you **sample cards** in your brand;
- switches on the **nightly jobs**.

Three things work differently on a server:

**Keys.** Never paste keys into the Claude chat. When Claude gets to the keys, open a second tmux window
(**Ctrl-b c**) and edit the file there:

```bash
nano ~/youtube/<channel-name>/.env
```

Paste each key after its `=`, save with **Ctrl-o**, Enter, and exit with **Ctrl-x**. Switch back to Claude
with **Ctrl-b n** and tell it you're done; it checks each key only as filled or empty. The Google Cloud
Console steps (making the YouTube client ID and secret) happen in the browser on your own computer;
Claude tells you what to click.

**YouTube sign-in.** The server has no browser, so the sign-in prints a link instead. Open it on your
own computer, choose the **channel's** Google account and allow access. Your browser then goes to a page
that **doesn't load** (an address starting with `http://127.0.0.1:8765/`). That's expected: copy the
whole address from the address bar and paste it back into the server. (To run it yourself:
`python3 tools/youtube/upload.py auth --no-browser` in the channel folder.)

**Research key (recommended on a server).** In Google Cloud Console, make a **second project** (so
research never uses the upload quota), enable **YouTube Data API v3** there, create an **API key**
(Credentials -> Create credentials -> API key; restrict it to YouTube Data API v3) and put it in `.env`
as `YOUTUBE_API_KEY`. It's only used when YouTube's public pages block the server.

**Looking at files.** Claude can see the sample cards and test clips itself. To look at them or listen
yourself, copy them to your computer, from a terminal **on your computer**:

```bash
scp "yt@SERVER_IP:youtube/<channel-name>/build/sample/*.png" .
```

## 8. Check it's switched on

At the end of setup, Claude installs the scheduled jobs. To check them yourself, in the channel folder:

```bash
cd ~/youtube/<channel-name>
```

```bash
python3 tools/schedule.py status
```

```bash
python3 tools/pipeline.py status
```

The first shows the four timers (nightly run, catch-up, monthly audit, cleanup) and when each runs
next; the second shows the queue, the next publish slots and disk use. You can now close the SSH
connection: the jobs keep running.

## 9. Phone alerts (optional)

Install the **ntfy** app (iOS or Android) and subscribe to a long, random topic name (anyone who knows
the name can read the alerts). Add it to `.env`:

```
NTFY_TOPIC=your-long-random-topic-name
```

Test it from the channel folder:

```bash
python3 -c "import sys; sys.path.insert(0,'tools'); import check_setup as c; c.notify('Pipeline', 'server test')"
```

You'll hear when a video is scheduled, held by the fact-check, stuck, or waiting for disk space or usage.

## Day to day

Connect and open Claude in the channel folder:

```bash
ssh yt@SERVER_IP
```

```bash
tmux attach -t yt || tmux new -s yt
```

```bash
cd ~/youtube/<channel-name> && claude
```

| To | Do |
|---|---|
| Suggest the next topic | `/yt-automation:new-video` |
| See what's queued, failing, scheduled | `/yt-automation:status` |
| Find out why something stopped | `/yt-automation:doctor` |
| Pause everything | `touch PIPELINE_PAUSED` in the channel folder (delete it to resume) |
| Run now instead of tonight | `systemctl --user start <slug>-pipeline` |
| Follow a run | `journalctl --user -fu <slug>-pipeline`, or `logs/` in the channel folder |

`<slug>` is the `slug` in the channel's `channel.json`.

**Updating** the plugin when a new version comes out:

```bash
claude plugin marketplace update yt-automation
```

```bash
claude plugin update yt-automation@yt-automation
```

Then, in Claude in the channel folder, `/yt-automation:update` copies the new engine into the channel
folder (the nightly jobs run that copy, so they keep working while you update).

## If something goes wrong

- **`Unknown command: /yt-automation:setup`**: the plugin isn't loaded in this Claude session. Type
  `/exit`, run `claude plugin list` in the shell, and install or enable it as in step 6 (same user,
  no `sudo`), then start `claude` again. A Claude session started before the install never sees it.
- **The install script stops with "ffmpeg lacks the … filter" or another error you think was fixed**:
  run the latest copy, skipping GitHub's cache:
  `curl -fsSL "https://raw.githubusercontent.com/sonik19/yt-automation/main/tools/server/bootstrap.sh?$(date +%s)" | bash`
- **`claude: command not found`**: run `source ~/.bashrc`, or log out and back in.
- **The jobs don't run while you're logged out**: check linger with `loginctl show-user $USER -p Linger`
  (should say `yes`); `sudo loginctl enable-linger $USER` turns it on.
- **YouTube uploads stop after a week**: the Google Cloud consent screen is still in "Testing". Set it to
  "In production" and sign in again (`python3 tools/youtube/upload.py auth --no-browser`).
- **Headless runs say Claude isn't signed in** (the sign-in can lapse on a server): run `claude setup-token`
  in the channel folder, and put the token it prints in `.env` as `CLAUDE_CODE_OAUTH_TOKEN`; the nightly
  runs then use it.
- **"YouTube blocked the public page"** in a research log: add `YOUTUBE_API_KEY` (step 7, research key).
- **"Claude usage limit"** in a status or alert: nothing is lost; the video continues the next night.
- **"disk nearly full"**: free space on the server or lower the limit (setup step "Disk space";
  `cleanup.max_gb` in `pipeline-config.json`). The video waits until there's room.
- **Cards or thumbnails fail to render**: run `bash tools/screenshot.sh` with any HTML file to see the
  browser error; point `CHROME=/path/to/chrome` at a different browser if needed.
- Anything else: `/yt-automation:doctor` in Claude, in the channel folder.
