#!/usr/bin/env python3
"""Monthly disk cleanup: keep the yt-videos folder at or under a size limit (100 GB by default).

If the folder is at or under the limit, nothing is touched. Over it, material of PUBLISHED videos is
deleted, oldest video first, until the folder is back under the limit:
  1. the build cache, build/NAME/ (shots, beats, media, voice takes: the biggest and least needed),
     oldest video first, for every published video, before any finished file is touched;
  2. then the finished media, oldest video first: videos/NAME.mp4, its Shorts videos/shorts/NAME-*.mp4,
     and its thumbnail images videos/thumbnails/NAME*.jpg/.png.
Never deleted: scripts/, research/, analytics/, brandkit/, music/, tools/, .env and tokens, any text
file (descriptions, captions, chapters, credits, thumbnail .html), and every file of a video that isn't
published yet, or was published less than `min_age_days` ago (so a fresh video can still be fixed).

"Published" means: pipeline.json status "published", or "scheduled" with every publish time (main and
Shorts) in the past; or, for videos made before the pipeline (no pipeline.json), a number at or
below `published_by_hand_up_to` in pipeline-config.json.

Usage: python3 tools/cleanup.py [--dry-run]
Log: logs/cleanup-YYYY-MM-DD.log, plus a running list of everything deleted in logs/cleanup-deleted.md.
"""
import fcntl
import json
import re
import shutil
import socket
import subprocess
import sys
import time
from datetime import datetime, timedelta, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
CONFIG = ROOT / "pipeline-config.json"
LOCK = ROOT / ".pipeline.lock"
LOGS = ROOT / "logs"
DEFAULTS = {"max_gb": 100, "min_free_gb": 5, "min_age_days": 7, "published_by_hand_up_to": 0, "lock_wait_minutes": 360}
GB = 1024 ** 3
MEDIA = (".mp4", ".mov", ".m4a", ".mp3", ".wav", ".jpg", ".jpeg", ".png", ".webm")


def config():
    cfg = json.loads(CONFIG.read_text()) if CONFIG.exists() else {}
    return {**DEFAULTS, **cfg.get("cleanup", {})}


def size_of(path):
    """Bytes on disk, as du counts them (what the 100 GB limit means)."""
    out = subprocess.run(["du", "-sk", str(path)], capture_output=True, text=True).stdout.split()
    return int(out[0]) * 1024 if out else 0


def parse_time(s):
    return datetime.fromisoformat(s.replace("Z", "+00:00"))


def published_at(name, cfg):
    """When the video (with all its Shorts) was fully public, or None if it isn't yet."""
    st_file = ROOT / "scripts" / name / "pipeline.json"
    if not st_file.exists():
        num = int(name[:2])
        if num <= cfg["published_by_hand_up_to"]:
            mp4 = ROOT / "videos" / f"{name}.mp4"
            return datetime.fromtimestamp(mp4.stat().st_mtime, timezone.utc) if mp4.exists() else datetime.min.replace(tzinfo=timezone.utc)
        return None
    st = json.loads(st_file.read_text())
    if st.get("status") == "published" and st.get("published_by"):
        return parse_time(st.get("approved") or "2000-01-01T00:00:00Z")
    if st.get("status") not in ("published", "scheduled"):
        return None
    up = ROOT / "scripts" / name / "upload.json"
    if not up.exists():
        return None
    m = json.loads(up.read_text())
    times = [m["main"].get("publish_at")] + [s.get("publish_at") for s in m.get("shorts", [])]
    if st.get("status") == "published" and not m["main"].get("publish_at"):
        times[0] = st.get("approved")
    if not all(times):
        return None
    last = max(parse_time(t) if "T" in t else datetime.fromisoformat(t) for t in times)
    last = last if last.tzinfo else last.replace(tzinfo=timezone.utc)
    return last if last <= datetime.now(timezone.utc) else None


def videos():
    names = set()
    for d in ("scripts", "build"):
        for p in (ROOT / d).iterdir():
            if p.is_dir() and re.match(r"\d\d-", p.name):
                names.add(p.name)
    return sorted(names)


def finished_media(name):
    files = [ROOT / "videos" / f"{name}.mp4"]
    files += sorted((ROOT / "videos" / "shorts").glob(f"{name}-*.mp4"))
    files += [f for f in sorted((ROOT / "videos" / "thumbnails").glob(f"{name}*")) if f.suffix.lower() in MEDIA]
    return [f for f in files if f.exists()]


