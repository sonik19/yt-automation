#!/usr/bin/env python3
"""Pass/fail checks on a rendered video and its Shorts, plus the review package.

Checks (FAIL stops the pipeline, WARN only goes in the report):
  main video   exists, newer than visuals.json and timeline.json, 1920x1080, length = narration + tail
  loudness     integrated -14 LUFS +/-1, true peak <= -1.0 dBTP (long video and each Short)
  black        no black run over 3 s; silence: no run over 2.5 s below -50 dB
  licenses     every Commons photo in credits.json is public domain, CC0 or CC BY (no SA, NC, ND)
  files        captions .srt, chapters (first at 0:00, at least 3, each at least 10 s), credits
  segments     WARN when a segment runs over 1:55 (one music track is 2:00)
  shorts       each id in shorts.json rendered, 1080x1920, at most 3:00
  upload.json  passes upload.py's own validation
Review package in build/NAME/qc/: sheet.jpg (one frame per beat), report.md, report.json,
and build/NAME/narration-listen.mp3 (the final mix as mp3, for a listen-through).

Usage: python3 tools/video/qc.py NAME [--fast]   (--fast skips loudness/black/silence scans)
"""
import json
import re
import subprocess
import sys
from datetime import datetime
from pathlib import Path

from PIL import Image, ImageDraw, ImageFont

sys.path.insert(0, str(Path(__file__).resolve().parent))
sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "youtube"))
from beats import ROOT, project  # noqa: E402

TAIL = 6.0
ALLOWED_LICENSE = re.compile(r"^(public domain|pd\b.*|cc0.*|cc[- ]by( \d(\.\d)?)?( [a-z]+)?)$", re.I)
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from channel import CHANNEL, headline_ttf  # noqa: E402

FONT = headline_ttf() or Path("/nonexistent")


class Report:
    def __init__(self):
        self.rows = []

    def add(self, level, area, msg):
        self.rows.append({"level": level, "area": area, "msg": msg})

    def ok(self, area, msg): self.add("ok", area, msg)
    def warn(self, area, msg): self.add("WARN", area, msg)
    def fail(self, area, msg): self.add("FAIL", area, msg)

    @property
    def failed(self):
        return any(r["level"] == "FAIL" for r in self.rows)


def probe(path):
    out = subprocess.run(["ffprobe", "-v", "error", "-select_streams", "v:0", "-show_entries",
                          "stream=width,height:format=duration", "-of", "json", str(path)],
                         capture_output=True, text=True)
    j = json.loads(out.stdout or "{}")
    s = (j.get("streams") or [{}])[0]
    return s.get("width"), s.get("height"), float(j.get("format", {}).get("duration", 0))


def scan(path, black=True):
    """One ffmpeg pass: EBU R128 loudness + true peak, silences, and (optionally) black runs."""
    cmd = ["ffmpeg", "-hide_banner", "-nostats", "-i", str(path)]
    if black:
        cmd += ["-vf", "scale=320:-2,blackdetect=d=3:pix_th=0.08"]
    else:
        cmd += ["-vn"]
    cmd += ["-af", "silencedetect=n=-50dB:d=2.5,ebur128=peak=true", "-f", "null", "-"]
    err = subprocess.run(cmd, capture_output=True, text=True).stderr
    summary = err[err.rfind("Summary:"):] if "Summary:" in err else ""
    lufs = re.search(r"I:\s+(-?[\d.]+) LUFS", summary)
    peak = re.search(r"Peak:\s+(-?[\d.]+|-inf) dBFS", summary)
    return {
        "lufs": float(lufs.group(1)) if lufs else None,
        "peak": float(peak.group(1)) if peak and peak.group(1) != "-inf" else None,
        "silences": [(float(a), float(b)) for a, b in
                     re.findall(r"silence_end: (-?[\d.]+) \| silence_duration: ([\d.]+)", err)],
        "blacks": [(float(a), float(b)) for a, b in
                   re.findall(r"black_start:([\d.]+) black_end:[\d.]+ black_duration:([\d.]+)", err)],
    }


