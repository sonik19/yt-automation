#!/usr/bin/env python3
"""Assemble the finished video from the timeline, the visuals plan, media, graphics, voice and music.

  1. build/NAME/shots/   one clip per shot (1920x1080, 30 fps), slow zoom on photos and cards
  2. build/NAME/beats/   the shots of each beat joined, with its badge and number cards on top
  3. build/NAME/mix.m4a  voice on the timeline + music bed, normalized to -14 LUFS for YouTube
  4. videos/NAME.mp4, videos/NAME.srt (captions), videos/NAME-credits.txt, videos/NAME-chapters.txt

Shots and beats are named by a hash of their inputs, so a re-run only redoes what changed.

Usage: python3 tools/video/render.py 01-accidental-inventions
"""
import hashlib
import json
import math
import re
import subprocess
import sys
from collections import defaultdict
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from beats import PRONUNCIATION, ROOT, project  # noqa: E402

FPS = 30
TAIL = 6.0             # closing card stays up after the last word, room for YouTube end screens
MUSIC_GAIN_DB = -20    # music bed under the voice
PHOTO_ZOOM, CARD_ZOOM = 1.05, 1.03
X264 = ["-c:v", "libx264", "-pix_fmt", "yuv420p", "-r", str(FPS)]


def run(cmd):
    result = subprocess.run(cmd, capture_output=True, text=True)
    if result.returncode:
        raise RuntimeError(f"ffmpeg failed: {' '.join(map(str, cmd))[:300]}\n{result.stderr[-1500:]}")


def duration(path):
    out = subprocess.run(["ffprobe", "-v", "error", "-show_entries", "format=duration",
                          "-of", "default=nw=1:nk=1", str(path)], capture_output=True, text=True)
    return float(out.stdout.strip())


def digest(*parts):
    return hashlib.sha1(json.dumps(parts, sort_keys=True, default=str).encode()).hexdigest()[:10]


# ---------- layout: which shot covers which frames ----------

def layout(timeline, plan):
    beats = [b for seg in timeline for b in seg["beats"]]
    end_of_video = timeline[-1]["end"] + TAIL
    starts = [round(b["start"] * FPS) for b in beats] + [round(end_of_video * FPS)]
    starts[0] = 0
    out = []
    for i, beat in enumerate(beats):
        frames = starts[i + 1] - starts[i]
        spec = plan["beats"][beat["id"]]
        fixed = [round(s["sec"] * FPS) if "sec" in s else None for s in spec["shots"]]
        flex = [i for i, f in enumerate(fixed) if f is None]
        left = frames - sum(f for f in fixed if f)
        if flex:
            each, extra = divmod(left, len(flex))
            for n, idx in enumerate(flex):
                fixed[idx] = each + (1 if n < extra else 0)
        else:
            fixed[-1] += left
        out.append({"id": beat["id"], "frames": frames, "start": starts[i] / FPS, "spec": spec,
                    "shots": list(zip(spec["shots"], fixed))})
    return out


# ---------- step 1: shots ----------

