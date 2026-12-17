#!/usr/bin/env python3
"""Public YouTube data for the scout and writer: search results and channels' recent uploads.

It reads YouTube's public pages first (no key, no quota). Servers in data centres are sometimes shown a
bot check instead of results; then, if `.env` has YOUTUBE_API_KEY, it asks the YouTube Data API instead
(search: 100 units per query; a channel: about 3 units). Put that key in a Google Cloud project of its
own, so research never uses up the upload quota of the project that uploads the videos.

  python3 tools/research/youtube.py search OUT.json "query one" "query two" ...
  python3 tools/research/youtube.py channels CHANNELS.json OUT.json   # [{"channel": "Name", "url": "https://www.youtube.com/@handle"}]

Output rows: title, views, age (as YouTube shows it, or computed from the date), published (API only),
channel, duration (seconds), url. `channels` writes the flat list `yt-viral`'s swipe.py takes.
Never prints request URLs (the API key travels in them).
"""
import json
import re
import sys
import time
import urllib.error
import urllib.parse
import urllib.request
from datetime import datetime, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "tools"))
from check_setup import load_env  # noqa: E402

UA = "Mozilla/5.0 (X11; Linux x86_64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/124 Safari/537.36"
API = "https://www.googleapis.com/youtube/v3"


class Blocked(Exception):
    """YouTube answered with a bot check, a consent page or a rate limit instead of results."""


# ---------------------------------------------------------------- public pages

def fetch(url):
    req = urllib.request.Request(url, headers={"User-Agent": UA, "Cookie": "SOCS=CAI",
                                               "Accept-Language": "en-US,en;q=0.9"})
    try:
        with urllib.request.urlopen(req, timeout=30) as r:
            final, html = r.geturl(), r.read().decode("utf-8", "replace")
    except urllib.error.HTTPError as e:
        if e.code in (403, 429):
            raise Blocked(f"HTTP {e.code}")
        raise
    if "google.com/sorry" in final or "consent." in final:
        raise Blocked("redirected to a bot check or consent page")
    return html


def initial_data(html):
    for pat in (r"var ytInitialData\s*=\s*(\{.*?\});</script>", r"ytInitialData\"\]\s*=\s*(\{.*?\});",
                r"ytInitialData\s*=\s*(\{.*?\});"):
        m = re.search(pat, html)
        if m:
            return json.loads(m.group(1))
    if "unusual traffic" in html or "not a robot" in html or "Sign in to confirm" in html:
        raise Blocked("bot check page")
    raise Blocked("no results data in the page")


def views_of(txt):
    m = re.search(r"([\d.]+)\s*([KMB]?)", (txt or "").replace(",", "").replace(" ", " "))
    return int(float(m.group(1)) * {"K": 1e3, "M": 1e6, "B": 1e9, "": 1}[m.group(2)]) if m else 0


def seconds_of(txt):
    s = 0
    for p in (txt or "").split(":"):
        if not p.isdigit():
            return 0
        s = s * 60 + int(p)
    return s


def text(o):
    if not o:
        return ""
    return o.get("simpleText") or "".join(r.get("text", "") for r in o.get("runs", []))


def nodes(n, key, out):
    if isinstance(n, dict):
        if isinstance(n.get(key), dict):
            out.append(n[key])
        for v in n.values():
            nodes(v, key, out)
    elif isinstance(n, list):
        for v in n:
            nodes(v, key, out)
    return out


def from_renderer(vr):
    return {"title": text(vr.get("title")), "views": views_of(text(vr.get("viewCountText"))
                                                              or text(vr.get("shortViewCountText"))),
            "age": text(vr.get("publishedTimeText")), "channel": text(vr.get("ownerText")) or text(vr.get("longBylineText")),
            "duration": seconds_of(text(vr.get("lengthText"))), "url": f"https://youtu.be/{vr['videoId']}"}


def from_lockup(lk, channel=""):
    if lk.get("contentType") not in (None, "LOCKUP_CONTENT_TYPE_VIDEO") or not lk.get("contentId"):
        return None
    md = lk.get("metadata", {}).get("lockupMetadataViewModel", {})
    row = {"title": md.get("title", {}).get("content", ""), "views": 0, "age": "", "channel": channel,
           "duration": 0, "url": f"https://youtu.be/{lk['contentId']}"}
    for r in md.get("metadata", {}).get("contentMetadataViewModel", {}).get("metadataRows", []):
        for part in r.get("metadataParts", []):
            label, txt = part.get("accessibilityLabel", "").lower(), part.get("text", {}).get("content", "")
            if "view" in label:
                row["views"] = views_of(txt)
            elif "ago" in label or re.search(r"(year|month|week|day|hour)", label):
                row["age"] = txt
            elif txt and not row["channel"]:
                row["channel"] = txt
    for b in nodes(lk.get("contentImage", {}), "thumbnailBadgeViewModel", []):
        if re.fullmatch(r"\d+(:\d+)+", b.get("text", "")):
            row["duration"] = seconds_of(b["text"])
            break
    return row if row["title"] else None


def page_search(query, limit):
    data = initial_data(fetch("https://www.youtube.com/results?" + urllib.parse.urlencode(
        {"search_query": query, "hl": "en", "gl": "US"})))
    rows = [from_renderer(v) for v in nodes(data, "videoRenderer", []) if v.get("videoId")]
    rows += [r for r in (from_lockup(v) for v in nodes(data, "lockupViewModel", [])) if r]
    return dedupe(rows)[:limit]


