#!/usr/bin/env python3
"""Make vertical Shorts (1080x1920) from scripts/NAME/shorts.json, reusing the long video's media.

Per short: one ElevenLabs request with timings, vertical shots (center-cropped footage, photos framed for
portrait or cropped to fill it), the hook text for the first two seconds, date tags, number cards, burned-in captions and the
music bed, mixed to -14 LUFS. Output: videos/shorts/NAME-<id>.mp4. Voice and shots are cached.

ffmpeg here has no text filters, so captions are drawn with Pillow and laid over as one image stream.

Usage: python3 tools/video/shorts.py 01-accidental-inventions [short-id ...]
       python3 tools/video/shorts.py 01-accidental-inventions --check   # only check the cards in shorts.json
"""
import base64
import json
import re
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

from PIL import Image, ImageDraw, ImageFilter, ImageFont, ImageOps

sys.path.insert(0, str(Path(__file__).resolve().parent))
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import channel  # noqa: E402
import graphics  # noqa: E402
from beats import ROOT, project, spoken  # noqa: E402
from check_setup import ENV_FILE, load_env  # noqa: E402
from render import FPS, X264, aligned_words, digest, duration, loudnorm_two_pass, run  # noqa: E402
from voiceover import synthesize  # noqa: E402

W, H = 1080, 1920
PAPER, AMBER, INK = graphics.PAPER, graphics.AMBER, graphics.INK
FONT = channel.headline_ttf() or Path("/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf")
CAPTION_Y = 1150        # caption centre line: below number cards, above YouTube's title area
MUSIC_GAIN_DB = -20
BAD_PLAN = 3            # exit code: shorts.json needs an edit, a rerun won't help
TAIL = 0.35             # a breath after the last word, short so the loop feels tight


# ---------- voice ----------

def voice(build, short, env):
    out = build / "voice.mp3"
    info = build / "voice.json"
    text, spans = "", []
    for beat in short["beats"]:
        text += (" " if text else "")
        start = len(text)
        text += spoken(beat["text"])
        spans.append((start, len(text)))
    if not out.exists() or json.loads(info.read_text())["text"] != text:
        result = synthesize(env, text, "", "")
        out.write_bytes(base64.b64decode(result["audio_base64"]))
        info.write_text(json.dumps({"text": text, "alignment": result["alignment"]}))
        print(f"  {short['id']}: voice {len(text)} chars")
    align = json.loads(info.read_text())["alignment"]
    st, en = align["character_start_times_seconds"], align["character_end_times_seconds"]
    total = duration(out) + TAIL
    cuts = [0.0] + [(en[spans[i][1] - 1] + st[spans[i + 1][0]]) / 2 for i in range(len(spans) - 1)] + [total]
    words = aligned_words(text, align)
    return out, total, cuts, words


# ---------- pictures ----------

def open_photo(src, crop=None):
    """crop: [left, top, right, bottom] fractions, from visuals.json "crops" (e.g. an archive's mount)."""
    photo = ImageOps.exif_transpose(Image.open(src)).convert("RGB")
    if crop:
        w0, h0 = photo.size
        photo = photo.crop((round(crop[0] * w0), round(crop[1] * h0), round(crop[2] * w0), round(crop[3] * h0)))
    return photo


