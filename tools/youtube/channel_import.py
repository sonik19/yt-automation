#!/usr/bin/env python3
"""Read an existing YouTube channel, so setup can start from what the channel already is.

Needs the YouTube sign-in (`upload.py auth`). Read-only: changes nothing on YouTube. Uses about 10 units
of the daily API quota (of 10,000).

Writes channel/import/:
  channel.json       title, handle, description, keywords, country, created, subscriber/view/video counts
  uploads.json       the newest uploads (up to 500): title, publish time, length, long/Short, privacy,
                     scheduled time, views
  profile.jpg        the profile picture (a starting point for brandkit/logo.png)
  banner.jpg         the channel banner, if it has one
  palette.json       the main colors of the profile picture, banner and recent thumbnails
  summary.md         what setup proposes from all that: name, handle, niche, schedule, length, colors
and channel/existing-videos.md, the channel's own videos for the scout and writer (never repeat a topic).

Usage: python3 tools/youtube/channel_import.py [--limit 500]
"""
import io
import json
import statistics
import sys
import urllib.request
from collections import Counter
from datetime import datetime, timedelta, timezone
from pathlib import Path
from zoneinfo import ZoneInfo

sys.path.insert(0, str(Path(__file__).resolve().parent))
import stats  # noqa: E402
import upload as up  # noqa: E402

ROOT = up.ROOT
OUT = ROOT / "channel" / "import"
DAYS = ["Mon", "Tue", "Wed", "Thu", "Fri", "Sat", "Sun"]


def fetch(url):
    req = urllib.request.Request(url, headers={"User-Agent": up.USER_AGENT})
    return urllib.request.urlopen(req, timeout=30).read()


def palette(images, n=6):
    """The n most common colors over the images (after reducing each to 12 colors), as hex."""
    from PIL import Image
    counts = Counter()
    for data in images:
        img = Image.open(io.BytesIO(data)).convert("RGB").resize((160, 90))
        q = img.quantize(colors=12, method=Image.Quantize.MEDIANCUT).convert("RGB")
        counts.update(q.get_flattened_data() if hasattr(q, "get_flattened_data") else q.getdata())
    out = []
    for (r, g, b), _ in counts.most_common(40):
        if all(abs(r - r2) + abs(g - g2) + abs(b - b2) > 60 for r2, g2, b2 in out):
            out.append((r, g, b))
        if len(out) == n:
            break
    return [f"#{r:02X}{g:02X}{b:02X}" for r, g, b in out]


def schedule_guess(videos, tz):
    """Weekly rhythm of the long videos over the last 120 days, in the channel's time zone."""
    now = datetime.now(timezone.utc)
    recent = [v for v in videos if v["kind"] == "long" and v["privacy"] == "public"
              and now - datetime.fromisoformat(v["published"].replace("Z", "+00:00")) < timedelta(days=120)]
    if not recent:
        return None
    local = [datetime.fromisoformat(v["published"].replace("Z", "+00:00")).astimezone(tz) for v in recent]
    days = Counter(DAYS[t.weekday()] for t in local)
    hours = Counter(t.hour for t in local)
    weeks = max(1.0, (now - min(datetime.fromisoformat(v["published"].replace("Z", "+00:00"))
                                for v in recent)).days / 7)
    shorts = [v for v in videos if v["kind"] == "short" and v["privacy"] == "public"
              and now - datetime.fromisoformat(v["published"].replace("Z", "+00:00")) < timedelta(days=120)]
    return {"long_per_week": round(len(recent) / weeks, 1), "shorts_per_week": round(len(shorts) / weeks, 1),
            "days": [f"{d} ({c})" for d, c in days.most_common()], "usual_hour": hours.most_common(1)[0][0],
            "long_minutes_median": round(statistics.median(v["seconds"] for v in recent) / 60, 1)}


