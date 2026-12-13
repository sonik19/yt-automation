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

Safety: a lock file stops two runs overlapping; PIPELINE_PAUSED in the project folder stops runs
and uploads; the ElevenLabs balance is checked before any voice request; a video that fails
three runs in a row is parked as "stuck" until you re-queue it.
Logs: logs/pipeline-YYYY-MM-DD.log. Per-video state: scripts/NAME/pipeline.json.
"""
import fcntl
import json
import re
import subprocess
import sys
import urllib.error
from datetime import datetime, timedelta, timezone
from pathlib import Path
from zoneinfo import ZoneInfo

TOOLS = Path(__file__).resolve().parent
sys.path.insert(0, str(TOOLS))
sys.path.insert(0, str(TOOLS / "video"))
sys.path.insert(0, str(TOOLS / "youtube"))
from check_setup import ENV_FILE, ROOT, explain, load_env, request  # noqa: E402

CONFIG = ROOT / "pipeline-config.json"
LOCK = ROOT / ".pipeline.lock"
PAUSE = ROOT / "PIPELINE_PAUSED"
LOGS = ROOT / "logs"
MAX_ATTEMPTS = 3
DEFAULT_CONFIG = {
    "timezone": "Europe/Zurich",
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
    "auto_topics": True,        # queue empty: a headless scout picks the next topic and writes its outline
    "auto_approve": True,       # schedule into the next slot without asking, after the independent fact-check passes
    "verify": {"max_budget_usd": 15, "max_revisions": 2},
    "scout": {"max_budget_usd": 15},
}
DAYS = ["Mon", "Tue", "Wed", "Thu", "Fri", "Sat", "Sun"]


def config():
    if not CONFIG.exists():
        CONFIG.write_text(json.dumps(DEFAULT_CONFIG, indent=2) + "\n")
    cfg = {**DEFAULT_CONFIG, **json.loads(CONFIG.read_text())}
    for k in ("writer", "verify", "scout"):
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
    esc = lambda s: s.replace("\\", "\\\\").replace('"', '\\"')  # noqa: E731
    subprocess.run(["osascript", "-e", f'display notification "{esc(message)}" with title "{esc(title)}"'],
                   capture_output=True)


# ---------------------------------------------------------------- stages

def run_tool(log, args):
    cmd = [sys.executable, "-u", *map(str, args)]
    log("  $ " + " ".join(Path(a).name if i == 1 else str(a) for i, a in enumerate(cmd[1:], 1)))
    with log.path.open("a") as f:
        proc = subprocess.run(cmd, cwd=ROOT, stdout=f, stderr=subprocess.STDOUT)
    if proc.returncode != 0:
        raise StageError(f"{Path(args[0]).name} exited with {proc.returncode} (see {log.path.relative_to(ROOT)})")


class StageError(Exception):
    pass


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
    # chapters.py). upload.py and pipeline.py refuse to run under DIME_WRITER=1, which the writer gets.
    "Bash(python3:*)", "Bash(cd:*)", "Bash(tools/screenshot.sh:*)", "Bash(ls:*)", "Bash(ffprobe:*)",
    "Bash(ffmpeg:*)", "Bash(cat:*)", "Bash(head:*)", "Bash(grep:*)", "Bash(wc:*)", "Bash(mkdir:*)",
]
WRITER_DENIED = ["Bash(python3 tools/youtube:*)", "Bash(python3 tools/pipeline.py:*)", "Bash(rm:*)",
                 "Bash(curl:*)", "Bash(launchctl:*)"]


class Pause(Exception):
    """Stop the run without counting a failure (waiting on the creator)."""


def claude_bin():
    import shutil
    return shutil.which("claude") or str(Path.home() / ".local/bin/claude")


class Hold(Exception):
    """The video can't go out without a human (the fact-check kept failing). Parked as "held"."""


def run_agent(name, brief, log, label, budget, done, record):
    """Run headless Claude with tools/writer/<brief> for video NAME. Returns its final text.
    Raises StageError unless the final text contains `done`."""
    w = config()["writer"]
    d = ROOT / "scripts" / name
    prompt = (TOOLS / "writer" / brief).read_text().replace("{NAME}", name)
    cmd = [claude_bin(), "-p", prompt, "--output-format", "json", "--permission-mode", "acceptEdits",
           "--max-budget-usd", str(budget),
           "--allowedTools", *WRITER_ALLOWED, "--disallowedTools", *WRITER_DENIED,
           "--add-dir", str(Path.home() / ".claude" / "skills"), str(Path.home() / ".claude" / "youtube")]
    if w.get("model"):
        cmd += ["--model", w["model"]]
    import os
    env = dict(os.environ, DIME_WRITER="1")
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
        raise StageError(f"{label} returned no JSON (exit {proc.returncode}): {(proc.stderr or proc.stdout)[-300:]}")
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
        raise StageError(f"{label} didn't finish: {last[:200]}")
    return result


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
        run_agent(name, "brief.md", log, "writer", w["max_budget_usd"], "WRITER DONE", True)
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
        notify("The Dime Story: script ready", f"{name}: read script.md and writer-report.md, then queue --approved.")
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