def vertical_still(src, out, crop=None):
    photo = open_photo(src, crop)
    w, h = W * 2, H * 2
    bg = ImageOps.fit(photo, (w, h)).filter(ImageFilter.GaussianBlur(70))
    bg = Image.blend(bg, Image.new("RGB", (w, h), INK), 0.55)
    scale = min(1840 / photo.width, 2000 / photo.height)
    fg = photo.resize((int(photo.width * scale), int(photo.height * scale)), Image.LANCZOS)
    framed = ImageOps.expand(fg, border=16, fill=PAPER)
    # centred a little above the middle, clear of the captions
    bg.paste(framed, ((w - framed.width) // 2, int(h * 0.40) - framed.height // 2))
    out.parent.mkdir(parents=True, exist_ok=True)
    bg.save(out)


def vertical_fill(src, out, x=0.5, crop=None):
    """The photo cropped to fill the whole portrait frame; x (0 = left edge, 1 = right) moves the crop."""
    photo = open_photo(src, crop)
    cw = min(photo.width, round(photo.height * W / H))
    ch = round(cw * H / W)
    left, top = round((photo.width - cw) * x), (photo.height - ch) // 2
    crop = photo.crop((left, top, left + cw, top + ch)).resize((W * 2, H * 2), Image.LANCZOS)
    out.parent.mkdir(parents=True, exist_ok=True)
    crop.save(out)


def vpage(body, background="transparent"):
    return f"""<!doctype html><html><head><meta charset="utf-8">{graphics.FONTS}<style>
html,body{{margin:0;width:{W}px;height:{H}px;overflow:hidden;background:{background}}}
.ab{{font-family:{graphics.HEAD_CSS}}} .lo{{font-family:{graphics.BODY_CSS}}}
</style></head><body>{body}{graphics.FIT_JS}</body></html>"""


def png(html, out, transparent=True):
    out = out.with_name(f"{out.stem}_{digest(html)}{out.suffix}")  # redraw when the design changes
    out.parent.mkdir(parents=True, exist_ok=True)
    if out.exists():
        return out
    src = out.with_suffix(".html")
    src.write_text(html)
    env = {**__import__("os").environ, **({"TRANSPARENT": "1"} if transparent else {})}
    subprocess.run([str(ROOT / "tools" / "screenshot.sh"), str(src), str(out), str(W), str(H)],
                   check=True, env=env, stdout=subprocess.DEVNULL)
    src.unlink()
    return out


def hook_overlay(lines, top=300):
    # "hook_top" in shorts.json moves the box down, e.g. below a store sign in the first frame
    rows = "".join(f'<div class="ab fl" style="font-size:100px;line-height:1.04;white-space:nowrap;color:{c}">{t}</div>'
                   for t, c in zip(lines, [PAPER, AMBER]))
    return vpage(f'<div style="position:absolute;left:0;right:0;top:{top}px;text-align:center">'
                 f'<div data-fit="{graphics.SHORT_FIT}" data-min="0" style="display:inline-block;'
                 f'background:rgba({graphics.DARK_RGB},.86);padding:34px 54px 40px;'
                 f'border-top:8px solid {AMBER}">{rows}</div></div>')


def tag_overlay(text):
    return vpage(f'<div style="position:absolute;left:0;right:0;top:250px;text-align:center">'
                 f'<span class="lo" style="font-size:54px;color:{PAPER};background:rgba({graphics.DARK_RGB},.72);'
                 f'padding:12px 30px;border-left:6px solid {AMBER}">{text}</span></div>')


def number_overlay(big, small):
    return vpage(f"""
<div style="position:absolute;left:50%;top:640px;transform:translateX(-50%);text-align:center;white-space:nowrap;
     background:rgba({graphics.DARK_RGB},.88);border-top:8px solid {AMBER};padding:28px 50px 32px">
  <div class="ab" data-fit="{graphics.SHORT_FIT}" data-min="0" style="font-size:104px;line-height:1;color:{AMBER}">{big}</div>
  <div class="lo" data-fit="{graphics.SHORT_FIT}" data-min="0" style="font-size:40px;margin-top:14px;color:{PAPER}">{small}</div>
</div>""")


def card_hp_vertical():
    def row(label, value, width, color):
        return (f'<div class="ab" style="font-size:44px;color:{PAPER};margin-top:60px">{label}</div>'
                f'<div style="display:flex;align-items:center;gap:30px;margin-top:20px">'
                f'<div style="width:{width}px;height:96px;background:{color}"></div>'
                f'<div class="ab" style="font-size:96px;color:{color}">{value}</div></div>')
    scale = 440 / 10.916
    return vpage(f"""
<div style="position:absolute;left:110px;top:380px">
  <div class="lo" style="font-size:44px;color:{PAPER};opacity:.8">HP, fiscal year 2025</div>
  {row("HOME PRINTERS", "$1.2B", int(1.153 * scale), PAPER)}
  {row("INK &amp; TONER", "$10.9B", int(10.916 * scale), AMBER)}
</div>""", INK)


def card_resistors_vertical():
    brown, black, orange, green = "#6B3E26", "#141414", "#E07A1F", "#2E8B3E"
    return vpage(f"""
<div style="position:absolute;inset:0;{graphics.ledger_background()}"></div>
<div style="position:absolute;left:0;right:0;top:300px;display:flex;flex-direction:column;align-items:center;gap:90px">
  {graphics.resistor([brown, black, orange], "WHAT HE WANTED", "10,000 ohms")}
  {graphics.resistor([brown, black, green], "WHAT HE GRABBED", "1,000,000 ohms")}
</div>""", PAPER)


VCARDS = {"hp_split_v": card_hp_vertical, "resistors_v": card_resistors_vertical}


# cards described in shorts.json ("cards": {name: {"type": ..., ...}}); content stays above the captions

def vspec_quote(s):
    # long quotes get a smaller size and start higher, so they end above the captions
    long = len(s["text"]) > 80
    return vpage(f"""
<div style="position:absolute;inset:0;{graphics.ledger_background()}"></div>
<div style="position:absolute;left:90px;right:90px;top:{300 if long else 420}px;text-align:center">
  <div class="ab" style="font-size:220px;line-height:.6;color:{AMBER};height:120px">&ldquo;</div>
  <div class="lo" style="font-size:{62 if long else 76}px;line-height:1.3;font-style:italic;color:{graphics.GREEN}">{s['text']}</div>
  <div style="width:120px;height:8px;background:{AMBER};margin:50px auto 28px"></div>
  <div class="ab" style="font-size:38px;letter-spacing:.06em;color:{graphics.WALNUT}">{s['who'].upper()}</div>
</div>""", PAPER)


def vspec_names(s):
    def row(name, stamp, color):
        return (f'<div style="display:flex;justify-content:space-between;align-items:center;padding:16px 0;'
                f'border-bottom:3px solid rgba({graphics.TEXT_RGB},.3)">'
                f'<div class="ab" style="font-size:{64 if len(name) < 12 else 52}px;color:{graphics.GREEN}">{name.upper()}</div>'
                f'<div class="ab" style="transform:rotate(-6deg);font-size:48px;color:{color};border:6px solid {color};'
                f'padding:0 20px;border-radius:8px">{stamp}</div></div>')
    rows = "".join(row(n, s.get("stamp", "NO"), graphics.WALNUT) for n in s["names"])
    if s.get("yes"):
        rows += row(s["yes"], "YES", AMBER)
    return vpage(f"""
<div style="position:absolute;inset:0;{graphics.ledger_background()}"></div>
<div style="position:absolute;left:110px;right:110px;top:270px">
  <div class="lo" style="font-size:54px;font-style:italic;color:{graphics.WALNUT};margin-bottom:20px">{s['title']}</div>
  {rows}
</div>""", PAPER)


def vspec_statement(s):
    fg, sub = (PAPER, AMBER) if s.get("dark") else (graphics.GREEN, graphics.WALNUT)
    bg = INK if s.get("dark") else PAPER
    paper = "" if s.get("dark") else f'<div style="position:absolute;inset:0;{graphics.ledger_background()}"></div>'
    lines = "".join(f'<div class="ab fl" style="font-size:{s.get("size", 120)}px;line-height:1.08;color:{fg}">{x}</div>'
                    for x in s["big"])
    return vpage(f"""{paper}
<div data-fit="{graphics.SHORT_FIT}" style="position:absolute;left:80px;right:80px;top:380px;text-align:center">{lines}
  <div style="width:100%;height:12px;background:{AMBER};margin:44px 0 34px"></div>
  <div class="lo" style="font-size:52px;line-height:1.3;font-style:italic;color:{sub}">{s.get('small', '')}</div>
</div>""", bg)


def vspec_frame(s):
    # the long video's empty picture frame (a person with no usable photo); starts below the date tag and
    # ends above the captions
    stamp = (f'<div class="ab" style="position:absolute;left:50%;top:50%;transform:translate(-50%,-50%) rotate(-8deg);'
             f'font-size:60px;color:{graphics.WALNUT};border:7px solid {graphics.WALNUT};padding:4px 30px;'
             f'border-radius:10px;white-space:nowrap;background:rgba({graphics.BG_RGB},.6)">{s["stamp"]}</div>') if s.get("stamp") else ""
    sub = (f'<div class="lo" style="font-size:36px;color:{graphics.WALNUT};margin-top:6px">{s["sub"]}</div>'
           if s.get("sub") else "")
    return vpage(f"""
<div style="position:absolute;inset:0;{graphics.ledger_background()}"></div>
<div style="position:absolute;left:0;right:0;top:330px;display:flex;flex-direction:column;align-items:center">
  <div style="padding:30px;background:{graphics.WALNUT};box-shadow:0 18px 40px rgba({graphics.DARK_RGB},.35),inset 0 0 0 6px rgba({graphics.ACCENT_RGB},.55)">
    <div style="padding:40px;background:#E6D8BD;box-shadow:inset 0 6px 18px rgba({graphics.DARK_RGB},.35)">
      <div style="position:relative;width:380px;height:420px;background:{PAPER};box-shadow:inset 0 0 0 3px rgba({graphics.TEXT_RGB},.18)">{stamp}</div>
    </div>
  </div>
  <div style="margin-top:36px;padding:16px 50px 18px;background:linear-gradient(#EBC27A,{AMBER} 55%,#B9802C);
       border-radius:6px;box-shadow:0 6px 14px rgba({graphics.DARK_RGB},.3);text-align:center">
    <div class="ab" style="font-size:44px;letter-spacing:.04em;color:{INK}">{s['name'].upper()}</div>{sub}
  </div>
</div>""", PAPER)


def stacked(body, size=48):
    """A card of rows between the date tag and the captions. Sizes inside are in em: the whole block shrinks
    until it is at most VROWS_H tall and no word sticks out of its width."""
    return vpage(f"""
<div style="position:absolute;inset:0;{graphics.ledger_background()}"></div>
<div style="position:absolute;left:80px;right:80px;top:{VROWS_TOP}px;height:{VROWS_H}px;display:flex;
     flex-direction:column;justify-content:center">
  <div id="rows" style="font-size:{size}px">{body}</div>
</div>
<script>
document.body.offsetWidth;
document.fonts.ready.then(() => {{
  const el = document.getElementById('rows');
  let px = {size};
  while (px > 20 && (el.offsetHeight > {VROWS_H} || el.scrollWidth > el.clientWidth)) el.style.fontSize = --px + 'px';
}});
</script>""", PAPER)


def vspec_dates(s):
    rows = "".join(f"""
<div style="display:flex;align-items:baseline;gap:.7em;padding:.45em 0;border-bottom:4px solid {AMBER}">
  <div class="ab" style="font-size:2em;line-height:1;color:{graphics.GREEN};min-width:2.6em;text-align:right;white-space:nowrap">{year}</div>
  <div class="lo" style="font-size:1.1em;line-height:1.2;color:{graphics.WALNUT}">{label}</div>
</div>""" for year, label in s["rows"])
    return stacked(rows)


def vspec_ledger(s):
    # label and value share a line when both fit; otherwise the value goes under its label
    rows = ""
    for i, (label, value) in enumerate(s["rows"]):
        hi = i == s.get("highlight")
        rows += f"""
<div style="display:flex;flex-wrap:wrap;justify-content:space-between;align-items:baseline;column-gap:.8em;
     padding:.4em .5em;border-bottom:3px solid rgba({graphics.TEXT_RGB},.35);{f'background:{graphics.GREEN};' if hi else ''}">
  <div class="ab" style="line-height:1.2;color:{PAPER if hi else graphics.GREEN}">{label.upper()}</div>
  <div class="lo" style="line-height:1.25;font-style:italic;color:{AMBER if hi else graphics.WALNUT}">{value}</div>
</div>"""
    return stacked(f"""
<div class="ab" style="font-size:.85em;line-height:1.2;letter-spacing:.05em;color:{graphics.WALNUT};margin-bottom:.6em">{s['title'].upper()}</div>
<div style="border-top:8px solid {AMBER}">{rows}</div>""")


def vspec_list(s):
    # one column up to five items, then two; the long card's "cols" is for a wide screen, so it isn't used
    cols = 1 if len(s["items"]) <= 5 else 2
    grid = "".join(f'<div class="lo" style="display:flex;align-items:baseline;gap:.5em;line-height:1.2;color:{graphics.WALNUT}">'
                   f'<span class="ab" style="color:{AMBER};font-size:.85em">{i + 1}</span><span>{x}</span></div>'
                   for i, x in enumerate(s["items"]))
    return stacked(f"""
<div class="ab" data-fit="{graphics.SHORT_FIT}" style="font-size:2.9em;line-height:1;color:{graphics.GREEN}">{s['big']}</div>
<div style="height:12px;background:{AMBER};margin:.5em 0 .4em"></div>
<div class="lo" style="line-height:1.25;font-style:italic;color:{graphics.WALNUT}">{s.get('small', '')}</div>
<div style="display:grid;grid-template-columns:repeat({cols},minmax(0,1fr));gap:.45em 1em;margin-top:.8em">{grid}</div>""")


VROWS_TOP, VROWS_H = 345, 690  # below the date tag, above the captions
VSPECS = {"quote": vspec_quote, "names": vspec_names, "statement": vspec_statement, "frame": vspec_frame,
          "dates": vspec_dates, "ledger": vspec_ledger, "list": vspec_list}
VMAX = {"dates": ("rows", 6), "ledger": ("rows", 6), "list": ("items", 10)}  # more than this is too small on a phone
CARD_SPECS = {}  # filled from shorts.json in main()


def card_problems(plan):
    """What would stop this plan's cards from rendering, one line each; empty when they're fine."""
    out, specs = [], plan.get("cards", {})
    for name, spec in specs.items():
        kind = spec.get("type")
        if kind not in VSPECS:
            out.append(f'card "{name}": type "{kind}" can\'t be drawn in a Short (only {", ".join(VSPECS)})')
            continue
        try:
            VSPECS[kind](spec)
        except KeyError as e:
            out.append(f'card "{name}" ({kind}): field {e} is missing')
            continue
        except (TypeError, ValueError, AttributeError) as e:
            out.append(f'card "{name}" ({kind}): a field has the wrong shape ({e})')
            continue
        field, most = VMAX.get(kind, (None, 0))
        if field and len(spec[field]) > most:
            out.append(f'card "{name}" ({kind}): {len(spec[field])} {field}, at most {most} fit in a Short')
    for short in plan["shorts"]:
        for beat in short["beats"]:
            for s in beat["shots"]:
                if "card" in s and s["card"] not in specs and s["card"] not in VCARDS:
                    out.append(f'Short "{short["id"]}": card "{s["card"]}" isn\'t in shorts.json\'s "cards"')
    return out


def shot(lbuild, sbuild, s, frames, uses):
    shots = lbuild / "shots_v"
    shots.mkdir(exist_ok=True)
    if "px" in s:
        src = lbuild / "media" / f"px_{s['px']}.mp4"
        length, need = duration(src), frames / FPS
        # "at" pins the start second; "x" (0 = left edge, 1 = right edge) moves the vertical crop
        start = s["at"] if "at" in s else 0.4 + uses * need
        if start + need > length:
            start = max(0.0, (length - need) / 2) if length > need else 0.0
        avail = length - start
        speed = 1.0 if avail >= need else need / avail
        loop = speed > 1.6
        x = s.get("x", 0.5)
        out = shots / f"px{s['px']}_{digest(start, frames, speed) if x == 0.5 else digest(start, frames, speed, x)}.mp4"
        if not out.exists():
            vf = ("" if speed == 1.0 or loop else f"setpts={speed:.4f}*PTS,") + \
                 (f"scale=-2:{H}:flags=lanczos,crop={W}:{H}:(iw-{W})*{x}:0,fps={FPS},eq=saturation=0.92:contrast=1.03,"
                  "setsar=1,format=yuv420p")
            run(["ffmpeg", "-y", *(["-stream_loop", "-1"] if loop else []), "-ss", f"{start:.2f}", "-i", str(src),
                 "-vf", vf, "-frames:v", str(frames), "-an", *X264, "-preset", "veryfast", "-crf", "17", str(out)])
        return out
    if "photo" in s:
        # "fill": true crops the photo to the full frame (with "x" as for footage) instead of framing it
        fill = s.get("fill")
        src = lbuild / "stills_v" / (f"{s['photo']}_fill{s.get('x', 0.5)}.png" if fill else f"{s['photo']}.png")
        if not src.exists():
            credits = json.loads((lbuild / "media" / "credits.json").read_text())
            plan = json.loads((project(lbuild.name) / "visuals.json").read_text())
            fname = next(k for k, v in credits.items() if v.get("title") == plan["photos"][s["photo"]])
            crop = plan.get("crops", {}).get(s["photo"])
            if fill:
                vertical_fill(lbuild / "media" / fname, src, s.get("x", 0.5), crop)
            else:
                vertical_still(lbuild / "media" / fname, src, crop)
        zoom, zoom_in, key = 1.06, uses % 2 == 0, s["photo"]
    else:
        spec = CARD_SPECS.get(s["card"])
        html = VSPECS[spec["type"]](spec) if spec else VCARDS[s["card"]]()
        src = png(html, sbuild / f"{s['card']}.png", transparent=False)
        zoom, zoom_in, key = 1.03, True, s["card"]
    out = shots / f"{key}_{digest(src.stat().st_mtime, frames, zoom, zoom_in)}.mp4"
    if not out.exists():
        z = f"1+{zoom - 1}*on/{frames}" if zoom_in else f"{zoom}-{zoom - 1}*on/{frames}"
        vf = (f"scale={W * 2}:{H * 2}:flags=lanczos,zoompan=z='{z}':x='iw/2-(iw/zoom/2)':y='ih/2-(ih/zoom/2)'"
              f":d=1:s={W}x{H}:fps={FPS},setsar=1,format=yuv420p")
        run(["ffmpeg", "-y", "-loop", "1", "-framerate", str(FPS), "-i", str(src), "-vf", vf,
             "-frames:v", str(frames), *X264, "-preset", "veryfast", "-crf", "17", str(out)])
    return out


# ---------- captions ----------

def caption_groups(words, max_chars=16, max_words=3):
    groups, cur = [], []
    for w in words:
        text = " ".join(x[2] for x in cur + [w])
        if cur and (len(text) > max_chars or len(cur) >= max_words or w[0] - cur[-1][1] > 0.45):
            groups.append(cur)
            cur = []
        cur.append(w)
        if re.search(r"[.,?!:;]$", w[2]):
            groups.append(cur)
            cur = []
    if cur:
        groups.append(cur)
    return groups


def caption_track(words, total, folder):
    """Transparent caption images plus a concat list that shows each one for its words' duration."""
    font = ImageFont.truetype(str(FONT), 80)
    groups = caption_groups(words)
    folder.mkdir(parents=True, exist_ok=True)
    blank = folder / "blank.png"
    Image.new("RGBA", (W, 300), (0, 0, 0, 0)).save(blank)
    entries, t = [], 0.0
    for i, g in enumerate(groups):
        start = g[0][0]
        end = groups[i + 1][0][0] if i + 1 < len(groups) and groups[i + 1][0][0] - g[-1][1] < 0.45 \
            else g[-1][1] + 0.12
        text = re.sub(r"[,;:]$", "", " ".join(x[2] for x in g)).upper()
        money = re.search(r"\d|BILLION|MILLION|THOUSAND|HUNDRED|DOLLAR", text)
        img = Image.new("RGBA", (W, 300), (0, 0, 0, 0))
        d = ImageDraw.Draw(img)
        # one long word ("thirty-two-thousand-acre") can't be split into groups, so shrink it to fit
        size = 80
        while size > 48 and d.textlength(text, font=ImageFont.truetype(str(FONT), size)) > W - 100:
            size -= 4
        d.text((W // 2, 150), text, font=font if size == 80 else ImageFont.truetype(str(FONT), size), anchor="mm",
               fill=AMBER if money else PAPER, stroke_width=8, stroke_fill=INK)
        path = folder / f"c{i:03d}.png"
        img.save(path)
        if start > t:
            entries.append((blank, start - t))
        entries.append((path, end - start))
        t = end
    entries.append((blank, max(0.1, total - t)))
    listing = folder / "captions.txt"
    lines = [f"file '{p.name}'\nduration {d:.3f}" for p, d in entries] + [f"file '{entries[-1][0].name}'"]
    listing.write_text("\n".join(lines) + "\n")
    return listing


# ---------- assemble ----------

def make(name, short, env):
    lbuild = ROOT / "build" / name
    sbuild = lbuild / "shorts" / short["id"]
    sbuild.mkdir(parents=True, exist_ok=True)
    audio, total, cuts, words = voice(sbuild, short, env)

    frame_cuts = [round(c * FPS) for c in cuts]
    clips, uses = [], {}
    for i, beat in enumerate(short["beats"]):
        frames = frame_cuts[i + 1] - frame_cuts[i]
        n = len(beat["shots"])
        for k, s in enumerate(beat["shots"]):
            f = frames // n + (1 if k < frames % n else 0)
            key = s.get("px") or s.get("photo") or s.get("card")
            clips.append(shot(lbuild, sbuild, s, f, uses.get(key, 0)))
            uses[key] = uses.get(key, 0) + 1

    overlays = [(png(hook_overlay(short["hook_text"], short.get("hook_top", 300)), sbuild / "hook.png"),
                 0.0, min(2.2, cuts[1]))]
    for i, beat in enumerate(short["beats"]):
        a, b = cuts[i], cuts[i + 1]
        if beat.get("tag"):
            overlays.append((png(tag_overlay(beat["tag"]), sbuild / f"tag{i}.png"), a, b))
        nums = beat.get("numbers", [])
        for j, n in enumerate(nums):
            t0 = a + n["from"] * (b - a)
            t1 = a + nums[j + 1]["from"] * (b - a) if j + 1 < len(nums) else b
            overlays.append((png(number_overlay(n["big"], n["small"]), sbuild / f"num{i}_{j}.png"), t0, t1))

    work = Path(tempfile.mkdtemp(prefix="short-"))  # caption files live in a path without spaces
    listing = caption_track(words, total, work)
    cmd = ["ffmpeg", "-y"]
    for c in clips:
        cmd += ["-i", str(c)]
    graph = "".join(f"[{i}:v]" for i in range(len(clips))) + f"concat=n={len(clips)}:v=1:a=0[v0]"
    last, idx = "v0", len(clips)
    for k, (img, t0, t1) in enumerate(overlays):
        cmd += ["-loop", "1", "-framerate", str(FPS), "-t", f"{t1 - t0:.3f}", "-i", str(img)]
        graph += (f";[{idx}:v]format=rgba,fade=t=in:st=0:d=0.25:alpha=1,setpts=PTS-STARTPTS+{t0:.3f}/TB[o{k}];"
                  f"[{last}][o{k}]overlay=eof_action=pass[v{k + 1}]")
        last, idx = f"v{k + 1}", idx + 1
    cmd += ["-f", "concat", "-safe", "0", "-i", str(listing)]
    graph += f";[{idx}:v]format=rgba,fps={FPS}[cap];[{last}][cap]overlay=0:{CAPTION_Y - 150}:eof_action=pass[vid]"
    picture = sbuild / "picture.mp4"
    cmd += ["-filter_complex", graph, "-map", "[vid]", "-frames:v", str(frame_cuts[-1]), *X264,
            "-preset", "medium", "-crf", "19", str(picture)]
    run(cmd)

    music = ROOT / "music" / f"{short['music']['track']}.mp3"
    raw = sbuild / "mix-raw.wav"
    run(["ffmpeg", "-y", "-i", str(audio), "-i", str(music), "-filter_complex",
         "[0:a]aresample=48000,aformat=channel_layouts=stereo[v];"
         f"[1:a]aresample=48000,aformat=channel_layouts=stereo,atrim=start={short['music']['offset']}:duration={total:.3f},"
         f"asetpts=PTS-STARTPTS,afade=t=in:st=0:d=0.3,afade=t=out:st={max(0, total - 1.0):.3f}:d=1.0,"
         f"volume={MUSIC_GAIN_DB}dB[m];[v][m]amix=inputs=2:normalize=0,apad,atrim=duration={total:.3f},"
         "alimiter=limit=0.5:attack=5:release=60:level=false[out]",
         "-map", "[out]", "-c:a", "pcm_s24le", str(raw)])
    mix = loudnorm_two_pass(raw, sbuild / "mix.m4a")

    out_dir = ROOT / "videos" / "shorts"
    out_dir.mkdir(parents=True, exist_ok=True)
    final = out_dir / f"{name}-{short['id']}.mp4"
    run(["ffmpeg", "-y", "-i", str(picture), "-i", str(mix), "-map", "0:v", "-map", "1:a", "-c", "copy",
         "-movflags", "+faststart", "-t", f"{total:.3f}", str(final)])
    shutil.rmtree(work)
    print(f"  {final.relative_to(ROOT)}  {total:.1f}s")
    return final


def main():
    args = [a for a in sys.argv[1:] if a != "--check"]
    name, only = args[0], set(args[1:])
    plan = json.loads((project(name) / "shorts.json").read_text())
    problems = card_problems(plan)  # before any voice is paid for
    if problems:
        print("shorts.json: " + "; ".join(problems))
        sys.exit(BAD_PLAN)
    if "--check" in sys.argv:
        print("shorts.json: cards OK")
        return
    env = load_env(ENV_FILE)
    CARD_SPECS.update(plan.get("cards", {}))
    for short in plan["shorts"]:
        if not only or short["id"] in only:
            make(name, short, env)


if __name__ == "__main__":
    main()
