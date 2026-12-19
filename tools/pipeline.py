#!/usr/bin/env python3
"""The daily production run: topic -> written by headless Claude -> voice -> render -> Shorts -> QC -> private upload.

A video enters the queue only after you've approved its script (`queue`). Each `run` takes the first
queued video, runs every stage (all of them cache, so a re-run after a failure only redoes what's
missing), uploads it as PRIVATE and notifies you. Nothing goes public until you `approve` it, which
ticks its prechecks and schedules it into the next free slot from pipeline-config.json (or `--now`).

Usage:
  python3 tools/pipeline.py new NAME "topic"     # make scripts/NAME/topic.md and queue it
  python3 tools/pipeline.py queue NAME [--approved]  # queue a folder with outline.md/topic.md/script.md
  python3 tools/pipeline.py run [NAME] [--dry-run]
  python3 tools/pipeline.py status
  python3 tools/pipeline.py approve NAME [--now | --at 2026-12-12T17:00]
  python3 tools/pipeline.py unqueue NAME

  python3 tools/pipeline.py run --resume-only     # the 10:00 catch-up: only finish unfinished videos
  python3 tools/pipeline.py retry NAME [--stage S]  # forget step S (and later ones) and run again now
  python3 tools/pipeline.py audit [--force]       # monthly yt-audit -> audits/YYYY-MM-audit.md + guidance.md

Failure handling: every step records its own status and attempts in pipeline.json ("stages").
A failure is one of three kinds. A short glitch (network, HTTP 5xx/429) is retried inside the run
after 1, 5 and 15 minutes. Out of budget (Claude usage limit, ElevenLabs reserve, YouTube quota)
waits for the next run and counts nothing. A real error counts against that one step; after three,
only that step is "stuck" and the notification says how to retry it. QC failures go back to the
step that can fix them, with a small targeted Claude repair where needed, never a full rewrite.
A lock file stops two runs overlapping; PIPELINE_PAUSED in the project folder stops runs and uploads.
Logs: logs/pipeline-YYYY-MM-DD.log. Per-video state: scripts/NAME/pipeline.json.
"""
import fcntl
import json
import os
import re
import subprocess
import sys
import time
import urllib.error
from datetime import datetime, timedelta, timezone
from pathlib import Path
from zoneinfo import ZoneInfo

TOOLS = Path(__file__).resolve().parent
sys.path.insert(0, str(TOOLS))
sys.path.insert(0, str(TOOLS / "video"))
sys.path.insert(0, str(TOOLS / "youtube"))
from check_setup import ENV_FILE, ROOT, explain, load_env, request  # noqa: E402
from check_setup import notify as send_notification  # noqa: E402
from channel import CHANNEL, NAME as CHANNEL_NAME  # noqa: E402

CONFIG = ROOT / "pipeline-config.json"
LOCK = ROOT / ".pipeline.lock"
PAUSE = ROOT / "PIPELINE_PAUSED"
LOGS = ROOT / "logs"
MAX_ATTEMPTS = 3
DEFAULT_CONFIG = {
    "timezone": "UTC",
    "long_slots": [f"{d} 16:00" for d in ["Mon", "Tue", "Wed", "Thu", "Fri", "Sat", "Sun"]],
    # Shorts after the long video: day 1 is the long video's day. Extra Shorts get 12:00 on following days.
    "shorts_schedule": [[1, "18:00"], [2, "12:00"], [2, "16:00"], [3, "12:00"]],
    "min_elevenlabs_left": 20000,
    "notify": True,
    "writer": {
        "enabled": True,                    # write script + files with headless Claude when missing
        "max_budget_usd": 30,               # cap per writing run
        "model": None,                      # None = the CLI's default
        "require_script_approval": False,   # True: stop after writing until `pipeline.py queue NAME --approved`
        "timeout_minutes": 240,
    },
    "run_on": None,             # hostname allowed to run/audit/clean up; None = any machine
    "respect_youtube_schedule": True,  # never schedule onto a day YouTube already has a long video
    "auto_topics": True,        # queue empty: a headless scout picks the next topic and writes its outline
    "auto_approve": True,       # schedule into the next slot without asking, after the independent fact-check passes
    "verify": {"max_budget_usd": 15, "max_revisions": 2},
    "scout": {"max_budget_usd": 15},
    "repair": {"max_budget_usd": 3, "max_runs": 2},
    "audit": {"max_budget_usd": 10},                    # the monthly yt-audit run     # small targeted fixes (thumbnail, upload.json, a photo)
    "retry": {
        "waits_seconds": [60, 300, 900],   # short glitches: retried inside the run after these waits
        "max_stage_attempts": 3,           # real errors of one step before it's stuck
        "max_glitch_runs": 6,              # runs that ended on a glitch before the step is stuck anyway
        "max_writer_runs": 2,              # full writer runs per video (the second continues the first)
        "max_scout_runs": 2,
        # a video that keeps failing for this long is set `stuck`, so the next run moves on to a new video
        # instead of retrying it forever (a QC loop that re-rendered each time never counted as stuck)
        "give_up_after_hours": 48,
    },
    "qc": {
        # QC failing for this long: let the video through anyway (logged and notified), except for a photo
        # license that isn't allowed or a file that's missing, which no upload can get past
        "override_after_hours": 2,
    },
}
DAYS = ["Mon", "Tue", "Wed", "Thu", "Fri", "Sat", "Sun"]


def config():
    if not CONFIG.exists():
        CONFIG.write_text(json.dumps(DEFAULT_CONFIG, indent=2) + "\n")
    cfg = {**DEFAULT_CONFIG, **json.loads(CONFIG.read_text())}
    for k in ("writer", "verify", "scout", "repair", "retry", "audit", "qc"):
        cfg[k] = {**DEFAULT_CONFIG[k], **cfg.get(k, {})}
    return cfg


def now_iso():
    return datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


# ---------------------------------------------------------------- state

def state_path(name):
    return ROOT / "scripts" / name / "pipeline.json"


def load_state(name):
    p = state_path(name)
    return json.loads(p.read_text()) if p.exists() else None


def save_state(name, st):
    p = state_path(name)
    tmp = p.with_suffix(".tmp")
    tmp.write_text(json.dumps(st, indent=2, ensure_ascii=False) + "\n")
    tmp.replace(p)


def all_videos():
    out = []
    for d in sorted((ROOT / "scripts").iterdir()):
        st = load_state(d.name) if d.is_dir() else None
        if st:
            out.append((d.name, st))
    return out


# ---------------------------------------------------------------- logging / notify

class Log:
    def __init__(self):
        LOGS.mkdir(exist_ok=True)
        self.path = LOGS / f"pipeline-{datetime.now():%Y-%m-%d}.log"

    def __call__(self, msg):
        line = f"{datetime.now():%H:%M:%S} {msg}"
        print(line, flush=True)
        with self.path.open("a") as f:
            f.write(line + "\n")


def notify(title, message):
    if not config().get("notify"):
        return
    send_notification(title, message)


# ---------------------------------------------------------------- stages

class StageError(Exception):
    """A step failed. kind: "error" (counts against the step), "transient" (a glitch: retried in the
    run, counts nothing) or "budget" (out of usage/credits/quota: waits for the next run).
    rewind: the step to go back to (QC routing), tried once per run."""
    def __init__(self, msg, kind="error", rewind=None):
        super().__init__(msg)
        self.kind = kind
        self.rewind = rewind


TRANSIENT_RE = re.compile(
    r"HTTP\s*(Error\s*)?(408|429|500|502|503|504|529)\b|URLError|timed out|Connection (reset|refused|aborted)"
    r"|Temporary failure in name resolution|nodename nor servname|RemoteDisconnected|IncompleteRead"
    r"|Network is unreachable|SSLError|SSL: |overloaded|backendError|internalError|api_error", re.I)
BUDGET_RE = re.compile(
    r"quotaExceeded|quota_exceeded|dailyLimitExceeded|usage limit|limit reached|hit your limit"
    r"|out of (extra )?usage|ElevenLabs balance too low|insufficient[_ ]credits|credits? (are )?exhausted", re.I)