def check_audio(r, area, path, full=True):
    s = scan(path, black=full)
    if s["lufs"] is None:
        r.fail(area, "could not measure loudness")
        return
    level = f"{s['lufs']:.1f} LUFS, peak {s['peak']:.1f} dBTP"
    loud_ok = abs(s["lufs"] + 14) <= 1.0 and (s["peak"] is None or s["peak"] <= -1.0)
    (r.ok if loud_ok else r.fail)(area, level + ("" if loud_ok else " (target -14 +/-1 LUFS, peak <= -1.0)"))
    for end, dur in s["silences"]:
        r.fail(area, f"silence {dur:.1f} s ending at {end:.1f} s")
    for start, dur in s["blacks"]:
        r.fail(area, f"black frames for {dur:.1f} s from {start:.1f} s")


def check_chapters(r, path):
    if not path.exists():
        r.fail("chapters", f"missing {path.name}")
        return
    times = []
    for line in path.read_text().splitlines():
        m = re.match(r"(?:(\d+):)?(\d+):(\d\d) ", line)
        if m:
            h, mm, ss = int(m.group(1) or 0), int(m.group(2)), int(m.group(3))
            times.append(h * 3600 + mm * 60 + ss)
    if not times or times[0] != 0:
        r.fail("chapters", "first chapter must be at 0:00")
    elif len(times) < 3:
        r.fail("chapters", f"only {len(times)} chapters (YouTube needs 3)")
    elif any(b - a < 10 for a, b in zip(times, times[1:])):
        r.fail("chapters", "a chapter is shorter than 10 s")
    else:
        r.ok("chapters", f"{len(times)} chapters")