def shot_job(build, shot, frames, uses):
    shots = build / "shots"
    if "px" in shot:
        src = build / "media" / f"px_{shot['px']}.mp4"
        length, need = duration(src), frames / FPS
        # each reuse of the same clip starts further in, so repeats don't look identical;
        # "at" (seconds) pins the start instead, e.g. to repeat the opening shot as a callback
        start = shot["at"] if "at" in shot else 0.4 + uses * need
        if start + need > length:
            start = max(0.0, (length - need) / 2) if length > need else 0.0
        avail = length - start
        speed = 1.0 if avail >= need else need / avail
        loop = speed > 1.6
        out = shots / f"px{shot['px']}_{digest(start, frames, speed)}.mp4"
        if not out.exists():
            vf = ("" if speed == 1.0 or loop else f"setpts={speed:.4f}*PTS,") + \
                 ("scale=1920:1080:force_original_aspect_ratio=increase:flags=lanczos,crop=1920:1080,"
                  f"fps={FPS},eq=saturation=0.92:contrast=1.03,setsar=1,format=yuv420p")
            run(["ffmpeg", "-y", *(["-stream_loop", "-1"] if loop else []), "-ss", f"{start:.2f}",
                 "-i", str(src), "-vf", vf, "-frames:v", str(frames), "-an", *X264,
                 "-preset", "veryfast", "-crf", "16", str(out)])
        return out
    if "photo" in shot:
        src, zoom, key = build / "stills" / f"{shot['photo']}.png", PHOTO_ZOOM, shot["photo"]
        zoom_in = uses % 2 == 0
    else:
        src, zoom, key = build / "cards" / f"{shot['card']}.png", CARD_ZOOM, shot["card"]
        zoom_in = True
    out = shots / f"{key}_{digest(src.stat().st_mtime, frames, zoom, zoom_in)}.mp4"
    if not out.exists():
        z = f"1+{zoom - 1}*on/{frames}" if zoom_in else f"{zoom}-{zoom - 1}*on/{frames}"
        vf = (f"scale=3840:2160:flags=lanczos,zoompan=z='{z}':x='iw/2-(iw/zoom/2)':y='ih/2-(ih/zoom/2)'"
              f":d=1:s=1920x1080:fps={FPS},setsar=1,format=yuv420p")
        run(["ffmpeg", "-y", "-loop", "1", "-framerate", str(FPS), "-i", str(src), "-vf", vf,
             "-frames:v", str(frames), *X264, "-preset", "veryfast", "-crf", "16", str(out)])
    return out


# ---------- step 2: beats ----------

def beat_job(build, beat, shot_files):
    overlays = build / "overlays"
    dur = beat["frames"] / FPS
    badge = overlays / f"badge_{beat['id']}.png"
    # "from" and the optional "to" are fractions of the beat; without "to" a card stays until the next one or the end
    numbers = [(overlays / f"number_{beat['id']}_{i}.png", n["from"] * dur, n.get("to", 0) * dur)
               for i, n in enumerate(beat["spec"].get("numbers", []))]
    stamp = [str(f) for f in shot_files] + [p.stat().st_mtime for p in [badge] if p.exists()] + \
            [(p.stat().st_mtime, t, u) if u else (p.stat().st_mtime, t) for p, t, u in numbers]
    # "badge_sec" keeps the badge to the beat's opening seconds, e.g. off a light paper card that follows
    badge_dur = min(dur, beat["spec"].get("badge_sec", dur))
    if "badge_sec" in beat["spec"]:
        stamp.append(badge_dur)
    out = build / "beats" / f"{beat['id']}_{digest(stamp)}.mp4"
    if out.exists():
        return out
    cmd = ["ffmpeg", "-y"]
    for f in shot_files:
        cmd += ["-i", str(f)]
    k = len(shot_files)
    graph = "".join(f"[{i}:v]" for i in range(k)) + f"concat=n={k}:v=1:a=0[v0]"
    last, idx = "v0", k
    if badge.exists():
        cmd += ["-loop", "1", "-framerate", str(FPS), "-t", f"{badge_dur:.3f}", "-i", str(badge)]
        fade_out = max(0.0, badge_dur - 0.25)
        graph += (f";[{idx}:v]format=rgba,fade=t=in:st=0:d=0.25:alpha=1,"
                  f"fade=t=out:st={fade_out:.3f}:d=0.25:alpha=1[b];[{last}][b]overlay=eof_action=pass[v1]")
        last, idx = "v1", idx + 1
    for n, (png, t0, until) in enumerate(numbers):
        t1 = until or (numbers[n + 1][1] if n + 1 < len(numbers) else dur)
        cmd += ["-loop", "1", "-framerate", str(FPS), "-t", f"{t1 - t0:.3f}", "-i", str(png)]
        graph += (f";[{idx}:v]format=rgba,fade=t=in:st=0:d=0.35:alpha=1,setpts=PTS-STARTPTS+{t0:.3f}/TB[n{n}];"
                  f"[{last}][n{n}]overlay=eof_action=pass[w{n}]")
        last, idx = f"w{n}", idx + 1
    cmd += ["-filter_complex", graph, "-map", f"[{last}]", "-frames:v", str(beat["frames"]), *X264,
            "-preset", "medium", "-crf", "18", str(out)]
    run(cmd)
    return out