def classify(text):
    if BUDGET_RE.search(text):
        return "budget"
    if TRANSIENT_RE.search(text):
        return "transient"
    return "error"


def run_tool(log, args, quiet_fail=False):
    cmd = [sys.executable, "-u", *map(str, args)]
    log("  $ " + " ".join([Path(args[0]).name, *map(str, args[1:])]))
    start = log.path.stat().st_size if log.path.exists() else 0
    with log.path.open("a") as f:
        proc = subprocess.run(cmd, cwd=ROOT, stdout=f, stderr=subprocess.STDOUT)
    if proc.returncode != 0:
        with log.path.open("rb") as f:
            f.seek(start)
            out = f.read().decode(errors="replace")[-6000:]
        last = next((ln for ln in reversed(out.strip().splitlines()) if ln.strip()), "")
        raise StageError(f"{Path(args[0]).name} exited with {proc.returncode}: {last.strip()[:200]}",
                         kind=classify(out))


def voice_chars_needed(name):
    """Characters still to be voiced: long-video segments without audio, plus unvoiced Shorts."""
    from beats import load, spoken
    build = ROOT / "build" / name
    need = 0
    for seg in load(name):
        if not (build / "voice" / f"{seg['id']}.mp3").exists():
            need += sum(len(spoken(b["text"])) for b in seg["beats"])
    sj = ROOT / "scripts" / name / "shorts.json"
    if sj.exists():
        for s in json.loads(sj.read_text()).get("shorts", []):
            if not (build / "shorts" / s["id"] / "voice.mp3").exists():
                need += sum(len(b.get("text", "")) for b in s.get("beats", []))
    return need


def elevenlabs_left():
    env = load_env(ENV_FILE)
    raw, _ = request("https://api.elevenlabs.io/v1/user/subscription", {"xi-api-key": env["ELEVENLABS_API_KEY"]})
    sub = json.loads(raw)
    return sub.get("character_limit", 0) - sub.get("character_count", 0)


WRITER_FILES = ["script.md", "sources.md", "shorts.json", "description.txt", "upload.json", "writer-report.md"]
WRITER_ALLOWED = [
    "Read", "Write", "Edit", "Glob", "Grep", "WebSearch", "WebFetch", "TodoWrite", "Skill",
    # python3 covers the pipeline's tools and the YouTube skills' helpers (title.py, hookscore.py,
    # chapters.py). upload.py and pipeline.py refuse to run under YT_PIPELINE_WRITER=1, which the writer gets.
    "Bash(python3:*)", "Bash(cd:*)", "Bash(tools/screenshot.sh:*)", "Bash(ls:*)", "Bash(ffprobe:*)",
    "Bash(ffmpeg:*)", "Bash(cat:*)", "Bash(head:*)", "Bash(grep:*)", "Bash(wc:*)", "Bash(mkdir:*)",
]
WRITER_DENIED = ["Bash(python3 tools/youtube:*)", "Bash(python3 tools/pipeline.py:*)", "Bash(rm:*)",
                 "Bash(curl:*)", "Bash(launchctl:*)", "Bash(systemctl:*)"]


class Pause(Exception):
    """Stop the run without counting a failure (waiting on the creator)."""


def claude_bin():
    import shutil
    return shutil.which("claude") or str(Path.home() / ".local/bin/claude")


class Hold(Exception):
    """The video can't go out without a human (the fact-check kept failing). Parked as "held"."""


def model_video():
    """The finished video the writer copies formats from: channel.json "model_video", else the newest
    video folder with every writer file, else the format example that ships with the engine."""
    want = CHANNEL.get("model_video")
    if want and (ROOT / "scripts" / want).is_dir():
        return want
    need = ("script.md", "sources.md", "build_visuals.py", "shorts.json", "upload.json")
    done = [p.name for p in sorted((ROOT / "scripts").glob("[0-9][0-9]-*"))
            if all((p / f).exists() for f in need)] if (ROOT / "scripts").is_dir() else []
    return done[-1] if done else None


def brief_fields():
    m = model_video()
    if m:
        model = {"MODEL_DIR": f"scripts/{m}", "MODEL_DESC": f"videos/{m}-description.txt",
                 "MODEL_THUMB": f"videos/thumbnails/{m}.html"}
    else:
        ex = "tools/writer/example"
        model = {"MODEL_DIR": ex, "MODEL_DESC": f"{ex}/description.txt", "MODEL_THUMB": f"{ex}/thumbnail.html"}
    return {"CHANNEL": CHANNEL_NAME, "CATEGORY": str(CHANNEL.get("youtube_category", 27)), **model}


def run_agent(name, brief, log, label, budget, done, record=True, extra="", fields=None):
    """Run headless Claude with tools/writer/<brief> for video NAME. Returns its final text.
    Raises StageError unless the final text contains `done`; a usage limit is kind "budget", an API
    hiccup kind "transient"."""
    w = config()["writer"]
    d = ROOT / "scripts" / name
    prompt = (TOOLS / "writer" / brief).read_text().replace("{NAME}", name)
    for k, v in {**brief_fields(), **(fields or {})}.items():
        prompt = prompt.replace("{" + k + "}", v)
    if extra:
        prompt += "\n\n## Note from the pipeline\n\n" + extra + "\n"
    cmd = [claude_bin(), "-p", prompt, "--output-format", "json", "--permission-mode", "acceptEdits",
           "--max-budget-usd", str(budget),
           "--allowedTools", *WRITER_ALLOWED, "--disallowedTools", *WRITER_DENIED,
           "--add-dir", str(Path.home() / ".claude" / "skills"), str(Path.home() / ".claude" / "youtube")]
    if w.get("model"):
        cmd += ["--model", w["model"]]
    import os
    env = dict(os.environ, YT_PIPELINE_WRITER="1", DIME_WRITER="1")
    token = load_env(ENV_FILE).get("CLAUDE_CODE_OAUTH_TOKEN")
    if token:
        env["CLAUDE_CODE_OAUTH_TOKEN"] = token
    log(f"  {label}: headless Claude ({brief}), budget ${budget}")
    try:
        proc = subprocess.run(cmd, cwd=ROOT, env=env, capture_output=True, text=True,
                              timeout=w["timeout_minutes"] * 60)
    except subprocess.TimeoutExpired:
        raise StageError(f"{label} ran over {w['timeout_minutes']} minutes")
    try:
        out = json.loads(proc.stdout)
    except json.JSONDecodeError:
        text = (proc.stderr or "") + (proc.stdout or "")
        raise StageError(f"{label} returned no JSON (exit {proc.returncode}): {text.strip()[-300:]}",
                         kind=classify(text))
    if d.is_dir():
        runs = json.loads((d / "agent-runs.json").read_text()) if (d / "agent-runs.json").exists() else []
        runs.append({k: out.get(k) for k in ("subtype", "is_error", "num_turns", "total_cost_usd", "duration_ms",
                                             "session_id")} | {"agent": label, "at": now_iso(),
                                                               "result_tail": (out.get("result") or "")[-1500:]})
        (d / "agent-runs.json").write_text(json.dumps(runs, indent=2) + "\n")
    log(f"  {label}: {out.get('subtype')}, {out.get('num_turns')} turns, ${out.get('total_cost_usd') or 0:.2f}")
    result = out.get("result") or ""
    if out.get("is_error") or done not in result:
        last = result.strip().splitlines()[-1] if result.strip() else str(out.get("subtype"))
        kind = classify(result[-3000:] + " " + (proc.stderr or "")[-2000:]) if out.get("is_error") else "error"
        raise StageError(f"{label} didn't finish: {last[:200]}", kind=kind)
    return result


def repair(name, log, kind, task):
    """A small targeted Claude fix (tools/writer/repair.md), at most `repair.max_runs` per kind per video."""
    r = config()["repair"]
    st = load_state(name)
    runs = st.setdefault("repairs", {})
    if runs.get(kind, 0) >= r["max_runs"]:
        raise StageError(f"{kind} repair already tried {runs[kind]} times: {task[:150]}")
    runs[kind] = runs.get(kind, 0) + 1
    save_state(name, st)
    log(f"  repair ({kind}), run {runs[kind]}: {task[:160]}")
    run_agent(name, "repair.md", log, f"repair-{kind}", r["max_budget_usd"], "REPAIR DONE", fields={"TASK": task})