def stage_verify(name, log):
    d = ROOT / "scripts" / name
    st = load_state(name)
    if st.get("verified_by_hand"):
        log(f"  fact-checked by hand ({st['verified_by_hand']}), skipped")
        return
    if st.get("verified") == content_hash(name):
        log("  fact-check already passed for this version")
        return
    v = config()["verify"]
    for round_ in range(v["max_revisions"] + 1):
        run_agent(name, "verify.md", log, "fact-check", v["max_budget_usd"], "VERIFY", True)
        try:
            report = json.loads((d / "verify-report.json").read_text())
        except (OSError, json.JSONDecodeError) as e:
            raise StageError(f"fact-check wrote no readable verify-report.json ({e})")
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
        run_agent(name, "revise.md", log, "revise", config()["writer"]["max_budget_usd"], "REVISE DONE", True)
    raise Hold(f"fact-check still failing after {v['max_revisions']} revisions (see verify-report.md)")


def stage_preflight(name, log):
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
            raise StageError(f"could not read the ElevenLabs balance: {explain(e)}")
        margin = config()["min_elevenlabs_left"]
        log(f"  voice: {need:,} characters to generate, {left:,} left (keeping {margin:,} in reserve)")
        if left - need < margin:
            raise StageError(f"ElevenLabs balance too low: {left:,} left, {need:,} needed + {margin:,} reserve")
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
        run_tool(log, [bv])  # times cuts to the voice alignment, so it runs after voice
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


def stage_render(name, log):
    run_tool(log, [TOOLS / "video" / "render.py", name])


def stage_shorts(name, log):
    if (ROOT / "scripts" / name / "shorts.json").exists():
        run_tool(log, [TOOLS / "video" / "shorts.py", name])
    else:
        log("  no shorts.json, skipped")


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


def stage_qc(name, log):
    run_tool(log, [TOOLS / "video" / "qc.py", name])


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


STAGES = [("write", stage_write), ("verify", stage_verify), ("preflight", stage_preflight), ("voice", stage_voice), ("visuals", stage_visuals),
          ("render", stage_render), ("shorts", stage_shorts), ("package", stage_package),
          ("qc", stage_qc), ("upload", stage_upload), ("schedule", stage_schedule)]


# ---------------------------------------------------------------- commands

def pick(name=None):
    if name:
        st = load_state(name)
        if not st:
            sys.exit(f"{name} isn't queued (run `pipeline.py queue {name}` first).")
        return name, st
    for n, st in all_videos():
        if st["status"] in ("queued", "failed"):
            return n, st
    return None, None


def next_number():
    nums = [int(p.name[:2]) for p in (ROOT / "scripts").iterdir() if re.match(r"\d\d-", p.name)]
    return max(nums, default=0) + 1


def scout(log):
    """Queue empty: let headless Claude pick the next topic and write its outline. Returns the new NAME."""
    tmp = f"{next_number():02d}-scout"
    d = ROOT / "scripts" / tmp
    d.mkdir(exist_ok=True)
    result = run_agent(tmp, "scout.md", log, "scout", config()["scout"]["max_budget_usd"], "SCOUT DONE", True)
    m = re.search(r"SCOUT DONE:\s*([a-z0-9-]+)", result)
    slug = m.group(1).strip("-") if m else "next"
    if not (d / "outline.md").exists():
        raise StageError("scout said done but wrote no outline.md")
    name = f"{tmp[:2]}-{slug}"[:60]
    d.rename(ROOT / "scripts" / name)
    save_state(name, {"status": "queued", "queued": now_iso(), "attempts": 0, "error": None, "scouted": now_iso()})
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