# ---------- step 3: audio ----------

def build_audio(build, timeline, plan, total):
    voice_inputs, voice_graph = [], []
    for i, seg in enumerate(timeline):
        voice_inputs += ["-i", str(ROOT / seg["audio"])]
        ms = int(seg["start"] * 1000)
        voice_graph.append(f"[{i}:a]aresample=48000,aformat=channel_layouts=stereo,adelay={ms}:all=1[v{i}]")
    n_voice = len(timeline)
    graph = ";".join(voice_graph) + ";" + "".join(f"[v{i}]" for i in range(n_voice)) + \
        f"amix=inputs={n_voice}:normalize=0[voice]"

    seg_by_id = {s["id"]: s for s in timeline}
    sections, music_inputs = plan["music"], []
    for j, sec in enumerate(sections):
        first, last = seg_by_id[sec["segments"][0]], seg_by_id[sec["segments"][-1]]
        start = 0.0 if j == 0 else first["start"] - 0.4
        nxt = sections[j + 1] if j + 1 < len(sections) else None
        end = (seg_by_id[nxt["segments"][0]]["start"] + 0.8) if nxt else total
        d = end - start
        music_inputs += ["-i", str(ROOT / "music" / f"{sec['track']}.mp3")]
        idx = n_voice + j
        fade_in = 0.2 if j == 0 else 0.6
        graph += (f";[{idx}:a]aresample=48000,aformat=channel_layouts=stereo,atrim=start={sec['offset']}:duration={d:.3f},asetpts=PTS-STARTPTS,"
                  f"afade=t=in:st=0:d={fade_in},afade=t=out:st={max(0, d - 1.4):.3f}:d=1.4,"
                  f"adelay={int(start * 1000)}:all=1[m{j}]")
    graph += ";" + "".join(f"[m{j}]" for j in range(len(sections))) + \
        f"amix=inputs={len(sections)}:normalize=0,volume={MUSIC_GAIN_DB}dB[music]"
    # a gentle limiter on the voice peaks leaves headroom for YouTube's re-encode
    graph += (f";[voice][music]amix=inputs=2:normalize=0,apad,atrim=duration={total:.3f},"
              "alimiter=limit=0.5:attack=5:release=60:level=false[out]")
    raw = build / "mix-raw.wav"
    run(["ffmpeg", "-y", *voice_inputs, *music_inputs, "-filter_complex", graph, "-map", "[out]",
         "-c:a", "pcm_s24le", str(raw)])
    return loudnorm_two_pass(raw, build / "mix.m4a")


def true_peak(path):
    """True peak (dBTP) of an audio or video file, as QC measures it."""
    err = subprocess.run(["ffmpeg", "-hide_banner", "-nostats", "-i", str(path), "-af", "ebur128=peak=true",
                          "-f", "null", "-"], capture_output=True, text=True).stderr
    m = re.findall(r"Peak:\s*(-?[\d.]+|-inf)\s*dBFS", err[err.rfind("Summary"):])
    return float(m[-1]) if m and m[-1] != "-inf" else -99.0


PEAK_CEILING = -1.2   # QC fails above -1.0 dBTP; keep a little room