def stage_write(name, log):
    d = ROOT / "scripts" / name
    missing = [f for f in WRITER_FILES if not (d / f).exists()]
    if not missing and (d / "build_visuals.py").exists():
        log("  script and files already written")
    else:
        w = config()["writer"]
        if not w["enabled"]:
            raise StageError("missing " + ", ".join(missing) + " and the writer is off (pipeline-config.json)")
        if not any((d / f).exists() for f in ("outline.md", "topic.md", "script.md")):
            raise StageError("no outline.md or topic.md to write from")
        st = load_state(name)
        runs = st.get("writer_runs", 0)
        limit = config()["retry"]["max_writer_runs"]
        if runs >= limit:
            raise StageError(f"the writer already ran {runs} times without finishing; still missing: "
                             + ", ".join(missing or ["build_visuals.py"]))
        extra = ""
        if runs or any((d / f).exists() for f in WRITER_FILES):
            have = [f for f in WRITER_FILES + ["build_visuals.py"] if (d / f).exists()]
            extra = ("An earlier writer run stopped partway. These files exist already: " + ", ".join(have)
                     + ". Still missing: " + ", ".join(missing or ["build_visuals.py"]) + ". Read what exists "
                     "and continue from it; don't redo research or steps that are done.")
        st["writer_runs"] = runs + 1
        save_state(name, st)
        try:
            run_agent(name, "brief.md", log, "writer", w["max_budget_usd"], "WRITER DONE", extra=extra)
        except StageError as e:
            if e.kind in ("budget", "transient"):  # not the writer's fault: don't use up a run
                st = load_state(name)
                st["writer_runs"] = runs
                save_state(name, st)
            raise
        missing = [f for f in WRITER_FILES if not (d / f).exists()]
        if missing:
            raise StageError("writer said done, but these are missing: " + ", ".join(missing))
        st = load_state(name)
        st["written"] = now_iso()
        save_state(name, st)
    st = load_state(name)
    if config()["writer"]["require_script_approval"] and not st.get("script_approved"):
        st["status"] = "script_ready"
        save_state(name, st)
        notify(f"{CHANNEL_NAME}: script ready", f"{name}: read script.md and writer-report.md, then queue --approved.")
        raise Pause("script written; waiting for your approval (queue NAME --approved)")


def content_hash(name):
    """Everything the fact-check judges: if none of it changed, a pass still stands."""
    import hashlib
    d = ROOT / "scripts" / name
    h = hashlib.sha1()
    for f in ("script.md", "sources.md", "shorts.json", "description.txt", "upload.json"):
        if (d / f).exists():
            data = (d / f).read_bytes()
            if f == "upload.json":  # prechecks and publish times change on approval; judge the rest
                j = json.loads(data)
                j.pop("prechecks", None)
                j.get("main", {}).pop("publish_at", None)
                for sh in j.get("shorts", []):
                    sh.pop("publish_at", None)
                data = json.dumps(j, sort_keys=True).encode()
            h.update(f.encode() + data)
    thumb = ROOT / "videos" / "thumbnails" / f"{name}.html"
    if thumb.exists():
        h.update(thumb.read_bytes())
    return h.hexdigest()


def check_shorts(name, log):
    """Cards a Short can't draw are fixed here, before the fact-check and the voice, not at the Shorts step."""
    if not (ROOT / "scripts" / name / "shorts.json").exists():
        return
    for attempt in range(2):
        r = subprocess.run([sys.executable, str(TOOLS / "video" / "shorts.py"), name, "--check"],
                           cwd=ROOT, capture_output=True, text=True)
        if r.returncode == 0:
            return
        said = (r.stdout if r.returncode == 3 else r.stderr or r.stdout).strip()[-800:]
        if r.returncode != 3 or attempt:  # 3 = shorts.py's BAD_PLAN; anything else isn't a card problem
            raise StageError(f"shorts.json check failed: {said[-300:]}")
        repair(name, log, "shorts-cards",
               f"scripts/{name}/shorts.json has cards that can't be rendered: {said}. Fix only those cards, with the "
               f"card types and fields brief.md's shorts.json step lists, keeping the same facts and wording as far as "
               f"they fit. Check with `python3 tools/video/shorts.py {name} --check`.")


def stage_verify(name, log):
    d = ROOT / "scripts" / name
    check_shorts(name, log)
    st = load_state(name)
    if st.get("verified_by_hand"):
        log(f"  fact-checked by hand ({st['verified_by_hand']}), skipped")
        return
    if st.get("verified") == content_hash(name):
        log("  fact-check already passed for this version")
        return
    v = config()["verify"]
    for round_ in range(v["max_revisions"] + 1):
        report = None
        for crash in range(2):  # a crashed check isn't a verdict: run it once more without using a round
            before = (d / "verify-report.json").stat().st_mtime if (d / "verify-report.json").exists() else 0
            try:
                run_agent(name, "verify.md", log, "fact-check", v["max_budget_usd"], "VERIFY")
                if (d / "verify-report.json").stat().st_mtime <= before:
                    raise StageError("fact-check didn't write a new verify-report.json")
                report = json.loads((d / "verify-report.json").read_text())
                break
            except (StageError, OSError, json.JSONDecodeError) as e:
                if isinstance(e, StageError) and e.kind != "error":
                    raise
                if crash:
                    raise StageError(f"fact-check crashed twice: {e}")
                log(f"  fact-check crashed ({e}); running it once more")
        blockers = [i for i in report.get("issues", []) if i.get("severity") == "blocker"]
        log(f"  fact-check: {report.get('verdict')}, {len(blockers)} blocker(s), "
            f"{len(report.get('issues', [])) - len(blockers)} minor")
        for i in blockers:
            log(f"    - {i.get('where')}: {i.get('problem')}"[:200])
        if report.get("verdict") == "pass" and not blockers:
            st = load_state(name)
            st["verified"] = content_hash(name)
            st["verified_at"] = now_iso()
            save_state(name, st)
            return
        if round_ == v["max_revisions"]:
            break
        log(f"  revise round {round_ + 1}")
        run_agent(name, "revise.md", log, "revise", config()["writer"]["max_budget_usd"], "REVISE DONE")
        check_shorts(name, log)
    raise Hold(f"fact-check still failing after {v['max_revisions']} revisions (see verify-report.md)")


def check_disk(log):
    """Before a video is built (about 2–2.5 GB): run the cleanup if the folder is over cleanup.max_gb or the
    disk has less than cleanup.min_free_gb free, and wait (no failure counted) if there still isn't room."""
    import shutil
    c = {"max_gb": 100, "min_free_gb": 5, **config().get("cleanup", {})}
    free = shutil.disk_usage(ROOT).free / 1024 ** 3
    run_tool(log, [TOOLS / "cleanup.py", "--held-lock"])
    after = shutil.disk_usage(ROOT).free / 1024 ** 3
    if after < c["min_free_gb"]:
        raise StageError(f"disk nearly full: {after:.1f} GB free, keeping {c['min_free_gb']} GB (cleanup.min_free_gb); "
                         f"free some space or lower cleanup.max_gb", kind="budget")
    if after > free + 0.05:
        log(f"  disk: {after - free:.1f} GB freed by the cleanup")


def stage_preflight(name, log):
    check_disk(log)
    d = ROOT / "scripts" / name
    missing = [f for f in ("script.md", "upload.json") if not (d / f).exists()]
    if not (d / "visuals.json").exists() and not (d / "build_visuals.py").exists():
        missing.append("visuals.json or build_visuals.py")
    if missing:
        raise StageError("missing " + ", ".join(missing))
    need = voice_chars_needed(name)
    if need:
        try:
            left = elevenlabs_left()
        except urllib.error.HTTPError as e:
            msg = explain(e)
            raise StageError(f"could not read the ElevenLabs balance: {msg}", kind=classify(msg))
        margin = config()["min_elevenlabs_left"]
        log(f"  voice: {need:,} characters to generate, {left:,} left (keeping {margin:,} in reserve)")
        if left - need < margin:
            raise StageError(f"ElevenLabs balance too low: {left:,} left, {need:,} needed + {margin:,} reserve",
                             kind="budget")
    else:
        log("  voice: everything already voiced")