def contact_sheet(video, timeline, out):
    beats = [(b["id"], (b["start"] + b["end"]) / 2) for seg in timeline for b in seg["beats"]]
    tmp = out.parent / "frames"
    tmp.mkdir(parents=True, exist_ok=True)
    w, h, cols = 384, 216, 6
    rows = (len(beats) + cols - 1) // cols
    sheet = Image.new("RGB", (cols * w, rows * (h + 28)), CHANNEL["colors"]["dark"])
    draw = ImageDraw.Draw(sheet)
    font = ImageFont.truetype(str(FONT), 16) if FONT.exists() else ImageFont.load_default()
    for i, (bid, t) in enumerate(beats):
        f = tmp / f"{bid}.jpg"
        subprocess.run(["ffmpeg", "-y", "-v", "error", "-ss", f"{t:.2f}", "-i", str(video), "-frames:v", "1",
                        "-vf", f"scale={w}:{h}", str(f)], check=False)
        x, y = (i % cols) * w, (i // cols) * (h + 28)
        if f.exists():
            sheet.paste(Image.open(f), (x, y + 28))
        draw.text((x + 6, y + 4), f"{bid}  {int(t) // 60}:{int(t) % 60:02d}", fill=CHANNEL["colors"]["background"], font=font)
    sheet.save(out, quality=85)
    for f in tmp.glob("*.jpg"):
        f.unlink()
    tmp.rmdir()


def main():
    args = [a for a in sys.argv[1:] if not a.startswith("--")]
    fast = "--fast" in sys.argv
    name = args[0]
    r = Report()
    build, videos, scripts = ROOT / "build" / name, ROOT / "videos", project(name)
    qc = build / "qc"
    qc.mkdir(parents=True, exist_ok=True)
    main_mp4 = videos / f"{name}.mp4"
    timeline = json.loads((build / "timeline.json").read_text())

    # main video
    if not main_mp4.exists():
        r.fail("video", f"missing videos/{name}.mp4")
    else:
        newest_input = max(p.stat().st_mtime for p in (scripts / "visuals.json", build / "timeline.json") if p.exists())
        if main_mp4.stat().st_mtime < newest_input:
            r.fail("video", "the mp4 is older than visuals.json or timeline.json: render again")
        w, h, dur = probe(main_mp4)
        expect = timeline[-1]["end"] + TAIL
        if (w, h) != (1920, 1080):
            r.fail("video", f"{w}x{h}, expected 1920x1080")
        if abs(dur - expect) > 2.0:
            r.fail("video", f"length {dur:.1f} s, expected about {expect:.1f} s (narration + tail)")
        else:
            r.ok("video", f"{int(dur) // 60}:{int(dur) % 60:02d}, {w}x{h}")
        if not fast:
            check_audio(r, "mix", main_mp4)
        contact_sheet(main_mp4, timeline, qc / "sheet.jpg")
        listen = build / "narration-listen.mp3"
        if not listen.exists() or listen.stat().st_mtime < main_mp4.stat().st_mtime:
            subprocess.run(["ffmpeg", "-y", "-v", "error", "-i", str(main_mp4), "-vn", "-b:a", "128k", str(listen)])

    # segment length vs. one 2:00 music track
    for seg in timeline:
        if seg["end"] - seg["start"] > 115:
            r.warn("music", f"segment {seg['id']} runs {seg['end'] - seg['start']:.0f} s, over 1:55 under one track")

    # licenses
    credits_file = build / "media" / "credits.json"
    if credits_file.exists():
        credits = json.loads(credits_file.read_text())
        bad = [f"{k} ({v['license']})" for k, v in credits.items()
               if "license" in v and not ALLOWED_LICENSE.match(v["license"].strip())]
        if bad:
            r.fail("licenses", "not PD/CC0/CC BY: " + ", ".join(bad))
        else:
            r.ok("licenses", f"{sum('license' in v for v in credits.values())} photos, all PD/CC0/CC BY")
    else:
        r.fail("licenses", "no build/NAME/media/credits.json")

    # side files
    for suffix in (".srt", "-credits.txt"):
        f = videos / f"{name}{suffix}"
        (r.ok if f.exists() and f.stat().st_size else r.fail)("files", f"{f.name}" + ("" if f.exists() else " missing"))
    check_chapters(r, videos / f"{name}-chapters.txt")

    # shorts
    sj = scripts / "shorts.json"
    if sj.exists():
        for s in json.loads(sj.read_text()).get("shorts", []):
            sid = s["id"]
            f = videos / "shorts" / f"{name}-{sid}.mp4"
            if not f.exists():
                r.fail(f"short {sid}", "not rendered")
                continue
            w, h, dur = probe(f)
            if (w, h) != (1080, 1920):
                r.fail(f"short {sid}", f"{w}x{h}, expected 1080x1920")
            if dur > 180:
                r.fail(f"short {sid}", f"{dur:.0f} s, over 3:00")
            if not fast:
                check_audio(r, f"short {sid}", f, full=False)
            else:
                r.ok(f"short {sid}", f"{dur:.1f} s")

    # upload manifest
    if (scripts / "upload.json").exists():
        import upload  # tools/youtube/upload.py
        m = json.loads((scripts / "upload.json").read_text())
        problems, warnings = upload.validate(m)
        for p in problems:
            r.fail("upload.json", p)
        for wmsg in warnings:
            r.warn("upload.json", wmsg)
        if not problems:
            r.ok("upload.json", "valid")
    else:
        r.fail("upload.json", "missing scripts/NAME/upload.json")

    # write the report
    stamp = datetime.now().strftime("%Y-%m-%d %H:%M")
    (qc / "report.json").write_text(json.dumps({"name": name, "at": stamp, "failed": r.failed, "rows": r.rows},
                                               indent=2, ensure_ascii=False) + "\n")
    lines = [f"# QC: {name} ({stamp})", "", f"**{'FAILED' if r.failed else 'PASSED'}**", ""]
    lines += [f"- {row['level']:4} {row['area']}: {row['msg']}" for row in r.rows]
    lines += ["", "Contact sheet: `build/" + name + "/qc/sheet.jpg`",
              "Listen-through: `build/" + name + "/narration-listen.mp3`"]
    (qc / "report.md").write_text("\n".join(lines) + "\n")
    for row in r.rows:
        print(f"{row['level']:4} {row['area']}: {row['msg']}")
    print("QC FAILED" if r.failed else "QC passed", f"-> build/{name}/qc/report.md")
    sys.exit(1 if r.failed else 0)


if __name__ == "__main__":
    main()