def page_channel(name, url, limit):
    url = url.rstrip("/")
    data = initial_data(fetch(url if url.endswith("/videos") else url + "/videos"))
    return dedupe([r for r in (from_lockup(v, name) for v in nodes(data, "lockupViewModel", [])) if r])[:limit]


def dedupe(rows):
    seen, out = set(), []
    for r in rows:
        if r["url"] not in seen:
            seen.add(r["url"])
            out.append(r)
    return out


# ---------------------------------------------------------------- Data API fallback

def api(path, params, key):
    url = f"{API}/{path}?" + urllib.parse.urlencode({**params, "key": key})
    try:
        with urllib.request.urlopen(urllib.request.Request(url, headers={"User-Agent": UA}), timeout=30) as r:
            return json.load(r)
    except urllib.error.HTTPError as e:
        try:
            reason = json.load(e)["error"]["errors"][0]["reason"]
        except Exception:  # noqa: BLE001
            reason = ""
        sys.exit(f"YouTube Data API: HTTP {e.code} {reason}".strip()
                 + (" (daily quota used up; try tomorrow)" if "quota" in reason.lower() else ""))


def iso_seconds(d):
    m = re.fullmatch(r"P(?:(\d+)D)?T?(?:(\d+)H)?(?:(\d+)M)?(?:(\d+)S)?", d or "")
    return sum(int(x or 0) * k for x, k in zip(m.groups(), (86400, 3600, 60, 1))) if m else 0


def ago(iso):
    days = (datetime.now(timezone.utc) - datetime.fromisoformat(iso.replace("Z", "+00:00"))).days
    for n, unit in ((365, "year"), (30, "month"), (7, "week"), (1, "day")):
        if days >= n:
            return f"{days // n} {unit}{'s' if days // n > 1 else ''} ago"
    return "today"


def api_videos(ids, key, channel=None):
    rows = []
    for i in range(0, len(ids), 50):
        res = api("videos", {"part": "snippet,statistics,contentDetails", "id": ",".join(ids[i:i + 50])}, key)
        for v in res.get("items", []):
            pub = v["snippet"]["publishedAt"]
            rows.append({"title": v["snippet"]["title"], "views": int(v["statistics"].get("viewCount", 0)),
                         "age": ago(pub), "published": pub, "channel": channel or v["snippet"]["channelTitle"],
                         "duration": iso_seconds(v["contentDetails"].get("duration")),
                         "url": f"https://youtu.be/{v['id']}"})
    return rows


def api_search(query, limit, key):
    res = api("search", {"part": "id", "q": query, "type": "video", "maxResults": min(limit, 50),
                         "regionCode": "US", "relevanceLanguage": "en"}, key)
    return api_videos([it["id"]["videoId"] for it in res.get("items", [])], key)


def api_channel(name, url, limit, key):
    m = re.search(r"youtube\.com/(@[^/?#]+|channel/(UC[\w-]+))", url)
    if not m:
        print(f"  !! {name}: can't read a handle or channel id from the url", file=sys.stderr)
        return []
    params = {"id": m.group(2)} if m.group(2) else {"forHandle": urllib.parse.unquote(m.group(1))}
    items = api("channels", {"part": "contentDetails", **params}, key).get("items", [])
    if not items:
        return []
    uploads = items[0]["contentDetails"]["relatedPlaylists"]["uploads"]
    res = api("playlistItems", {"part": "contentDetails", "playlistId": uploads, "maxResults": min(limit, 50)}, key)
    return api_videos([it["contentDetails"]["videoId"] for it in res.get("items", [])], key, name)


# ---------------------------------------------------------------- both

def with_fallback(what, page_fn, api_fn):
    try:
        return page_fn(), "page"
    except Blocked as e:
        key = load_env(ROOT / ".env").get("YOUTUBE_API_KEY")
        if not key:
            sys.exit(f"YouTube blocked the public page for {what} ({e}). Add YOUTUBE_API_KEY to .env (a Google Cloud "
                     "project of its own, YouTube Data API v3 enabled) so research can use the API instead, or "
                     "use web search for this step.")
        return api_fn(key), "api"


def main():
    if len(sys.argv) < 3 or sys.argv[1] not in ("search", "channels"):
        sys.exit(__doc__)
    if sys.argv[1] == "search":
        out, result = Path(sys.argv[2]), {}
        for q in sys.argv[3:]:
            rows, via = with_fallback(f"'{q}'", lambda: page_search(q, 20), lambda k: api_search(q, 20, k))
            result[q] = rows
            print(f"  '{q}': {len(rows)} results ({via})", file=sys.stderr)
            time.sleep(1.5)
    else:
        chans, out, result = json.loads(Path(sys.argv[2]).read_text()), Path(sys.argv[3]), []
        for c in chans:
            rows, via = with_fallback(c["channel"], lambda: page_channel(c["channel"], c["url"], 30),
                                      lambda k: api_channel(c["channel"], c["url"], 30, k))
            result += rows
            print(f"  {c['channel']}: {len(rows)} videos ({via})", file=sys.stderr)
            time.sleep(1.5)
    out.write_text(json.dumps(result, indent=1, ensure_ascii=False) + "\n")
    print(f"wrote {out}", file=sys.stderr)


if __name__ == "__main__":
    main()