def stage_voice(name, log):
    d = ROOT / "scripts" / name
    if (d / "agent-runs.json").exists() or (d / "writer-run.json").exists():
        from beats import load
        from voiceover import segment_text
        vdir = ROOT / "build" / name / "voice"
        stale_dir = vdir / f"stale-{datetime.now():%Y%m%d-%H%M%S}"
        for seg in load(name):
            info = vdir / f"{seg['id']}.json"
            if info.exists() and json.loads(info.read_text()).get("text") != segment_text(seg)[0]:
                stale_dir.mkdir(exist_ok=True)
                for f in vdir.glob(f"{seg['id']}.*"):
                    f.rename(stale_dir / f.name)
                log(f"  {seg['id']}: words changed, re-voicing (old take in {stale_dir.name}/)")
    run_tool(log, [TOOLS / "video" / "voiceover.py", name])


def stage_visuals(name, log):
    bv = ROOT / "scripts" / name / "build_visuals.py"
    if bv.exists():
        # build_visuals.py rewrites visuals.json every time; when the content is the same, keep the old file
        # time, or QC sees the mp4 as "older than visuals.json" and sends every run back to render
        vj = ROOT / "scripts" / name / "visuals.json"
        before = (vj.read_bytes(), vj.stat()) if vj.exists() else None
        run_tool(log, [bv])  # times cuts to the voice alignment, so it runs after voice
        if before and vj.exists() and vj.read_bytes() == before[0]:
            os.utime(vj, ns=(before[1].st_atime_ns, before[1].st_mtime_ns))
    run_tool(log, [TOOLS / "video" / "fetch_media.py", name])
    # graphics.py rewrites every overlay, and render's beat cache keys on the badges' mtimes, so an
    # unneeded graphics run re-renders every beat (~5 min). Only run it when visuals.json changed.
    import hashlib
    digest = hashlib.sha1((ROOT / "scripts" / name / "visuals.json").read_bytes()).hexdigest()
    st = load_state(name)
    if st.get("graphics_for") == digest and (ROOT / "build" / name / "overlays").is_dir():
        log("  graphics: visuals.json unchanged since the last graphics run, skipped")
        return
    run_tool(log, [TOOLS / "video" / "graphics.py", name])
    st = load_state(name)
    st["graphics_for"] = digest
    save_state(name, st)


def file_key(*paths):
    """Fingerprint of files' contents (missing files count as empty)."""
    import hashlib
    h = hashlib.sha1()
    for p in paths:
        h.update(str(p).encode() + (p.read_bytes() if p.exists() else b"-"))
    return h.hexdigest()


def stamp_key(*paths):
    """Fingerprint of files' sizes and times: cheap, for big outputs like mp4s."""
    import hashlib
    h = hashlib.sha1()
    for p in paths:
        h.update(f"{p}:{p.stat().st_size}:{p.stat().st_mtime_ns}".encode() if p.exists() else f"{p}:-".encode())
    return h.hexdigest()


def already_done(name, stage, key, outputs, log):
    """True if STAGE finished before with the same inputs and its outputs still exist."""
    rec = (load_state(name).get("stages") or {}).get(stage) or {}
    if rec.get("status") == "done" and rec.get("key") == key and all(p.exists() for p in outputs):
        log(f"  {stage}: done before with the same inputs, skipped")
        return True
    return False


def shorts_files(name):
    sj = ROOT / "scripts" / name / "shorts.json"
    ids = [x["id"] for x in json.loads(sj.read_text()).get("shorts", [])] if sj.exists() else []
    return [ROOT / "videos" / "shorts" / f"{name}-{i}.mp4" for i in ids]


def stage_render(name, log):
    d = ROOT / "scripts" / name
    key = file_key(d / "visuals.json", ROOT / "build" / name / "timeline.json")
    outs = [ROOT / "videos" / f"{name}.mp4", ROOT / "videos" / f"{name}.srt"]
    if already_done(name, "render", key, outs, log):
        return {"key": key}
    run_tool(log, [TOOLS / "video" / "render.py", name])
    return {"key": key}


def stage_shorts(name, log):
    d = ROOT / "scripts" / name
    if not (d / "shorts.json").exists():
        log("  no shorts.json, skipped")
        return
    key = file_key(d / "shorts.json", d / "visuals.json", ROOT / "build" / name / "timeline.json")
    if already_done(name, "shorts", key, shorts_files(name), log):
        return {"key": key}
    run_tool(log, [TOOLS / "video" / "shorts.py", name])
    return {"key": key}


def stage_package(name, log):
    """Fill {{chapters}} and {{credits}} in scripts/NAME/description.txt -> videos/NAME-description.txt."""
    tpl = ROOT / "scripts" / name / "description.txt"
    if not tpl.exists():
        log("  no description template (scripts/NAME/description.txt); upload.json's own file is used")
        return
    text = tpl.read_text()
    for key, suffix in (("chapters", "-chapters.txt"), ("credits", "-credits.txt")):
        f = ROOT / "videos" / f"{name}{suffix}"
        if "{{" + key + "}}" in text:
            if not f.exists():
                raise StageError(f"description needs {f.name}, which render didn't write")
            text = text.replace("{{" + key + "}}", f.read_text().strip())
    if "{{" in text:
        raise StageError("description.txt has an unknown {{placeholder}}")
    (ROOT / "videos" / f"{name}-description.txt").write_text(text.strip() + "\n")
    log("  wrote videos/" + f"{name}-description.txt")


def stage_thumbnail(name, log):
    """Render the thumbnail image from its HTML with headless Chrome: seconds, no Claude. Only a missing
    or unrenderable HTML gets a small targeted repair; the writer never runs again for a thumbnail."""
    from PIL import Image
    d = ROOT / "scripts" / name
    m = json.loads((d / "upload.json").read_text())
    target = ROOT / (m["main"].get("thumbnail") or f"videos/thumbnails/{name}.jpg")
    html = ROOT / "videos" / "thumbnails" / f"{name}.html"
    if not html.exists():
        if target.exists():
            log(f"  no {html.name}; keeping the existing {target.name}")
            return
        repair(name, log, "thumbnail",
               f"The thumbnail is missing: neither videos/thumbnails/{name}.html nor {target.relative_to(ROOT)} "
               f"exists. Write videos/thumbnails/{name}.html following brief.md's thumbnail rules (1280x720, brand "
               f"fonts and colors, at most three words that match the title in upload.json and are supported by "
               f"sources.md; photos only PD/CC0/CC BY, never an AI image of a real person). Don't render it.")
        if not html.exists():
            raise StageError(f"the thumbnail repair wrote no {html.name}")
    key = file_key(html)
    if already_done(name, "thumbnail", key, [target], log):
        return {"key": key}
    png = ROOT / "build" / name / "thumbnail.png"
    png.parent.mkdir(parents=True, exist_ok=True)
    for attempt in range(3):
        r = subprocess.run(["bash", str(TOOLS / "screenshot.sh"), str(html), str(png), "1280", "720"],
                           cwd=ROOT, capture_output=True, text=True)
        if r.returncode == 0 and png.exists():
            break
        log(f"  screenshot failed (try {attempt + 1}): {(r.stderr or r.stdout).strip()[-200:]}")
        if attempt == 1:  # twice failed: the HTML itself may be broken
            repair(name, log, "thumbnail",
                   f"videos/thumbnails/{name}.html doesn't render with tools/screenshot.sh (headless Chrome) at "
                   f"1280x720: {(r.stderr or r.stdout).strip()[-300:]}. Fix the HTML so it renders, keeping its "
                   f"words and design.")
    else:
        raise StageError(f"couldn't render {html.name} after a repair")
    img = Image.open(png).convert("RGB")
    if img.size != (1280, 720):
        img = img.resize((1280, 720), Image.LANCZOS)
    for q in (92, 85, 75, 65):
        img.save(target, "JPEG", quality=q, optimize=True)
        if target.stat().st_size < 2 * 1024 * 1024:
            break
    else:
        raise StageError(f"{target.name} is still over 2 MB")
    log(f"  rendered {target.relative_to(ROOT)} ({target.stat().st_size // 1024} KB)")
    return {"key": key}


