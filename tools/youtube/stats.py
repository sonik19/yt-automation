#!/usr/bin/env python3
"""Collect the channel's numbers for the monthly audit, so the headless auditor never needs the token.

Writes analytics/DATE/:
  channel-stats.json   channel totals; every upload (title, date, length, Short or long, privacy,
                       lifetime views/likes/comments); YouTube Analytics per video for the last 28 days
                       and lifetime (views, watch minutes, average view duration and percentage,
                       subscribers gained), and channel totals per day for the last 90 days
  thumbs-feed.png      the last 10 long videos' thumbnails at feed size (246x138), newest first
  thumbs-full.png      the same at 480x270, for comparison

Usage: python3 tools/youtube/stats.py [--out analytics/2026-12-13]
"""
import io
import json
import re
import sys
import urllib.error
import urllib.parse
import urllib.request
from datetime import date, timedelta
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import upload as up  # noqa: E402

ROOT = up.ROOT
ANALYTICS = "https://youtubeanalytics.googleapis.com/v2/reports"


def duration_s(iso):
    m = re.fullmatch(r"P(?:(\d+)D)?T?(?:(\d+)H)?(?:(\d+)M)?(?:(\d+)S)?", iso or "")
    if not m:
        return 0
    d, h, mi, s = (int(x or 0) for x in m.groups())
    return d * 86400 + h * 3600 + mi * 60 + s


def report(yt, start, end, metrics, dimensions=None, sort=None, max_results=None):
    params = {"ids": "channel==MINE", "startDate": start, "endDate": end, "metrics": metrics}
    if dimensions:
        params["dimensions"] = dimensions
    if sort:
        params["sort"] = sort
    if max_results:
        params["maxResults"] = str(max_results)
    try:
        _, _, body = yt.raw("GET", ANALYTICS + "?" + urllib.parse.urlencode(params))
    except urllib.error.HTTPError as e:
        return {"error": up.api_error(e)}
    out = json.loads(body)
    cols = [c["name"] for c in out.get("columnHeaders", [])]
    return [dict(zip(cols, row)) for row in out.get("rows", [])]


def sheet(urls, size, path):
    from PIL import Image
    w, h = size
    pad = 8
    cols = 5
    rows = (len(urls) + cols - 1) // cols
    img = Image.new("RGB", (cols * (w + pad) + pad, rows * (h + pad) + pad), (24, 24, 24))
    for i, url in enumerate(urls):
        try:
            data = urllib.request.urlopen(urllib.request.Request(url, headers={"User-Agent": up.USER_AGENT}),
                                          timeout=30).read()
            th = Image.open(io.BytesIO(data)).convert("RGB")
        except Exception:
            continue
        th = th.resize((w, int(th.height * w / th.width)))
        top = max(0, (th.height - h) // 2)
        th = th.crop((0, top, w, top + h))
        img.paste(th, (pad + (i % cols) * (w + pad), pad + (i // cols) * (h + pad)))
    img.save(path)


def list_uploads(yt, limit=200, parts="snippet,statistics,contentDetails"):
    """The signed-in channel and its newest uploads (up to `limit`), newest first: title, publish time,
    length, long or Short, privacy, scheduled time, views, likes, comments, thumbnail URL."""
    ch = yt.call("GET", "/channels", {"part": parts, "mine": "true"})["items"][0]
    uploads_pl = ch["contentDetails"]["relatedPlaylists"]["uploads"]
    ids, token = [], None
    while len(ids) < limit:
        params = {"part": "contentDetails", "playlistId": uploads_pl, "maxResults": "50"}
        if token:
            params["pageToken"] = token
        page = yt.call("GET", "/playlistItems", params)
        ids += [it["contentDetails"]["videoId"] for it in page.get("items", [])]
        token = page.get("nextPageToken")
        if not token:
            break
    videos = []
    for i in range(0, len(ids), 50):
        res = yt.call("GET", "/videos", {"part": "snippet,contentDetails,statistics,status",
                                         "id": ",".join(ids[i:i + 50])})
        for v in res.get("items", []):
            secs = duration_s(v["contentDetails"].get("duration"))
            st = v["statistics"]
            videos.append({
                "id": v["id"], "title": v["snippet"]["title"], "published": v["snippet"]["publishedAt"],
                "seconds": secs, "kind": "short" if secs <= 180 else "long",
                "privacy": v["status"]["privacyStatus"], "publish_at": v["status"].get("publishAt"),
                "views": int(st.get("viewCount", 0)), "likes": int(st.get("likeCount", 0)),
                "comments": int(st.get("commentCount", 0)),
                "thumbnail": (v["snippet"].get("thumbnails", {}).get("high") or {}).get("url"),
            })
    videos.sort(key=lambda v: v["published"], reverse=True)
    return ch, videos


def main():
    out = Path(sys.argv[sys.argv.index("--out") + 1]) if "--out" in sys.argv else \
        ROOT / "analytics" / date.today().isoformat()
    out = out if out.is_absolute() else ROOT / out
    out.mkdir(parents=True, exist_ok=True)
    yt = up.YouTube()
    ch, videos = list_uploads(yt)

    today = date.today()
    end = (today - timedelta(days=1)).isoformat()
    m = "views,estimatedMinutesWatched,averageViewDuration,averageViewPercentage,subscribersGained"
    per_video_28 = report(yt, (today - timedelta(days=28)).isoformat(), end, m, "video", "-views", 200)
    per_video_life = report(yt, ch["snippet"]["publishedAt"][:10], end, m, "video", "-views", 200)
    daily = report(yt, (today - timedelta(days=90)).isoformat(), end,
                   "views,estimatedMinutesWatched,subscribersGained,subscribersLost", "day", "day")

    data = {
        "collected": today.isoformat(),
        "channel": {"title": ch["snippet"]["title"], **{k: int(v) for k, v in ch["statistics"].items()
                                                        if str(v).isdigit()}},
        "videos": videos,
        "analytics_28d_by_video": per_video_28,
        "analytics_lifetime_by_video": per_video_life,
        "analytics_daily_90d": daily,
        "notes": "Analytics run about 2 days behind. Impressions and click-through rate aren't in the API; "
                 "they're only in a Studio export.",
    }
    (out / "channel-stats.json").write_text(json.dumps(data, indent=2, ensure_ascii=False) + "\n")

    longs = [v["thumbnail"] for v in videos if v["kind"] == "long" and v["privacy"] == "public"
             and v["thumbnail"]][:10]
    if longs:
        sheet(longs, (246, 138), out / "thumbs-feed.png")
        sheet(longs, (480, 270), out / "thumbs-full.png")
    print(f"{len(videos)} uploads, {sum(v['kind'] == 'long' for v in videos)} long; "
          f"wrote {out.relative_to(ROOT)}/channel-stats.json"
          + (" and thumbnail sheets" if longs else ""))
    for name, r in (("28-day", per_video_28), ("lifetime", per_video_life), ("daily", daily)):
        if isinstance(r, dict):
            print(f"  analytics {name}: {r['error']}")


if __name__ == "__main__":
    main()