class Log:
    def __init__(self):
        LOGS.mkdir(exist_ok=True)
        self.path = LOGS / f"cleanup-{datetime.now():%Y-%m-%d}.log"

    def __call__(self, msg):
        line = f"{datetime.now():%H:%M:%S} {msg}"
        print(line, flush=True)
        with self.path.open("a") as f:
            f.write(line + "\n")


def notify(msg):
    sys.path.insert(0, str(ROOT / "tools"))
    from check_setup import notify as send_notification
    from channel import NAME
    send_notification(f"{NAME}: disk cleanup", msg)


def main():
    dry = "--dry-run" in sys.argv
    cfg = config()
    log = Log()
    run_on = (json.loads(CONFIG.read_text()) if CONFIG.exists() else {}).get("run_on")
    if run_on and run_on != socket.gethostname():
        log(f"run_on is {run_on!r} in pipeline-config.json and this machine is {socket.gethostname()!r}: nothing done.")
        return 0
    limit = cfg["max_gb"] * GB
    min_free = cfg["min_free_gb"] * GB
    held = "--held-lock" in sys.argv  # called by the pipeline, which already holds the lock

    total = size_of(ROOT)
    free = shutil.disk_usage(ROOT).free
    log(f"{ROOT.name} is {total / GB:.1f} GB (limit {cfg['max_gb']} GB); {free / GB:.1f} GB free on the disk "
        f"(keeping {cfg['min_free_gb']} GB free)")
    if total <= limit and free >= min_free:
        log("Under the limit: nothing touched.")
        return 0

    # don't delete under a running pipeline (it may be rendering from build/)
    lock = LOCK.open("w")
    waited = 0
    while not dry and not held:
        try:
            fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
            break
        except BlockingIOError:
            if waited >= cfg["lock_wait_minutes"]:
                log("The pipeline has been running too long; cleanup skipped this month.")
                notify("Skipped: the pipeline was busy all day.")
                return 1
            if waited == 0:
                log("The pipeline is running; waiting for it to finish.")
            time.sleep(600)
            waited += 10

    cutoff = datetime.now(timezone.utc) - timedelta(days=cfg["min_age_days"])
    eligible = []
    for name in videos():
        when = published_at(name, cfg)
        if when and when <= cutoff:
            eligible.append(name)
        else:
            log(f"  keep {name}: " + ("not published yet" if not when else f"published only {when:%Y-%m-%d}"))

    # deletion plan: every build cache (oldest first), then finished media (oldest first)
    plan = [(name, "build cache", [ROOT / "build" / name]) for name in eligible if (ROOT / "build" / name).exists()]
    plan += [(name, "finished media", finished_media(name)) for name in eligible if finished_media(name)]

    freed, deleted = 0, []
    for name, kind, paths in plan:
        if total - freed <= limit and free + freed >= min_free:
            break
        size = sum(size_of(p) for p in paths)
        log(f"  {'would delete' if dry else 'delete'} {name} {kind}: {size / GB:.2f} GB "
            f"({', '.join(p.relative_to(ROOT).as_posix() for p in paths)[:300]})")
        if not dry:
            for p in paths:
                shutil.rmtree(p) if p.is_dir() else p.unlink()
            deleted.append((name, kind, size, paths))
        freed += size

    after = total - freed
    if after > limit or free + freed < min_free:
        log(f"Still {after / GB:.1f} GB ({(free + freed) / GB:.1f} GB free) after deleting everything allowed: "
            f"the rest is unpublished, recent, or never deleted (scripts, research…).")
    log(f"{'Would free' if dry else 'Freed'} {freed / GB:.1f} GB; folder {'would be' if dry else 'is'} about {after / GB:.1f} GB.")
    if deleted:
        with (LOGS / "cleanup-deleted.md").open("a") as f:
            for name, kind, size, paths in deleted:
                f.write(f"- {datetime.now():%Y-%m-%d} {name} {kind} ({size / GB:.2f} GB): "
                        + ", ".join(p.relative_to(ROOT).as_posix() for p in paths) + "\n")
        notify(f"Freed {freed / GB:.1f} GB (oldest published videos); folder now about {after / GB:.0f} GB.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