def qc_key(name):
    d = ROOT / "scripts" / name
    m = json.loads((d / "upload.json").read_text()) if (d / "upload.json").exists() else {"main": {}}
    files = [ROOT / "videos" / f"{name}.mp4", ROOT / "videos" / f"{name}.srt",
             ROOT / "videos" / f"{name}-credits.txt", ROOT / "videos" / f"{name}-chapters.txt",
             ROOT / "build" / name / "media" / "credits.json", *shorts_files(name)]
    if m["main"].get("thumbnail"):
        files.append(ROOT / m["main"]["thumbnail"])
    return stamp_key(*files) + file_key(d / "upload.json")


def stage_qc(name, log):
    key = qc_key(name)
    report_path = ROOT / "build" / name / "qc" / "report.json"
    if already_done(name, "qc", key, [report_path], log):
        return {"key": key}
    try:
        run_tool(log, [TOOLS / "video" / "qc.py", name])
    except StageError as e:
        if e.kind != "error" or not report_path.exists():
            raise
        fails = [r for r in json.loads(report_path.read_text())["rows"] if r["level"] == "FAIL"]
        if qc_overdue(name, fails, log):
            return {"key": key, "overridden": True}
        route_qc(name, fails, log)
        raise StageError("QC failed: " + "; ".join(f"{r['area']}: {r['msg']}" for r in fails)[:300])
    st = load_state(name)
    if st.pop("qc_failing_since", None):
        save_state(name, st)
    return {"key": key}


def hours_since(iso):
    return (datetime.now(timezone.utc) - datetime.fromisoformat(iso.replace("Z", "+00:00"))).total_seconds() / 3600


def qc_blocking(r):
    """QC failures no override lets through: a disallowed photo license, or a file that isn't there."""
    return r["area"].startswith("licenses") or r["area"] == "files" or \
        any(w in r["msg"] for w in ("missing", "not rendered", "could not measure"))


def qc_overdue(name, fails, log):
    """True when QC has failed for longer than qc.override_after_hours and every failure is one an upload
    can live with (loudness, silence, black, chapters, length...): the video goes on, and that's logged."""
    st = load_state(name)
    since = st.setdefault("qc_failing_since", now_iso())
    save_state(name, st)
    limit = config()["qc"]["override_after_hours"]
    if limit is None or hours_since(since) < limit:
        return False
    blocking = [r for r in fails if qc_blocking(r)]
    if blocking:
        log(f"  QC failing for {hours_since(since):.0f} h, but can't be overridden: "
            + "; ".join(f"{r['area']}: {r['msg']}" for r in blocking))
        return False
    what = "; ".join(f"{r['area']}: {r['msg']}" for r in fails)
    for r in fails:
        log(f"  QC FAIL {r['area']}: {r['msg']}")
    log(f"  QC OVERRIDDEN: failing for {hours_since(since):.0f} h (limit {limit} h); going on anyway")
    st = load_state(name)
    st.setdefault("qc_overrides", []).append({"at": now_iso(), "fails": what[:500]})
    st.pop("qc_failing_since", None)
    save_state(name, st)
    notify(f"{CHANNEL_NAME}: QC overridden", f"{name} failed QC for {limit} h and went on anyway: {what}"[:220])
    return True


def route_qc(name, fails, log):
    """Send QC failures to the step that can fix them. Raises a StageError with `rewind` set, or
    returns when nothing automatic can help (the caller then counts a real error)."""
    def has(area, text=""):
        return [r for r in fails if r["area"].startswith(area) and text in r["msg"]]
    desc = lambda rows: "; ".join(f"{r['area']}: {r['msg']}" for r in rows)  # noqa: E731
    for r in fails:
        log(f"  QC FAIL {r['area']}: {r['msg']}")
    if has("video", "missing") or has("video", "older than") or has("chapters", "missing") or \
            [r for r in fails if r["area"] == "files"]:
        raise StageError("QC: the render is missing or out of date", rewind="render")
    if has("licenses", "no build"):
        raise StageError("QC: photo credits missing", rewind="visuals")
    if has("licenses"):
        repair(name, log, "licenses",
               f"QC found photos whose license isn't allowed: {desc(has('licenses'))}. In "
               f"scripts/{name}/build_visuals.py (or visuals.json if there's no build_visuals.py), replace each "
               f"with a PD/CC0/CC BY photo from Wikimedia Commons, a Pixabay clip, or a card.")
        raise StageError("QC: photo licenses repaired", rewind="visuals")
    if has("chapters"):
        repair(name, log, "chapters",
               f"QC rejected the YouTube chapters: {desc(has('chapters'))}. Fix \"youtube_chapters\" in "
               f"scripts/{name}/build_visuals.py (or visuals.json): first at 0:00, at least 3, each at least 10 s.")
        raise StageError("QC: chapters repaired", rewind="visuals")
    if has("short", "not rendered"):
        raise StageError("QC: a Short is missing", rewind="shorts")
    if has("short", "over 3:00"):
        repair(name, log, "shorts",
               f"QC: {desc(has('short', 'over 3:00'))}. Shorten that Short in scripts/{name}/shorts.json so its "
               f"narration and shots run under 2:50; keep its first line and its claims.")
        raise StageError("QC: Short shortened", rewind="shorts")
    if has("upload.json"):
        repair(name, log, "upload-json",
               f"QC found scripts/{name}/upload.json invalid: {desc(has('upload.json'))}. Fix only those "
               f"fields, keeping the shape brief.md describes (title at most 100 characters, no < or > in titles or "
               f"descriptions, description at most 5000 bytes, tags at most 500 characters in all).")
        raise StageError("QC: upload.json repaired", rewind="qc")


def stage_upload(name, log):
    if PAUSE.exists():
        raise StageError("PIPELINE_PAUSED exists")
    us_path = ROOT / "scripts" / name / "upload-state.json"
    if us_path.exists():
        m = json.loads((ROOT / "scripts" / name / "upload.json").read_text())
        us = json.loads(us_path.read_text())
        stale = []
        for iid, it in [("main", m["main"])] + [(x["id"], x) for x in m.get("shorts", [])]:
            up = us.get(iid, {}).get("uploaded")
            f = ROOT / it["file"]
            if up and f.exists() and f.stat().st_mtime > datetime.fromisoformat(up.replace("Z", "+00:00")).timestamp():
                stale.append(iid)
        if stale:
            log(f"  re-rendered since upload: {', '.join(stale)}; replacing the private drafts")
            run_tool(log, [TOOLS / "youtube" / "upload.py", "replace", name, *stale])
    run_tool(log, [TOOLS / "youtube" / "upload.py", "upload", name])


def stage_schedule(name, log):
    if not config()["auto_approve"]:
        raise Pause("uploaded private; waiting for `approve`")
    us = json.loads((ROOT / "scripts" / name / "upload-state.json").read_text())
    if us.get("main", {}).get("publish_at"):
        log(f"  already scheduled for {us['main']['publish_at']}")
        return
    approve(name, auto=True, log=log)


STAGES = [("write", stage_write), ("verify", stage_verify), ("preflight", stage_preflight), ("voice", stage_voice),
          ("visuals", stage_visuals), ("render", stage_render), ("shorts", stage_shorts), ("package", stage_package),
          ("thumbnail", stage_thumbnail), ("qc", stage_qc), ("upload", stage_upload), ("schedule", stage_schedule)]
STAGE_NAMES = [s for s, _ in STAGES]


# ---------------------------------------------------------------- commands

UNFINISHED = ("failed", "waiting", "running")