def cmd_run(args):
    log = Log()
    if PAUSE.exists():
        log("PIPELINE_PAUSED exists: nothing run.")
        return 0
    lock = LOCK.open("w")
    try:
        fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
    except BlockingIOError:
        log("Another run holds the lock: nothing run.")
        return 0
    if config()["auto_approve"] and not args.dry_run:
        schedule_waiting(log)
    name, st = pick(args.name)
    if not name:
        if not config()["auto_topics"]:
            log("Queue empty: nothing to make today.")
            return 0
        if args.dry_run:
            log("Queue empty: would run the scout for video " + f"{next_number():02d}")
            return 0
        log("Queue empty: running the scout")
        try:
            name = scout(log)
        except StageError as e:
            log(f"FAILED at scout: {e}")
            notify("The Dime Story: scout failed", str(e)[:220])
            return 1
        st = load_state(name)
    if args.dry_run:
        log(f"Would run {name} (status {st['status']}): " + " -> ".join(s for s, _ in STAGES))
        d = ROOT / "scripts" / name
        missing = [f for f in WRITER_FILES if not (d / f).exists()]
        log("  write: " + ("would run the writer for " + ", ".join(missing) if missing else "already written"))
        log("  verify: " + ("passed for this version" if st.get("verified") == content_hash(name)
                            or st.get("verified_by_hand") else "would run the fact-check"))
        return 0

    log(f"=== {name}: run {st.get('attempts', 0) + 1}")
    st.update(status="running", started=now_iso(), error=None)
    save_state(name, st)
    for stage, fn in STAGES:
        st = load_state(name)
        st["stage"] = stage
        save_state(name, st)
        log(f"[{stage}]")
        try:
            fn(name, log)
        except Pause as e:
            log(f"PAUSED after {stage}: {e}")
            return 0
        except Hold as e:
            st = load_state(name)
            st.update(status="held", error=f"{stage}: {e}")
            save_state(name, st)
            log(f"HELD at {stage}: {e}")
            notify("The Dime Story: video held", f"{name}: {e}"[:220])
            return 1
        except StageError as e:
            st = load_state(name)
            st["attempts"] = st.get("attempts", 0) + 1
            st["status"] = "stuck" if st["attempts"] >= MAX_ATTEMPTS else "failed"
            st["error"] = f"{stage}: {e}"
            save_state(name, st)
            log(f"FAILED at {stage}: {e}")
            notify("The Dime Story: run failed", f"{name} stopped at {stage}. {e}"[:220])
            return 1
    st = load_state(name)
    if st.get("status") not in ("scheduled", "published"):
        st["status"] = "awaiting_approval"
    st.update(stage=None, attempts=0, finished=now_iso())
    save_state(name, st)
    log(f"=== {name}: done ({st['status']})")
    return 0


def cmd_queue(args):
    d = ROOT / "scripts" / args.name
    if not any((d / f).exists() for f in ("outline.md", "topic.md", "script.md")):
        sys.exit(f"scripts/{args.name}/ needs an outline.md, topic.md or script.md first "
                 f"(`pipeline.py new {args.name} \"topic\"` makes a topic.md).")
    st = load_state(args.name) or {}
    st.update(status="queued", queued=now_iso(), attempts=0, error=None)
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
        print(f"{name:40} {st['status']:18} {extra}")
    print(f"\nPaused: {'yes' if PAUSE.exists() else 'no'}.  Next slots: "
          + ", ".join(t.strftime('%a %d %b %H:%M') for t in next_slots(3)))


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


def tz():
    return ZoneInfo(config()["timezone"])


def next_slots(n, after=None):
    after = after or datetime.now(tz()) + timedelta(hours=1)
    taken = taken_days()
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
        when = next_slots(1)[0]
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
        notify("The Dime Story: scheduled", msg + f" https://youtu.be/{ustate['main']['video_id']}")
    return when


def cmd_approve(args):
    try:
        approve(args.name, now=args.now, at=args.at)
    except StageError as e:
        sys.exit(str(e))


def main():
    import os
    if os.environ.get("DIME_WRITER"):
        sys.exit("pipeline.py can't run inside the writer.")
    import argparse
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = ap.add_subparsers(dest="cmd", required=True)
    p = sub.add_parser("run"); p.add_argument("name", nargs="?"); p.add_argument("--dry-run", action="store_true")
    p = sub.add_parser("queue"); p.add_argument("name"); p.add_argument("--approved", action="store_true")
    p = sub.add_parser("new"); p.add_argument("name"); p.add_argument("topic")
    p = sub.add_parser("unqueue"); p.add_argument("name")
    sub.add_parser("status")
    p = sub.add_parser("approve"); p.add_argument("name")
    g = p.add_mutually_exclusive_group(); g.add_argument("--now", action="store_true"); g.add_argument("--at")
    args = ap.parse_args()
    fn = {"run": cmd_run, "queue": cmd_queue, "new": cmd_new, "unqueue": cmd_unqueue, "status": cmd_status,
          "approve": cmd_approve}[args.cmd]
    sys.exit(fn(args) or 0)


if __name__ == "__main__":
    main()