def loudnorm_two_pass(raw, out):
    """Measure, then apply one linear gain to -14 LUFS, so the music never pumps up in pauses."""
    target = "I=-14:TP=-2.0:LRA=11"
    probe = subprocess.run(["ffmpeg", "-hide_banner", "-i", str(raw), "-af", f"loudnorm={target}:print_format=json",
                            "-f", "null", "-"], capture_output=True, text=True).stderr
    m = json.loads(probe[probe.rindex("{"):probe.rindex("}") + 1])
    # final safety limiter: linear loudnorm can push a few peaks over the target, and the AAC encode adds up
    # to about 1 dB of true peak on top of the limiter's sample peak (a video 16 Short came out at -0.9 dBTP
    # with the limiter at -1.5 dBFS). So start at about -2 dBFS, then measure the encoded file and pull the
    # limiter down until the true peak is under PEAK_CEILING. Loudness barely moves (a few peaks only).
    limit = 0.79
    for _ in range(4):
        second = (f"loudnorm={target}:linear=true:measured_I={m['input_i']}:measured_TP={m['input_tp']}:"
                  f"measured_LRA={m['input_lra']}:measured_thresh={m['input_thresh']}:offset={m['target_offset']},"
                  f"alimiter=limit={limit:.3f}:attack=2:release=50:level=false,aresample=48000")
        run(["ffmpeg", "-y", "-i", str(raw), "-af", second, "-c:a", "aac", "-b:a", "192k", str(out)])
        peak = true_peak(out)
        if peak <= PEAK_CEILING:
            break
        limit *= 10 ** ((PEAK_CEILING - 0.3 - peak) / 20)
        print(f"  mix true peak {peak:.1f} dBTP; limiter down to {20 * math.log10(limit):.1f} dBFS and again")
    return out


# ---------- step 4: captions, chapters, credits ----------

def aligned_words(text, alignment, offset=0.0):
    """Words with start/end times from ElevenLabs character timings, with pronunciation respellings
    mapped back to the script's spelling (punctuation after a respelled phrase is kept)."""
    reverse = {said: written for written, said in PRONUNCIATION.items()}
    st, en = alignment["character_start_times_seconds"], alignment["character_end_times_seconds"]
    spans = [(m.start(), m.end(), reverse[said]) for said in reverse for m in re.finditer(re.escape(said), text)]
    tokens = []
    for m in re.finditer(r"\S+", text):
        hit = next((s for s in spans if s[0] < m.end() and m.start() < s[1]), None)
        if hit and tokens and tokens[-1][3] is hit:
            tokens[-1][1] = max(tokens[-1][1], m.end())
        else:
            tokens.append([m.start(), m.end(), hit[2] if hit else m.group(), hit])
    words = []
    for a0, a1, shown, hit in tokens:
        if hit:
            shown += text[hit[1]:a1]
        words.append((offset + st[a0], offset + en[a1 - 1], shown))
    return words


def caption_words(build, timeline):
    words = []
    for seg in timeline:
        info = json.loads((build / "voice" / f"{seg['id']}.json").read_text())
        words += aligned_words(info["text"], info["alignment"], seg["start"])
    return words


def srt_time(t):
    ms = int(round(t * 1000))
    return f"{ms // 3600000:02d}:{ms // 60000 % 60:02d}:{ms // 1000 % 60:02d},{ms % 1000:03d}"


def write_srt(words, path, limit=42):
    cues, cur = [], []
    for w in words:
        line = " ".join(x[2] for x in cur + [w])
        if cur and (len(line) > limit or w[0] - cur[-1][1] > 0.7):
            cues.append(cur)
            cur = []
        cur.append(w)
        if re.search(r"[.?!]$", w[2]) and len(" ".join(x[2] for x in cur)) > 8:
            cues.append(cur)
            cur = []
    if cur:
        cues.append(cur)
    lines = []
    for i, c in enumerate(cues, 1):
        end = max(c[-1][1], c[0][0] + 0.8)
        if i < len(cues):
            end = min(end + 0.15, cues[i][0][0])
        lines += [str(i), f"{srt_time(c[0][0])} --> {srt_time(end)}", " ".join(x[2] for x in c), ""]
    path.write_text("\n".join(lines))