def pick(name=None, resume_only=False):
    """Unfinished videos first (a failed or interrupted run continues where it stopped), then the queue."""
    if name:
        st = load_state(name)
        if not st:
            sys.exit(f"{name} isn't queued (run `pipeline.py queue {name}` first).")
        return name, st
    rows = all_videos()
    for n, st in rows:
        if st["status"] in UNFINISHED:
            return n, st
    if not resume_only:
        for n, st in rows:
            if st["status"] == "queued":
                return n, st
    return None, None


def next_number():
    nums = [int(p.name[:2]) for p in (ROOT / "scripts").iterdir() if re.match(r"\d\d-", p.name)]
    return max(nums, default=0) + 1


def scout(log):
    """Queue empty: let headless Claude pick the next topic and write its outline. Returns the new NAME.
    Its folder is registered before it starts, so a scout that stops partway is continued, not restarted."""
    existing = sorted(p.name for p in (ROOT / "scripts").iterdir() if re.fullmatch(r"\d\d-scout", p.name))
    tmp = existing[0] if existing else f"{next_number():02d}-scout"
    d = ROOT / "scripts" / tmp
    d.mkdir(exist_ok=True)
    st = load_state(tmp) or {"status": "scouting", "started": now_iso(), "scout_runs": 0}
    runs, limit = st.get("scout_runs", 0), config()["retry"]["max_scout_runs"]
    if runs >= limit:
        st.update(status="stuck", stuck_stage="scout", error=f"scout: ran {runs} times without finishing")
        save_state(tmp, st)
        raise StageError(f"the scout ran {runs} times without finishing (scripts/{tmp}); "
                         f"`pipeline.py retry {tmp} --stage scout` to try again")
    st.update(status="scouting", scout_runs=runs + 1)
    save_state(tmp, st)
    extra = ("An earlier scout run stopped partway. Read what it left in this folder and in research/ "
             "(today's competition and search files) and continue from it.") if runs else ""
    try:
        result = run_agent(tmp, "scout.md", log, "scout", config()["scout"]["max_budget_usd"], "SCOUT DONE",
                           extra=extra)
    except StageError as e:
        st = load_state(tmp)
        if e.kind in ("budget", "transient"):
            st["scout_runs"] = runs
        st["error"] = f"scout: {e}"
        save_state(tmp, st)
        raise
    m = re.search(r"SCOUT DONE:\s*([a-z0-9-]+)", result)
    slug = m.group(1).strip("-") if m else "next"
    if not (d / "outline.md").exists():
        raise StageError("scout said done but wrote no outline.md")
    name = f"{tmp[:2]}-{slug}"[:60]
    d.rename(ROOT / "scripts" / name)
    st = load_state(name)
    st.update(status="queued", queued=now_iso(), error=None, scouted=now_iso())
    save_state(name, st)
    log(f"  scout picked {name}")
    return name


def schedule_waiting(log):
    """With auto_approve, schedule videos that are uploaded and fact-checked but not yet scheduled."""
    for name, st in all_videos():
        if st["status"] != "awaiting_approval":
            continue
        if not (st.get("verified_by_hand") or st.get("verified") == content_hash(name)):
            continue
        log(f"=== {name}: uploaded and fact-checked, scheduling")
        try:
            approve(name, auto=True, log=log)
        except StageError as e:
            log(f"  could not schedule {name}: {e}")


def run_stage(name, fn, log):
    """Run one step; short glitches are retried here after the configured waits."""
    waits = config()["retry"]["waits_seconds"]
    for i in range(len(waits) + 1):
        try:
            return fn(name, log)
        except StageError as e:
            if e.kind != "transient" or i == len(waits):
                raise
            log(f"  short glitch: {e}; retrying in {waits[i]} s ({i + 1}/{len(waits)})")
            time.sleep(waits[i])


def forget(name, stages):
    st = load_state(name)
    for s_ in stages:
        (st.get("stages") or {}).pop(s_, None)
    save_state(name, st)


def record_failure(name, stage, e, log):
    """Count a failure against one step. Returns the exit code."""
    st = load_state(name)
    rec = st.setdefault("stages", {}).setdefault(stage, {})
    r = config()["retry"]
    if e.kind == "budget":
        rec.update(status="waiting", error=str(e), at=now_iso())
        st.update(status="waiting", error=f"{stage}: {e}")
        save_state(name, st)
        log(f"WAITING at {stage} (out of budget; nothing counted, continues at the next run): {e}")
        notify(f"{CHANNEL_NAME}: waiting", f"{name} paused at {stage}, out of budget: {e}"[:220])
        return 0
    if e.kind == "transient":
        rec["glitches"] = rec.get("glitches", 0) + 1
        stuck = rec["glitches"] >= r["max_glitch_runs"]
        count = f"{rec['glitches']} runs ended on a glitch"
    else:
        rec["attempts"] = rec.get("attempts", 0) + 1
        stuck = rec["attempts"] >= r["max_stage_attempts"]
        count = f"failed {rec['attempts']} times"
    # a failure that resets its own count (QC sending the video back to render) would otherwise loop forever
    since = st.setdefault("failing_since", now_iso())
    if not stuck and r.get("give_up_after_hours") and hours_since(since) >= r["give_up_after_hours"]:
        stuck = True
        count += f", failing for {hours_since(since):.0f} h"
    rec.update(status="stuck" if stuck else "failed", error=str(e), at=now_iso())
    st.update(status="stuck" if stuck else "failed", error=f"{stage}: {e}", stuck_stage=stage if stuck else None)
    save_state(name, st)
    if stuck:
        log(f"STUCK at {stage} ({count}): {e}")
        notify(f"{CHANNEL_NAME}: step stuck",
               f"{name}: {stage} {count}. {e} Fix it, then: pipeline.py retry {name} --stage {stage}"[:240])
    else:
        what = "a network or service glitch" if e.kind == "transient" else "an error"
        log(f"FAILED at {stage} ({what}, {count}); the next run continues from here: {e}")
        notify(f"{CHANNEL_NAME}: run failed", f"{name} stopped at {stage} ({what}); retried at the next run. {e}"[:220])
    return 1


def warn_empty_slot(log):
    """The catch-up run: if today's long-video slot has nothing scheduled, say so once."""
    today = datetime.now(tz())
    if today.date() in taken_days():
        return
    for slot in config()["long_slots"]:
        dname, hm = slot.split()
        if DAYS[today.weekday()] == dname:
            h, m = map(int, hm.split(":"))
            if (h, m) > (today.hour, today.minute):
                log(f"Nothing is scheduled for today's {hm} slot.")
                notify(f"{CHANNEL_NAME}: no video today", f"Nothing is scheduled for today's {hm} slot.")
            return


def wrong_host(log):
    """pipeline-config.json "run_on": the hostname that runs the pipeline. Any other machine with a copy of the
    folder (the Mac after the move to the server) refuses to run or audit, so nothing is made or uploaded twice."""
    import socket
    want, here = config().get("run_on"), socket.gethostname()
    if want and want != here:
        log(f"run_on is {want!r} in pipeline-config.json and this machine is {here!r}: nothing run.")
        return True
    return False


def cmd_run(args):
    log = Log()
    if wrong_host(log):
        return 0
    resume_only = getattr(args, "resume_only", False)
    if PAUSE.exists():
        log("PIPELINE_PAUSED exists: nothing run.")
        return 0
    lock = LOCK.open("w")
    try:
        fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
    except BlockingIOError:
        log("Another run holds the lock: nothing run.")
        return 0
    try:
        return run_locked(args, log, resume_only)
    finally:
        lock.close()


