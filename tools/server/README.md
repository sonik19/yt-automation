# Running the pipeline on an Ubuntu server

The same code runs on macOS and Ubuntu (22.04 or newer). On the server, systemd user timers do what launchd
does on the Mac, and alerts go to your phone through [ntfy](https://ntfy.sh) instead of macOS banners.

| Job | Mac (launchd) | Server (systemd user timer) |
|---|---|---|
| nightly run | `com.thedimestory.pipeline`, 01:00 | `dime-pipeline.timer`, 01:00 Europe/Zurich |
| catch-up | `com.thedimestory.catchup`, 10:00 | `dime-catchup.timer`, 10:00 |
| monthly audit | `com.thedimestory.audit`, 11:00 daily | `dime-audit.timer`, 11:00 daily |
| disk cleanup | `com.thedimestory.cleanup`, 1st 03:00 | `dime-cleanup.timer`, 1st 03:00 |

## Moving from the Mac

1. **Push the latest code** (`git push`), and make sure you can `ssh user@server` with a key.
2. **Copy the files** from the Mac (about 6 GB without `build/`):
   ```bash
   tools/server/copy-to-server.sh user@server
   ```
3. **Set it up** on the server (installs Python + Pillow, ffmpeg, Google Chrome, the Claude CLI, and the timers):
   ```bash
   cd ~/yt-videos && bash tools/server/setup.sh
   ```
4. **Sign the Claude CLI in** on the server: run `claude`, then `/login`, and open the link it prints on any
   device. The writer, fact-check, scout and audit use it, on your claude.ai plan's limits as before.
5. **Alerts:** install the ntfy app on your phone, subscribe to a long random topic name (anyone who knows
   the name can read it), and add `NTFY_TOPIC=<that name>` to `.env` on the server. `NTFY_SERVER` and
   `NTFY_TOKEN` are optional, for a self-hosted or protected topic.
6. **Make the server the only one that runs.** Two machines with their own copies would each make and
   upload videos. On the server, `hostname` gives its name; put it in `pipeline-config.json` on both:
   ```json
   "run_on": "the-server-hostname"
   ```
   `pipeline.py run`, `pipeline.py audit` and `cleanup.py` then do nothing on any other machine. Also
   remove the Mac's jobs:
   ```bash
   for j in pipeline catchup audit cleanup; do launchctl bootout gui/$(id -u)/com.thedimestory.$j; done
   ```

Do step 6 on the Mac before the last copy, after the Mac's last run, so the server starts from the Mac's
latest `pipeline.json` files and a run doesn't start in the middle of the move.

## Day to day

- Status: `python3 tools/pipeline.py status`
- Logs: `logs/pipeline-YYYY-MM-DD.log` in the project folder, or `journalctl --user -u dime-pipeline`
- Timers: `systemctl --user list-timers 'dime-*'`
- Run now: `systemctl --user start dime-pipeline` (it runs in the background; follow with `journalctl --user -fu dime-pipeline`)
- Pause everything: `touch PIPELINE_PAUSED` in the project folder
