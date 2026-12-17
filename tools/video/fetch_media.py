#!/usr/bin/env python3
"""Download every Pixabay clip and Commons photo named in scripts/NAME/visuals.json.

Files land in build/NAME/media/ with credits.json next to them. Already-downloaded files are skipped.

Usage: python3 tools/video/fetch_media.py 01-accidental-inventions
"""
import json
import urllib.request
import sys
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from channel import user_agent  # noqa: E402
import commons  # noqa: E402
import pixabay  # noqa: E402
from beats import ROOT, project  # noqa: E402


def main():
    name = sys.argv[1]
    plan = json.loads((project(name) / "visuals.json").read_text())
    media = ROOT / "build" / name / "media"
    archival = plan.get("archival", {})
    ids = sorted({s["px"] for beat in plan["beats"].values() for s in beat["shots"]
                  if "px" in s and s["px"] not in archival})
    # public-domain film from elsewhere (e.g. the Internet Archive), stored like a Pixabay clip: media/px_<key>.mp4
    for key, item in archival.items():
        path = media / f"px_{key}.mp4"
        if not path.exists():
            media.mkdir(parents=True, exist_ok=True)
            req = urllib.request.Request(item["url"], headers={"User-Agent": user_agent("archival")})
            path.write_bytes(urllib.request.urlopen(req, timeout=600).read())
        credits_file = media / "credits.json"
        credits = json.loads(credits_file.read_text()) if credits_file.exists() else {}
        credits[path.name] = {"archival": item["credit"], "page": item["url"]}
        credits_file.write_text(json.dumps(credits, indent=1))
        print(f"  archival {key}: {path.name} {path.stat().st_size // 1024 // 1024} MB")
    for i, video_id in enumerate(ids, 1):
        path = pixabay.download(video_id, media)
        print(f"  [{i}/{len(ids)}] {path.name} {path.stat().st_size // 1024 // 1024} MB")
    for key, title in plan["photos"].items():
        path = commons.get(title, media)
        print(f"  photo {key}: {path.name}")
        time.sleep(1.5)  # Commons rate-limits quick bursts


if __name__ == "__main__":
    main()