def main():
    limit = int(sys.argv[sys.argv.index("--limit") + 1]) if "--limit" in sys.argv else 500
    cfg_file = ROOT / "pipeline-config.json"
    tz = ZoneInfo(json.loads(cfg_file.read_text()).get("timezone", "UTC") if cfg_file.exists() else "UTC")
    OUT.mkdir(parents=True, exist_ok=True)
    yt = up.YouTube()
    ch, videos = stats.list_uploads(yt, limit, parts="snippet,statistics,contentDetails,brandingSettings")
    sn, br = ch["snippet"], ch.get("brandingSettings", {})
    info = {"id": ch["id"], "title": sn["title"], "handle": sn.get("customUrl"), "description": sn.get("description", ""),
            "keywords": br.get("channel", {}).get("keywords", ""), "country": sn.get("country"),
            "created": sn["publishedAt"], **{k: int(v) for k, v in ch.get("statistics", {}).items() if str(v).isdigit()}}
    (OUT / "channel.json").write_text(json.dumps(info, indent=2, ensure_ascii=False) + "\n")
    (OUT / "uploads.json").write_text(json.dumps(videos, indent=2, ensure_ascii=False) + "\n")

    images = []
    thumbs = sn.get("thumbnails", {})
    pic = (thumbs.get("high") or thumbs.get("medium") or thumbs.get("default") or {}).get("url")
    if pic:
        data = fetch(pic.replace("=s88-", "=s800-").replace("=s240-", "=s800-"))
        (OUT / "profile.jpg").write_bytes(data)
        images.append(data)
    banner = br.get("image", {}).get("bannerExternalUrl")
    if banner:
        try:
            data = fetch(banner + "=w2560")
            (OUT / "banner.jpg").write_bytes(data)
            images.append(data)
        except Exception:  # noqa: BLE001
            pass
    for v in [v for v in videos if v["kind"] == "long" and v.get("thumbnail")][:6]:
        try:
            images.append(fetch(v["thumbnail"]))
        except Exception:  # noqa: BLE001
            pass
    colors = palette(images) if images else []
    (OUT / "palette.json").write_text(json.dumps(colors) + "\n")

    sched = schedule_guess(videos, tz)
    now = datetime.now(timezone.utc)
    scheduled = [v for v in videos if v.get("publish_at")
                 and datetime.fromisoformat(v["publish_at"].replace("Z", "+00:00")) > now]
    top = sorted((v for v in videos if v["kind"] == "long" and v["privacy"] == "public"),
                 key=lambda v: v["views"], reverse=True)[:5]

    lines = [f"# Existing videos: {info['title']}", "",
             f"Imported {now:%Y-%m-%d} by tools/youtube/channel_import.py. The scout and writer read this list: "
             "never repeat one of these topics, and don't make a near-repeat.", ""]
    for v in videos:
        if v["privacy"] == "public" or v.get("publish_at"):
            lines.append(f"- {v['published'][:10]} · {v['kind']} · {v['seconds'] // 60}:{v['seconds'] % 60:02d} · "
                         f"{v['views']:,} views · {v['title']}")
    (ROOT / "channel" / "existing-videos.md").write_text("\n".join(lines) + "\n")

    s = [f"# Channel import: {info['title']}", "",
         f"- Handle: {info['handle']}  ·  created {info['created'][:10]}  ·  country {info['country'] or '?'}",
         f"- {info.get('subscriberCount', '?')} subscribers, {info.get('videoCount', '?')} videos, "
         f"{info.get('viewCount', '?')} views",
         f"- Keywords: {info['keywords'] or '(none)'}", "", "## Description", "", info["description"] or "(none)", ""]
    if sched:
        s += ["## Rhythm (public long videos, last 120 days)", "",
              f"- {sched['long_per_week']} long videos and {sched['shorts_per_week']} Shorts a week",
              f"- Days (long videos): {', '.join(sched['days'])}; usual hour {sched['usual_hour']:02d}:00 ({tz.key})",
              f"- Median length {sched['long_minutes_median']} minutes "
              f"(about {round(sched['long_minutes_median'] * 155):,} spoken words)", ""]
    else:
        s += ["## Rhythm", "", "No public long videos in the last 120 days.", ""]
    if scheduled:
        s += ["## Already scheduled on YouTube", "",
              "The pipeline never schedules a long video onto a day that already has one (`respect_youtube_schedule`).", ""]
        s += [f"- {v['publish_at']} · {v['kind']} · {v['title']}" for v in scheduled] + [""]
    s += ["## Most viewed long videos", ""] + [f"- {v['views']:,} · {v['title']}" for v in top] + [""]
    s += ["## Colors (profile picture, banner, recent thumbnails)", "", " ".join(colors) or "(none)", "",
          "Files: channel/import/profile.jpg" + (", banner.jpg" if banner else "") + "; the full upload list is "
          "channel/existing-videos.md."]
    (OUT / "summary.md").write_text("\n".join(s) + "\n")
    print("\n".join(s))


if __name__ == "__main__":
    main()
