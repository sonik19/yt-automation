#!/usr/bin/env python3
"""Search, preview and download Pixabay stock videos.

Pixabay's API rules: cache search results for 24 hours, no hotlinking, no mass downloads. Searches are
cached in build/cache/pixabay/. The API key goes in the query string, so request URLs are never printed.

Usage:
  python3 tools/video/pixabay.py sheet OUT.png "query one" "query two" ...   # thumbnail contact sheet
  python3 tools/video/pixabay.py get ID OUT_DIR                               # download one video by id
"""
import hashlib
import io
import json
import sys
import time
import urllib.parse
import urllib.request
from pathlib import Path

from PIL import Image, ImageDraw, ImageFont

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from check_setup import ENV_FILE, load_env  # noqa: E402

ROOT = Path(__file__).resolve().parents[2]
CACHE = ROOT / "build" / "cache" / "pixabay"
DAY = 24 * 3600
PER_QUERY = 6


def _get(url, timeout=60):
    req = urllib.request.Request(url, headers={"User-Agent": _ua()})
    return urllib.request.urlopen(req, timeout=timeout).read()


def search(query):
    CACHE.mkdir(parents=True, exist_ok=True)
    cached = CACHE / (hashlib.sha1(query.encode()).hexdigest() + ".json")
    if cached.exists() and time.time() - cached.stat().st_mtime < DAY:
        return json.loads(cached.read_text())
    key = load_env(ENV_FILE)["PIXABAY_API_KEY"]
    params = {"key": key, "q": query, "per_page": 20, "safesearch": "true", "order": "popular"}
    data = json.loads(_get("https://pixabay.com/api/videos/?" + urllib.parse.urlencode(params)))
    # keep landscape clips that come in at least 1920 px wide
    hits = [h for h in data.get("hits", [])
            if any(v.get("width", 0) >= 1920 and v["width"] > v["height"] for v in h["videos"].values())]
    cached.write_text(json.dumps(hits))
    time.sleep(0.7)  # stay well under 100 requests a minute
    return hits


def by_id(video_id):
    for f in CACHE.glob("*.json"):
        for h in json.loads(f.read_text()):
            if str(h["id"]) == str(video_id):
                return h
    raise SystemExit(f"Pixabay video {video_id} is not in the search cache; search for it first")


def rendition(hit):
    """The 1920-wide file if there is one, else the smallest file at least 1920 wide."""
    options = [v for v in hit["videos"].values() if v.get("url") and v.get("width", 0) >= 1920]
    exact = [v for v in options if v["width"] == 1920]
    return (exact or sorted(options, key=lambda v: v["width"]))[0]


def download(video_id, out_dir):
    hit = by_id(video_id)
    out_dir = Path(out_dir)
    out_dir.mkdir(parents=True, exist_ok=True)
    path = out_dir / f"px_{hit['id']}.mp4"
    if not path.exists():
        path.write_bytes(_get(rendition(hit)["url"], timeout=300))
    credits_file = out_dir / "credits.json"
    credits = json.loads(credits_file.read_text()) if credits_file.exists() else {}
    credits[path.name] = {"user": hit.get("user"), "page": hit.get("pageURL"), "duration": hit.get("duration")}
    credits_file.write_text(json.dumps(credits, indent=1))
    return path


def thumbnail(hit):
    for size in ("small", "tiny", "medium"):
        url = hit["videos"].get(size, {}).get("thumbnail")
        if url:
            try:
                return Image.open(io.BytesIO(_get(url, timeout=30))).convert("RGB")
            except Exception:
                continue
    return Image.new("RGB", (320, 180), "#333333")


def _ua():
    sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
    from channel import user_agent
    return user_agent("pixabay")


def _headline_ttf():
    sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
    from channel import headline_ttf
    return headline_ttf() or "/nonexistent"


def sheet_font(size):
    """Helvetica on a Mac, DejaVu on Ubuntu (fonts-dejavu-core), else the brand font, else Pillow's own."""
    for f in ("/System/Library/Fonts/Helvetica.ttc", "/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf",
              str(_headline_ttf())):
        if Path(f).exists():
            return ImageFont.truetype(f, size)
    return ImageFont.load_default()


def sheet(out, queries):
    tw, th, label = 300, 169, 30
    font, big = sheet_font(15), sheet_font(20)
    img = Image.new("RGB", (PER_QUERY * (tw + 8) + 8, len(queries) * (th + label + 34) + 8), "#ffffff")
    d = ImageDraw.Draw(img)
    y = 8
    for q in queries:
        hits = search(q)[:PER_QUERY]
        d.text((8, y), f"{q}  ({len(search(q))} results)", fill="#000000", font=big)
        y += 28
        for i, h in enumerate(hits):
            x = 8 + i * (tw + 8)
            img.paste(thumbnail(h).resize((tw, th)), (x, y))
            d.text((x, y + th + 4), f"#{i}  id {h['id']}  {h['duration']}s", fill="#333333", font=font)
        y += th + label + 6
    img.save(out)
    print(out)


def main():
    if len(sys.argv) >= 4 and sys.argv[1] == "sheet":
        sheet(sys.argv[2], sys.argv[3:])
    elif len(sys.argv) == 4 and sys.argv[1] == "get":
        print(download(sys.argv[2], sys.argv[3]))
    else:
        sys.exit(__doc__)


if __name__ == "__main__":
    main()