def run_locked(args, log, resume_only):
    if config()["auto_approve"] and not args.dry_run:
        schedule_waiting(log)
    name, st = pick(args.name, resume_only)
    if not name and resume_only:
        log("Catch-up run: nothing unfinished.")
        if not args.dry_run:
            warn_empty_slot(log)
        return 0
    if not name:
        if not config()["auto_topics"]:
            log("Queue empty: nothing to make today.")
            return 0
        if args.dry_run:
            log("Queue empty: would run the scout for video " + f"{next_number():02d}")
            return 0
        log("Queue empty: running the scout")
        try:
            name = run_stage(None, lambda _n, lg: scout(lg), log)
        except StageError as e:
            if e.kind == "budget":
                log(f"WAITING at scout (out of budget): {e}")
                notify(f"{CHANNEL_NAME}: waiting", f"The scout is out of budget; it continues at the next run. {e}"[:220])
                return 0
            log(f"FAILED at scout: {e}")
            notify(f"{CHANNEL_NAME}: scout failed", f"{e} It continues at the next run."[:220])
            return 1
        st = load_state(name)
    if args.dry_run:
        log(f"Would run {name} (status {st['status']}): " + " -> ".join(STAGE_NAMES))
        for s_, rec in (st.get("stages") or {}).items():
            log(f"  {s_}: {rec.get('status')}" + (f" ({rec['error'][:120]})" if rec.get("error") else ""))
        d = ROOT / "scripts" / name
        missing = [f for f in WRITER_FILES if not (d / f).exists()]
        log("  write: " + ("would run the writer for " + ", ".join(missing) if missing else "already written"))
        log("  verify: " + ("passed for this version" if st.get("verified") == content_hash(name)
                            or st.get("verified_by_hand") else "would run the fact-check"))
        return 0

    log(f"=== {name}: run" + (f" (continuing after: {st['error'][:150]})" if st.get("error") else ""))
    st.update(status="running", started=now_iso(), error=None)
    save_state(name, st)
    i, rewound = 0, set()
    while i < len(STAGES):
        stage, fn = STAGES[i]
        st = load_state(name)
        st["stage"] = stage
        save_state(name, st)
        log(f"[{stage}]")
        try:
            res = run_stage(name, fn, log)
        except Pause as e:
            log(f"PAUSED after {stage}: {e}")
            return 0
        except Hold as e:
            st = load_state(name)
            st.update(status="held", error=f"{stage}: {e}")
            save_state(name, st)
            log(f"HELD at {stage}: {e}")
            notify(f"{CHANNEL_NAME}: video held", f"{name}: {e}"[:220])
            return 1
        except StageError as e:
            if e.rewind and e.rewind not in rewound:
                rewound.add(e.rewind)
                log(f"  {e}; going back to {e.rewind}")
                forget(name, STAGE_NAMES[STAGE_NAMES.index(e.rewind):])
                i = STAGE_NAMES.index(e.rewind)
                continue
            return record_failure(name, stage, e, log)
        st = load_state(name)
        rec = st.setdefault("stages", {}).setdefault(stage, {})
        rec.update(status="done", at=now_iso(), error=None, attempts=0, glitches=0, **(res or {}))
        save_state(name, st)
        i += 1
    st = load_state(name)
    if st.get("status") not in ("scheduled", "published"):
        st["status"] = "awaiting_approval"
    st.update(stage=None, error=None, stuck_stage=None, finished=now_iso())
    st.pop("failing_since", None)
    save_state(name, st)
    log(f"=== {name}: done ({st['status']})")
    return 0


def cmd_retry(args):
    """Forget STAGE (and every later step) so they run again, clear stuck, and run the video now."""
    st = load_state(args.name)
    if not st:
        sys.exit(f"{args.name} has no pipeline.json.")
    stage = args.stage or st.get("stuck_stage") or (st.get("error") or "").split(":")[0] or None
    if stage == "scout":
        st.update(status="scouting", scout_runs=0, stuck_stage=None, error=None)
        save_state(args.name, st)
        print(f"{args.name}: scout reset; it runs again at the next run when the queue is empty.")
        return 0
    if stage not in STAGE_NAMES:
        sys.exit(f"Which step? One of: {', '.join(STAGE_NAMES)}")
    forget(args.name, STAGE_NAMES[STAGE_NAMES.index(stage):])
    st = load_state(args.name)
    if stage == "write":
        st["writer_runs"] = 0
    if stage in ("write", "verify"):
        st.pop("verified", None)
    if stage in ("thumbnail", "qc", "visuals", "shorts"):
        st["repairs"] = {}
    st.pop("failing_since", None)
    st.pop("qc_failing_since", None)
    st.update(status="failed", stuck_stage=None, error=f"{stage}: retry asked by you")
    save_state(args.name, st)
    print(f"{args.name}: retrying from {stage}.")
    if args.later:
        return 0
    args.dry_run, args.resume_only = False, False
    return cmd_run(args)


def cmd_audit(args):
    """Monthly channel audit: collect the numbers (stats.py, with the token), then a headless Claude runs the
    yt-audit skill on them and writes audits/YYYY-MM-audit.md and audits/guidance.md for the scout and writer."""
    log = Log()
    if wrong_host(log):
        return 0
    today = datetime.now(tz()).date()
    month = today.strftime("%Y-%m")
    out = ROOT / "audits" / f"{month}-audit.md"
    if out.exists() and not args.force:
        log(f"audit: {out.relative_to(ROOT)} exists already (use --force to redo it)")
        return 0
    (ROOT / "audits").mkdir(exist_ok=True)
    stats = ROOT / "analytics" / today.isoformat()
    log("=== monthly audit")
    try:
        run_stage(None, lambda _n, lg: run_tool(lg, [TOOLS / "youtube" / "stats.py", "--out", stats]), log)
        result = run_stage(None, lambda _n, lg: run_agent(
            "audit", "audit.md", lg, "audit", config()["audit"]["max_budget_usd"], "AUDIT DONE",
            fields={"DATE": today.isoformat(), "MONTH": month, "STATS": str(stats.relative_to(ROOT))}), log)
    except StageError as e:
        log(f"audit FAILED ({e.kind}): {e}")
        notify(f"{CHANNEL_NAME}: audit failed", f"{e} It runs again tomorrow."[:220])
        return 1
    if not out.exists():
        log("audit said done but wrote no report")
        notify(f"{CHANNEL_NAME}: audit failed", "The audit wrote no report; it runs again tomorrow.")
        return 1
    fix = (re.search(r"AUDIT DONE:\s*(.+)", result) or [None, "see the report"])[1].strip()
    log(f"audit: {out.relative_to(ROOT)}; fix: {fix}")
    notify(f"{CHANNEL_NAME}: monthly audit", f"{fix} ({out.relative_to(ROOT)})"[:220])
    return 0


def cmd_queue(args):
    d = ROOT / "scripts" / args.name
    if not any((d / f).exists() for f in ("outline.md", "topic.md", "script.md")):
        sys.exit(f"scripts/{args.name}/ needs an outline.md, topic.md or script.md first "
                 f"(`pipeline.py new {args.name} \"topic\"` makes a topic.md).")
    st = load_state(args.name) or {}
    st.update(status="queued", queued=now_iso(), attempts=0, error=None, stuck_stage=None)
    if args.approved:
        st["script_approved"] = now_iso()
    save_state(args.name, st)
    print(f"Queued {args.name}. It's made on the next run"
          + ("" if (d / "script.md").exists() else ", starting with the writer") + ".")


def cmd_new(args):
    if not re.fullmatch(r"\d\d-[a-z0-9-]+", args.name):
        sys.exit("NAME must look like 14-levi-strauss-jacob-davis")
    d = ROOT / "scripts" / args.name
    if d.exists():
        sys.exit(f"scripts/{args.name} exists already.")
    d.mkdir(parents=True)
    (d / "topic.md").write_text(f"# Video {args.name[:2]} topic\n\n{args.topic.strip()}\n")
    args.approved = False
    cmd_queue(args)


def cmd_unqueue(args):
    st = load_state(args.name)
    if not st:
        sys.exit("Not queued.")
    st["status"] = "parked"
    save_state(args.name, st)
    print(f"Parked {args.name}; `queue` it again to resume.")