def write_chapters(timeline, plan, path):
    if "youtube_chapters" in plan:
        # story videos list their chapters explicitly: [[segment id, title], ...], first one at 0:00
        start = {seg["id"]: int(seg["start"]) for seg in timeline}
        rows = [f"{start[sid] // 60}:{start[sid] % 60:02d} {title}" for sid, title in plan["youtube_chapters"]]
        rows[0] = "0:00 " + plan["youtube_chapters"][0][1]
        path.write_text("\n".join(rows) + "\n")
        return
    rows = ["0:00 Intro"]
    for seg in timeline[2:12]:
        num, title = plan["chapters"][seg["id"]]
        t = int(seg["start"])
        rows.append(f"{t // 60}:{t % 60:02d} {num}. {title}")
    t = int(timeline[12]["start"])
    rows.append(f"{t // 60}:{t % 60:02d} Why Goodyear died broke")
    path.write_text("\n".join(rows) + "\n")


def write_credits(build, plan, path):
    credits = json.loads((build / "media" / "credits.json").read_text())
    used = {f"px_{s['px']}.mp4" for b in plan["beats"].values() for s in b["shots"] if "px" in s}
    stock = sorted({v["user"] for k, v in credits.items() if k in used and "user" in v})
    archival = [v["archival"] for k, v in credits.items() if k in used and "archival" in v]
    photos = [v for v in credits.values() if "license" in v]
    lines = ["Narration: the creator's own voice, cloned with ElevenLabs.",
             "Music: made with Eleven Music (ElevenLabs).",
             "Stock footage: Pixabay (" + ", ".join(stock) + ")."]
    lines += [f"Archival film: {a}." for a in archival]
    lines += ["", "Archival photos (Wikimedia Commons):"]
    for p in photos:
        author = re.sub(r"^(Unknown author)+$", "Unknown author", p["author"]) or "Unknown author"
        lines.append(f"- {p['title'].removeprefix('File:')}: {author}, {p['license']}, {p['page']}")
    path.write_text("\n".join(lines) + "\n")


def main():
    name = sys.argv[1]
    build = ROOT / "build" / name
    for sub in ("shots", "beats"):
        (build / sub).mkdir(parents=True, exist_ok=True)
    timeline = json.loads((build / "timeline.json").read_text())
    plan = json.loads((project(name) / "visuals.json").read_text())
    beats = layout(timeline, plan)
    total = sum(b["frames"] for b in beats) / FPS

    uses, jobs = defaultdict(int), []
    for beat in beats:
        for shot, frames in beat["shots"]:
            key = shot.get("px") or shot.get("photo") or shot.get("card")
            jobs.append((beat["id"], shot, frames, uses[key]))
            uses[key] += 1
    print(f"Rendering {len(jobs)} shots...")
    with ThreadPoolExecutor(3) as pool:
        files = list(pool.map(lambda j: shot_job(build, j[1], j[2], j[3]), jobs))
    by_beat = defaultdict(list)
    for (beat_id, *_), f in zip(jobs, files):
        by_beat[beat_id].append(f)

    print(f"Rendering {len(beats)} beats...")
    with ThreadPoolExecutor(3) as pool:
        beat_files = list(pool.map(lambda b: beat_job(build, b, by_beat[b["id"]]), beats))
    listing = build / "beats.txt"
    listing.write_text("".join(f"file '{f}'\n" for f in beat_files))
    picture = build / "picture.mp4"
    run(["ffmpeg", "-y", "-f", "concat", "-safe", "0", "-i", str(listing), "-c", "copy", str(picture)])

    print("Mixing audio...")
    audio = build_audio(build, timeline, plan, total)

    videos = ROOT / "videos"
    videos.mkdir(exist_ok=True)
    final = videos / f"{name}.mp4"
    run(["ffmpeg", "-y", "-i", str(picture), "-i", str(audio), "-map", "0:v", "-map", "1:a", "-c", "copy",
         "-movflags", "+faststart", "-t", f"{total:.3f}", str(final)])
    write_srt(caption_words(build, timeline), videos / f"{name}.srt")
    write_chapters(timeline, plan, videos / f"{name}-chapters.txt")
    write_credits(build, plan, videos / f"{name}-credits.txt")
    print(f"Done: {final.relative_to(ROOT)}  ({int(total // 60)}:{total % 60:04.1f})")


if __name__ == "__main__":
    main()
