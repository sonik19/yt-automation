#!/usr/bin/env python3
"""Search and download images from Wikimedia Commons, keeping only licenses safe for a monetized video.

Usage:
  python3 tools/video/commons.py search "Charles Goodyear portrait" [more queries...]
  python3 tools/video/commons.py get "File:Charles Goodyear.jpg" OUT_DIR

Downloads are recorded in OUT_DIR/credits.json (title, author, license, source URL) for the description.
"""
import html
import json
import re
import sys
import time
import urllib.error
import urllib.parse
import urllib.request
from pathlib import Path

API = "https://commons.wikimedia.org/w/api.php"
# Wikimedia asks API clients to identify themselves.
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from channel import user_agent  # noqa: E402

USER_AGENT = user_agent("commons")
OK_LICENSES = re.compile(r"^(public domain|pd\b|pd-|cc0|cc by(?!-sa|-nc|-nd)|no restrictions)", re.I)


def api(params):
    url = API + "?" + urllib.parse.urlencode({**params, "format": "json", "formatversion": 2})
    req = urllib.request.Request(url, headers={"User-Agent": USER_AGENT})
    for attempt in range(5):
        try:
            return json.loads(urllib.request.urlopen(req, timeout=30).read())
        except urllib.error.HTTPError as e:
            # metadata lookups get rate-limited too, e.g. when fetch_media re-checks every photo
            if e.code != 429 or attempt == 4:
                raise
            time.sleep(int(e.headers.get("Retry-After") or 0) or 15 * (attempt + 1))


def clean(value):
    return html.unescape(re.sub(r"<[^>]+>", "", value or "")).strip()


def describe(page):
    info = page["imageinfo"][0]
    meta = info.get("extmetadata", {})
    license_name = clean(meta.get("LicenseShortName", {}).get("value"))
    return {
        "title": page["title"], "width": info["width"], "height": info["height"],
        "license": license_name, "ok": bool(OK_LICENSES.match(license_name)),
        "author": clean(meta.get("Artist", {}).get("value"))[:80],
        "description": clean(meta.get("ImageDescription", {}).get("value"))[:120],
        "url": info["url"], "page": info["descriptionurl"],
    }


def search(query, limit=8):
    data = api({"action": "query", "generator": "search", "gsrsearch": f"filetype:bitmap {query}",
                "gsrnamespace": 6, "gsrlimit": limit, "prop": "imageinfo",
                "iiprop": "url|size|extmetadata"})
    pages = sorted(data.get("query", {}).get("pages", []), key=lambda p: p.get("index", 0))
    return [describe(p) for p in pages if p.get("imageinfo")]


def get(title, out_dir):
    data = api({"action": "query", "titles": title, "prop": "imageinfo", "iiprop": "url|size|extmetadata"})
    page = data["query"]["pages"][0]
    item = describe(page)
    if not item["ok"]:
        sys.exit(f"{title}: license '{item['license']}' is not on the allowed list")
    url = item["url"]  # the original file: custom thumbnail sizes get rate-limited
    out_dir = Path(out_dir)
    out_dir.mkdir(parents=True, exist_ok=True)
    name = re.sub(r"[^A-Za-z0-9._-]+", "_", title.removeprefix("File:"))
    path = out_dir / name
    if not path.exists():
        req = urllib.request.Request(url, headers={"User-Agent": USER_AGENT})
        for attempt in range(5):
            try:
                path.write_bytes(urllib.request.urlopen(req, timeout=120).read())
                break
            except urllib.error.HTTPError as e:
                if e.code != 429 or attempt == 4:
                    raise
                time.sleep(int(e.headers.get("Retry-After") or 0) or 10 * (attempt + 1))
    credits_file = out_dir / "credits.json"
    credits = json.loads(credits_file.read_text()) if credits_file.exists() else {}
    credits[name] = {k: item[k] for k in ("title", "author", "license", "page")}
    credits_file.write_text(json.dumps(credits, indent=1))
    return path


def main():
    if len(sys.argv) >= 3 and sys.argv[1] == "search":
        for query in sys.argv[2:]:
            print(f"\n== {query}")
            for r in search(query):
                flag = "OK " if r["ok"] else "-- "
                print(f"  {flag}{r['title'][:70]:<70} {r['width']}x{r['height']}  [{r['license']}]  {r['author'][:30]}")
    elif len(sys.argv) == 4 and sys.argv[1] == "get":
        print(get(sys.argv[2], sys.argv[3]))
    else:
        sys.exit(__doc__)


if __name__ == "__main__":
    main()