def cmd_status(_args):
    rows = all_videos()
    if not rows:
        print("Nothing queued.")
    for name, st in rows:
        extra = st.get("error") or st.get("publish_at") or ""
        if st.get("stuck_stage"):
            extra = f"[retry: pipeline.py retry {name} --stage {st['stuck_stage']}] " + extra
        print(f"{name:40} {st['status']:18} {extra[:160]}")
    print(f"\nPaused: {'yes' if PAUSE.exists() else 'no'}.  Next slots: "
          + ", ".join(t.strftime('%a %d %b %H:%M') for t in next_slots(3))
          + "  (days already taken on YouTube are skipped when scheduling)")
    import shutil
    c = {"max_gb": 100, "min_free_gb": 5, **config().get("cleanup", {})}
    used = subprocess.run(["du", "-sk", str(ROOT)], capture_output=True, text=True).stdout.split()
    used_gb = int(used[0]) / 1024 ** 2 if used else 0
    print(f"Disk: folder {used_gb:.1f} of {c['max_gb']} GB; {shutil.disk_usage(ROOT).free / 1024 ** 3:.0f} GB free "
          f"on the disk (keeping {c['min_free_gb']} GB).")


def taken_days():
    days = set()
    for d in (ROOT / "scripts").iterdir():
        us = d / "upload-state.json"
        if us.exists():
            main = json.loads(us.read_text()).get("main", {})
            when = main.get("publish_at") or main.get("published")
            if when:
                days.add(datetime.fromisoformat(when.replace("Z", "+00:00")).astimezone(tz()).date())
    return days


def youtube_taken_days(log=print):
    """Days that already have a long video scheduled or published on YouTube that the pipeline didn't make
    (an existing channel's own uploads, a video uploaded by hand). Read-only, a few units of API quota;
    any error just means nothing extra is avoided. Off with "respect_youtube_schedule": false."""
    if not config().get("respect_youtube_schedule", True):
        return set()
    try:
        sys.path.insert(0, str(TOOLS / "youtube"))
        import stats
        import upload as yup
        _, videos = stats.list_uploads(yup.YouTube(), limit=50)
    except BaseException as e:  # noqa: BLE001  (upload.py exits when there's no sign-in)
        log(f"  (couldn't read the channel's own schedule from YouTube: {type(e).__name__}; going on)")
        return set()
    days = set()
    for v in videos:
        if v["kind"] != "long":
            continue
        when = v.get("publish_at") or (v["published"] if v["privacy"] == "public" else None)
        if when:
            days.add(datetime.fromisoformat(when.replace("Z", "+00:00")).astimezone(tz()).date())
    return days


def tz():
    return ZoneInfo(config()["timezone"])


def next_slots(n, after=None, extra_taken=()):
    after = after or datetime.now(tz()) + timedelta(hours=1)
    taken = taken_days() | set(extra_taken)
    slots = []
    for i in range(0, 60):
        day = (after + timedelta(days=i)).date()
        for s in config()["long_slots"]:
            dname, hm = s.split()
            if DAYS[day.weekday()] != dname:
                continue
            h, m = map(int, hm.split(":"))
            t = datetime(day.year, day.month, day.day, h, m, tzinfo=tz())
            if t > after and day not in taken:
                slots.append(t)
        if len(slots) >= n:
            break
    return slots[:n]


def shorts_times(main_time, n):
    """Publish times for n Shorts from pipeline-config's shorts_schedule, counted from the long video's
    day (day 1). Times already past (with --now late in the day) move to the next day."""
    sched = [tuple(x) for x in config()["shorts_schedule"]]
    last_day = sched[-1][0] if sched else 1
    while len(sched) < n:
        last_day += 1
        sched.append((last_day, "12:00"))
    earliest = datetime.now(tz()) + timedelta(minutes=20)
    day1 = main_time.astimezone(tz()).date()
    out = []
    for day, hm in sched[:n]:
        h, mi = map(int, hm.split(":"))
        d = day1 + timedelta(days=day - 1)
        t = datetime(d.year, d.month, d.day, h, mi, tzinfo=tz())
        while t < earliest or (out and t <= out[-1]):
            t += timedelta(days=1)
        out.append(t)
    return out


def approve(name, now=False, at=None, auto=False, log=print):
    d = ROOT / "scripts" / name
    upath = d / "upload.json"
    m = json.loads(upath.read_text())
    ustate = json.loads((d / "upload-state.json").read_text()) if (d / "upload-state.json").exists() else {}
    if not ustate.get("main", {}).get("video_id"):
        raise StageError(f"{name} isn't uploaded yet.")
    stamp = now_iso()
    who = "auto-approved by the pipeline after the fact-check passed" if auto else "approved by you"
    for c in m.get("prechecks", []):
        if not c.get("done"):
            log(f"  ticking precheck ({who}): {c['text']}"[:200])
            c["done"] = True
            c["note"] = (c.get("note", "") + f" {who} {stamp}").strip()
    if now:
        when = None
    elif at:
        when = datetime.fromisoformat(at)
        when = when if when.tzinfo else when.replace(tzinfo=tz())
    else:
        busy = youtube_taken_days(log)
        when = next_slots(1, extra_taken=busy)[0]
    main_time = when or datetime.now(tz()).replace(second=0, microsecond=0)
    m["main"]["publish_at"] = main_time.isoformat()
    for sh, t in zip(m.get("shorts", []), shorts_times(main_time, len(m.get("shorts", [])))):
        sh["publish_at"] = t.isoformat()
        log(f"  Short {sh['id']}: {t.strftime('%a %d %b %H:%M')}")
    upath.write_text(json.dumps(m, indent=2, ensure_ascii=False) + "\n")

    up = [sys.executable, str(TOOLS / "youtube" / "upload.py")]
    def call(*a):
        r = subprocess.run(up + list(a), cwd=ROOT, capture_output=True, text=True)
        for line in (r.stdout + r.stderr).strip().splitlines():
            log("  " + line)
        if r.returncode:
            raise StageError(f"upload.py {a[0]} failed")
    if now:
        call("publish", name, "main")
        shorts = [x["id"] for x in m.get("shorts", [])]
        if shorts:
            call("schedule", name, *shorts)
    else:
        call("schedule", name)
    st = load_state(name) or {}
    st.update(status="published" if now else "scheduled", approved=stamp, approved_by="pipeline" if auto else "you",
              publish_at=None if now else when.isoformat())
    save_state(name, st)
    msg = f"{name}: {'public now' if now else 'scheduled for ' + when.strftime('%a %d %b %H:%M')}"
    log(msg)
    if auto:
        notify(f"{CHANNEL_NAME}: scheduled", msg + f" https://youtu.be/{ustate['main']['video_id']}")
    return when


def cmd_approve(args):
    try:
        approve(args.name, now=args.now, at=args.at)
    except StageError as e:
        sys.exit(str(e))


def main():
    import os
    if os.environ.get("YT_PIPELINE_WRITER") or os.environ.get("DIME_WRITER"):
        sys.exit("pipeline.py can't run inside the writer.")
    import argparse
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = ap.add_subparsers(dest="cmd", required=True)
    p = sub.add_parser("run"); p.add_argument("name", nargs="?"); p.add_argument("--dry-run", action="store_true")
    p.add_argument("--resume-only", action="store_true", help="only finish unfinished videos (the 10:00 catch-up)")
    p = sub.add_parser("audit"); p.add_argument("--force", action="store_true", help="redo this month's audit")
    p = sub.add_parser("retry"); p.add_argument("name"); p.add_argument("--stage")
    p.add_argument("--later", action="store_true", help="reset only; the next scheduled run does the work")
    p = sub.add_parser("queue"); p.add_argument("name"); p.add_argument("--approved", action="store_true")
    p = sub.add_parser("new"); p.add_argument("name"); p.add_argument("topic")
    p = sub.add_parser("unqueue"); p.add_argument("name")
    sub.add_parser("status")
    p = sub.add_parser("approve"); p.add_argument("name")
    g = p.add_mutually_exclusive_group(); g.add_argument("--now", action="store_true"); g.add_argument("--at")
    args = ap.parse_args()
    fn = {"run": cmd_run, "queue": cmd_queue, "new": cmd_new, "unqueue": cmd_unqueue, "status": cmd_status,
          "approve": cmd_approve, "retry": cmd_retry, "audit": cmd_audit}[args.cmd]
    sys.exit(fn(args) or 0)


if __name__ == "__main__":
    main()
