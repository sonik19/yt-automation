---
name: doctor
description: Find out why the yt-automation pipeline stopped, failed, got stuck or didn't upload, fix it, and get the video moving again. Use for "it didn't upload", "the pipeline is stuck", "why did it fail", "no video today", or a failure notification.
---

# Pipeline doctor

Work in the channel folder. Read `tools/ENGINE.md` ("Unattended runs") if you haven't.

## Find it

1. `python3 tools/pipeline.py status`, `ls PIPELINE_PAUSED`, `python3 tools/schedule.py status`, and
   `run_on` in `pipeline-config.json` against `hostname`.
2. The logs for the last few runs (`logs/pipeline-*.log`, and the scheduler's log: see the status skill).
3. For the failing video, `scripts/NAME/pipeline.json`: `status`, `stage`, `error`, `stages.<stage>.attempts`,
   `failing_since`, `qc_failing_since`, `qc_overrides`.

## Common causes

- **Usage limit** ("hit your limit", "session limit"): the video is `waiting`; it continues at the next run.
  Nothing to fix unless it happens every night (then fewer slots, or a larger plan).
- **ElevenLabs below the reserve** / **YouTube quota**: waits; check credits; YouTube's quota resets daily.
- **QC** (`build/NAME/qc/report.md`): loudness and peaks are fixed in the mix automatically; a stale
  render goes back to render; a bad photo license or missing file needs a real fix (swap the photo in
  `build_visuals.py`). Failing longer than `qc.override_after_hours`, the rest is let through.
- **Fact-check held** (`verify-report.json`): read the blockers; fix the script or sources, then
  `python3 tools/pipeline.py retry NAME --stage verify`.
- **Keys / sign-in**: `python3 tools/init_channel.py check .`; an expired YouTube sign-in needs
  `python3 tools/youtube/upload.py auth` (an OAuth app left in "Testing" expires every 7 days: publish it).
- **Jobs not running**: the machine was off/asleep, the disk wasn't connected, or the jobs aren't
  installed (`python3 tools/schedule.py install`).
- **Headless Claude not signed in** (server): `claude` then `/login`, or `CLAUDE_CODE_OAUTH_TOKEN` in `.env`.

## Fix it

Fix the cause, then restart from the failed step: `python3 tools/pipeline.py retry NAME --stage <stage>`
(it runs now; add `--later` to leave it for the next nightly run). Run long retries in the background.
Before changing engine code in `tools/`, say what and why; a bug in the engine itself is worth reporting
at https://github.com/sonik19/yt-automation/issues. Tell the creator what broke, what you changed and
when the video now goes out.
