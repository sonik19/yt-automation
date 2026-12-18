#!/usr/bin/env python3
"""Render the on-screen graphics for a video from scripts/NAME/visuals.json.

  overlays/badge_<beat>.png      chapter + date tag, top left (transparent)
  overlays/number_<beat>_<i>.png number card, lower center (transparent)
  cards/<name>.png               full-screen cards (turn, hp_split, resistors, close)
  stills/<photo>.png             archival photo on a blurred backdrop, 3840x2160, for slow zooms

Everything uses the brand fonts and colors and is rendered with headless Chrome.

Usage: python3 tools/video/graphics.py 01-accidental-inventions
"""
import json
import os
import subprocess
import sys
from pathlib import Path

from PIL import Image, ImageFilter, ImageOps

sys.path.insert(0, str(Path(__file__).resolve().parent))
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from beats import ROOT, project  # noqa: E402
from channel import CHANNEL, rgb  # noqa: E402

# the channel's colors by role (channel.json); the old names stay because every card uses them:
# PAPER = background, WALNUT = text, GREEN = primary, AMBER = accent, INK = dark
_c = CHANNEL["colors"]
PAPER, WALNUT, GREEN, AMBER, INK = _c["background"], _c["text"], _c["primary"], _c["accent"], _c["dark"]
BG_RGB, TEXT_RGB, PRIMARY_RGB, ACCENT_RGB, DARK_RGB = (rgb(x) for x in (PAPER, WALNUT, GREEN, AMBER, INK))
_f = CHANNEL["fonts"]
FONTS = f'<link href="{_f["css"]}" rel="stylesheet">' if _f.get("css") else ""
HEAD_CSS = f"'{_f['headline']['family']}',{_f['headline']['fallback']}"
BODY_CSS = f"'{_f['body']['family']}',{_f['body']['fallback']}"
BODY_FAMILY = _f["body"]["family"]
SCREENSHOT = ROOT / "tools" / "screenshot.sh"
MARK = ROOT / CHANNEL["logo"]


# Text that has to fit: an element with data-fit="PX" is measured in the real font and shrunk until its
# lines (the .fl elements inside it, or itself) are at most PX wide. All lines shrink together. A line that
# would need less than data-min (default .75) of its size wraps instead, and then only its longest word
# has to fit; data-min="0" never wraps. Text that already fits isn't touched.
FIT_JS = """<script>
document.body.offsetWidth;  // start the font loads, so fonts.ready waits for them
document.fonts.ready.then(() => document.querySelectorAll('[data-fit]').forEach(box => {
  const max = +box.dataset.fit, min = +(box.dataset.min || .75);
  const inner = box.querySelectorAll('.fl'), lines = inner.length ? [...inner] : [box];
  const width = (el, css) => {
    const old = el.style.cssText;
    el.style.cssText += css;
    const r = document.createRange();
    r.selectNodeContents(el);
    const w = r.getBoundingClientRect().width;
    el.style.cssText = old;
    return w;
  };
  const need = lines.map(el => {
    const whole = max / width(el, ';white-space:nowrap');
    if (whole >= min) return {ratio: whole, wrap: false};
    return {ratio: max / width(el, ';white-space:normal;width:min-content'), wrap: true};
  });
  const ratio = Math.min(1, ...need.map(n => n.ratio));
  lines.forEach((el, i) => {
    if (ratio < 1) el.style.fontSize = Math.floor(parseFloat(getComputedStyle(el).fontSize) * ratio) + 'px';
    if (!need[i].wrap) el.style.whiteSpace = 'nowrap';
  });
}));
</script>"""
CARD_FIT, SHORT_FIT = 1640, 920  # widest text on a 1920 px card and a 1080 px Short: room for the slow zoom


def page(body, background="transparent"):
    return f"""<!doctype html><html><head><meta charset="utf-8">{FONTS}<style>
html,body{{margin:0;width:1920px;height:1080px;overflow:hidden;background:{background}}}
.ab{{font-family:{HEAD_CSS}}} .lo{{font-family:{BODY_CSS}}}
</style></head><body>{body}{FIT_JS}</body></html>"""


def render(html, out, transparent=True):
    out.parent.mkdir(parents=True, exist_ok=True)
    src = out.with_suffix(".html")
    src.write_text(html)
    env = {**os.environ, **({"TRANSPARENT": "1"} if transparent else {})}
    subprocess.run([str(SCREENSHOT), str(src), str(out), "1920", "1080"], check=True, env=env,
                   stdout=subprocess.DEVNULL)
    src.unlink()


def badge(chapter, tag, total=10):
    rows = ""
    if chapter:
        num, title = chapter
        of = f'<span style="opacity:.7"> / {total}</span>' if total else ""
        rows += (f'<div class="ab" style="font-size:30px;letter-spacing:.05em;color:{PAPER}">'
                 f'<span style="color:{AMBER}">{num}</span>{of}'
                 f'&nbsp;&nbsp;{title.upper()}</div>')
        rows += f'<div style="width:64px;height:5px;background:{AMBER};margin:14px 0 14px"></div>'
    if tag:
        rows += f'<div class="lo" style="font-size:36px;color:{PAPER}">{tag}</div>'
    shade = ("position:absolute;left:0;top:0;width:1100px;height:420px;"
             f"background:radial-gradient(ellipse at 0 0,rgba({DARK_RGB},.72) 0%,rgba({DARK_RGB},.35) 45%,"
             f"rgba({DARK_RGB},0) 72%)")
    return page(f'<div style="{shade}"></div><div style="position:absolute;left:76px;top:64px;'
                f'text-shadow:0 2px 12px rgba(0,0,0,.55)">{rows}</div>')


def number(big, small):
    return page(f"""
<div style="position:absolute;left:50%;bottom:104px;transform:translateX(-50%);text-align:center;
     background:rgba({DARK_RGB},.88);border-top:7px solid {AMBER};padding:26px 64px 30px;white-space:nowrap">
  <div class="ab" data-fit="{CARD_FIT}" data-min="0" style="font-size:108px;line-height:1;color:{AMBER}">{big}</div>
  <div class="lo" data-fit="{CARD_FIT}" data-min="0" style="font-size:38px;margin-top:14px;color:{PAPER}">{small}</div>
</div>""")


def ledger_background():
    """The full-screen cards' background: plain, or ruled like ledger paper with "paper_lines": true."""
    if not CHANNEL.get("paper_lines"):
        return f"background:{PAPER}"
    return (f"background:{PAPER} repeating-linear-gradient(to bottom,transparent 0 58px,"
            f"rgba({TEXT_RGB},.12) 58px 60px)")


def card_turn():
    items = ["Rubber", "Microwave", "Play-Doh", "Viagra", "Bubble Wrap", "Inkjet", "Aspartame",
             "Pacemaker", "Corn flakes", "Mauve"]
    grid = "".join(f'<div class="lo" style="font-size:34px;color:{WALNUT}"><span class="ab" '
                   f'style="color:{AMBER};font-size:28px">{i + 1}</span>&nbsp; {x}</div>'
                   for i, x in enumerate(items))
    return page(f"""
<div style="position:absolute;inset:0;{ledger_background()}"></div>
<div style="position:absolute;inset:0;display:flex;flex-direction:column;align-items:center;justify-content:center">
  <div class="ab" style="font-size:190px;line-height:1;color:{GREEN}">10 ACCIDENTS</div>
  <div style="width:100%;height:16px;background:{AMBER};margin:34px 0 26px"></div>
  <div class="lo" style="font-size:52px;color:{WALNUT};font-style:italic">that turned into billions</div>
  <div style="display:grid;grid-template-columns:repeat(5,auto);gap:22px 56px;margin-top:64px">{grid}</div>
</div>""", PAPER)


def card_hp():
    def row(label, value, width, color):
        return f"""
<div style="display:flex;align-items:center;gap:40px;margin:34px 0">
  <div class="ab" style="width:400px;text-align:right;font-size:40px;color:{PAPER}">{label}</div>
  <div style="width:{width}px;height:92px;background:{color}"></div>
  <div class="ab" style="font-size:84px;color:{color}">{value}</div>
</div>"""
    scale = 760 / 10.916
    return page(f"""
<div style="position:absolute;inset:0;display:flex;flex-direction:column;justify-content:center;padding-left:120px">
  <div class="lo" style="font-size:40px;color:{PAPER};opacity:.8;margin-left:440px;margin-bottom:20px">
    HP, fiscal year 2025</div>
  {row("HOME PRINTERS", "$1.2B", int(1.153 * scale), PAPER)}
  {row("INK &amp; TONER", "$10.9B", int(10.916 * scale), AMBER)}
</div>""", INK)


def resistor(bands, label, ohms):
    colors = "".join(f'<div style="width:34px;height:100%;background:{c};margin-right:30px"></div>' for c in bands)
    return f"""
<div style="display:flex;flex-direction:column;align-items:center">
  <div style="display:flex;align-items:center">
    <div style="width:170px;height:10px;background:#8a8a8a"></div>
    <div style="width:420px;height:150px;border-radius:70px;background:#D9C7A3;display:flex;align-items:stretch;
         padding-left:80px;box-sizing:border-box;box-shadow:inset 0 -14px 0 rgba(0,0,0,.08)">{colors}
         <div style="width:34px;height:100%;background:#C9A227;margin-left:40px"></div></div>
    <div style="width:170px;height:10px;background:#8a8a8a"></div>
  </div>
  <div class="ab" style="font-size:44px;color:{GREEN};margin-top:40px">{label}</div>
  <div class="lo" style="font-size:36px;color:{WALNUT};margin-top:10px">{ohms}</div>
</div>"""


def card_resistors():
    brown, black, orange, green = "#6B3E26", "#141414", "#E07A1F", "#2E8B3E"
    return page(f"""
<div style="position:absolute;inset:0;{ledger_background()}"></div>
<div style="position:absolute;inset:0;display:flex;flex-direction:column;align-items:center;justify-content:center;gap:90px">
  {resistor([brown, black, orange], "WHAT HE WANTED", "brown · black · orange = 10,000 ohms")}
  {resistor([brown, black, green], "WHAT HE GRABBED", "brown · black · green = 1,000,000 ohms")}
</div>""", PAPER)


def logo_img(height):
    """The channel's logo as an <img>, or nothing when channel.json's logo file isn't there."""
    if not MARK.is_file():
        return ""
    url = "file://" + str(MARK).replace(" ", "%20")
    return f'<img src="{url}" style="height:{height}px">'


def card_close():
    # logo and name sit in the top third: YouTube's end-screen tiles (minimum about a third of the
    # frame wide) go in the empty lower half
    return page(f"""
<div style="position:absolute;inset:0;{ledger_background()}"></div>
<div style="position:absolute;left:0;right:0;top:110px;display:flex;flex-direction:column;align-items:center">
  <div style="display:flex;align-items:center;gap:36px">
    {logo_img(150)}
    <div class="ab" style="font-size:104px;color:{GREEN};white-space:nowrap">{CHANNEL['name']}</div>
  </div>
  <div class="lo" style="font-size:44px;color:{WALNUT};margin-top:28px">{CHANNEL['end_card_line']}</div>
</div>""", PAPER)


CARDS = {"turn": card_turn, "hp_split": card_hp, "resistors": card_resistors, "close": card_close}


# ---------- cards described in visuals.json ("cards": {name: {"type": ..., ...}}) ----------

def on_paper(inner):
    return page(f'<div style="position:absolute;inset:0;{ledger_background()}"></div>'
                f'<div style="position:absolute;inset:0;display:flex;flex-direction:column;align-items:center;'
                f'justify-content:center">{inner}</div>', PAPER)


def spec_quote(s):
    size = 76 if len(s["text"]) < 60 else 60
    return on_paper(f"""
<div style="max-width:1460px;text-align:center">
  <div class="ab" style="font-size:200px;line-height:.6;color:{AMBER};height:110px">&ldquo;</div>
  <div class="lo" style="font-size:{size}px;line-height:1.3;font-style:italic;color:{GREEN}">{s['text']}</div>
  <div style="width:120px;height:7px;background:{AMBER};margin:54px auto 30px"></div>
  <div class="ab" style="font-size:34px;letter-spacing:.06em;color:{WALNUT}">{s['who'].upper()}</div>
</div>""")


def spec_statement(s):
    dark = s.get("dark")
    fg, sub = (PAPER, AMBER) if dark else (GREEN, WALNUT)
    lines = "".join(f'<div class="ab fl" style="font-size:{s.get("size", 150)}px;line-height:1.08;color:{fg}">{x}</div>'
                    for x in s["big"])
    body = f"""
<div data-fit="{CARD_FIT}" style="text-align:center;max-width:{CARD_FIT}px">{lines}
  <div style="width:100%;height:14px;background:{AMBER};margin:44px 0 34px"></div>
  <div class="lo" style="font-size:52px;font-style:italic;color:{sub}">{s.get('small', '')}</div>
</div>"""
    if dark:
        return page(f'<div style="position:absolute;inset:0;display:flex;align-items:center;justify-content:center">'
                    f'{body}</div>', INK)
    return on_paper(body)


def spec_dates(s):
    rows = "".join(f"""
<div style="display:flex;align-items:baseline;gap:56px;padding:26px 0;border-bottom:4px solid {AMBER}">
  <div class="ab" style="font-size:140px;line-height:1;color:{GREEN};width:430px;text-align:right">{year}</div>
  <div class="lo" style="font-size:64px;color:{WALNUT}">{label}</div>
</div>""" for year, label in s["rows"])
    return on_paper(f'<div style="width:1400px">{rows}</div>')


def spec_route(s):
    stops = s["stops"]
    def stop(name, i):
        return (f'<div style="display:flex;flex-direction:column;align-items:center;gap:18px">'
                f'<div style="width:46px;height:46px;border-radius:50%;background:{AMBER if i == 0 else GREEN};'
                f'border:6px solid {PAPER};box-shadow:0 0 0 4px {GREEN}"></div>'
                f'<div class="ab" style="font-size:40px;color:{GREEN};white-space:nowrap">{name.upper()}</div></div>')
    def row(items, offset):
        cells = []
        for i, name in enumerate(items):
            if i:
                cells.append(f'<div class="ab" style="font-size:60px;color:{AMBER};margin-top:-50px">&rarr;</div>')
            cells.append(stop(name, offset + i))
        return f'<div style="display:flex;align-items:center;gap:34px;margin:40px 0">{"".join(cells)}</div>'
    half = (len(stops) + 1) // 2
    return on_paper(f"""
<div class="lo" style="font-size:54px;font-style:italic;color:{WALNUT};margin-bottom:40px">{s['title']}</div>
{row(stops[:half], 0)}
<div class="ab" style="font-size:60px;color:{AMBER};margin:-10px 0">&darr;</div>
{row(stops[half:], half)}""")


def spec_ledger(s):
    rows = ""
    for i, (label, value) in enumerate(s["rows"]):
        hi = i == s.get("highlight")
        rows += f"""
<div style="display:flex;justify-content:space-between;align-items:baseline;padding:22px 30px;
     border-bottom:3px solid rgba({TEXT_RGB},.35);{f'background:{GREEN};' if hi else ''}">
  <div class="ab" style="font-size:54px;color:{PAPER if hi else GREEN}">{label.upper()}</div>
  <div class="lo" style="font-size:52px;font-style:italic;color:{AMBER if hi else WALNUT}">{value}</div>
</div>"""
    return on_paper(f"""
<div style="width:1320px">
  <div class="ab" style="font-size:44px;letter-spacing:.06em;color:{WALNUT};margin-bottom:22px">{s['title'].upper()}</div>
  <div style="border-top:8px solid {AMBER}">{rows}</div>
</div>""")


def spec_bars(s):
    top = max(r["value"] for r in s["rows"])
    rows = ""
    for r in s["rows"]:
        color = AMBER if r.get("accent") else GREEN
        rows += f"""
<div style="display:flex;align-items:center;gap:36px;margin:30px 0">
  <div class="ab" style="width:560px;text-align:right;font-size:42px;color:{WALNUT};white-space:nowrap">{r['label'].upper()}</div>
  <div style="width:{max(24, int(720 * r['value'] / top))}px;height:96px;background:{color}"></div>
  <div class="ab" style="font-size:64px;color:{color};white-space:nowrap">{r['text']}</div>
</div>"""
    note = f'<div class="lo" style="font-size:36px;font-style:italic;color:{WALNUT};margin-top:24px">{s["note"]}</div>' \
        if s.get("note") else ""
    head = f'<div class="ab" style="font-size:72px;color:{GREEN};margin-bottom:30px">{s["title"].upper()}</div>' \
        if s.get("title") else ""
    return on_paper(f'<div style="width:1640px">{head}{rows}{note}</div>')


def spec_names(s):
    def cell(name, stamp, color):
        return f"""
<div style="width:560px;height:220px;display:flex;flex-direction:column;align-items:center;justify-content:center;gap:18px">
  <div class="ab" data-fit="540" data-min="0" style="font-size:{64 if len(name) < 12 else 50}px;color:{GREEN};white-space:nowrap">{name.upper()}</div>
  <div class="ab" style="transform:rotate(-6deg);font-size:46px;color:{color};border:6px solid {color};
       padding:0 22px;border-radius:8px">{stamp}</div>
</div>"""
    grid = "".join(cell(n, s.get("stamp", "NO"), WALNUT) for n in s["names"])
    extra = cell(s["yes"], "YES", AMBER) if s.get("yes") else ""
    return on_paper(f"""
<div class="lo" style="font-size:50px;font-style:italic;color:{WALNUT};margin-bottom:30px">{s['title']}</div>
<div style="display:grid;grid-template-columns:repeat({min(3, len(s["names"]))},560px);gap:10px 20px">{grid}</div>
{f'<div style="margin-top:30px">{extra}</div>' if extra else ''}""")


def spec_curve(s):
    # a learning curve: cost falls as volume grows; the price is set low from day one
    w, h, x0, y0 = 1400, 640, 120, 40
    pts = [(x0 + i * (w - x0 - 40) / 60, y0 + 40 + (h - 160) * (1 - 1 / (1 + i / 9))) for i in range(61)]
    cost = " ".join(f"{x:.0f},{y:.0f}" for x, y in pts)
    price_y = y0 + 40 + (h - 160) * 0.55
    return on_paper(f"""
<div class="ab" style="font-size:72px;color:{GREEN};margin-bottom:24px">{s['title'].upper()}</div>
<svg width="{w}" height="{h}" viewBox="0 0 {w} {h}">
  <line x1="{x0}" y1="{y0}" x2="{x0}" y2="{h - 60}" stroke="{WALNUT}" stroke-width="5"/>
  <line x1="{x0}" y1="{h - 60}" x2="{w - 20}" y2="{h - 60}" stroke="{WALNUT}" stroke-width="5"/>
  <polyline points="{cost}" fill="none" stroke="{GREEN}" stroke-width="12" stroke-linecap="round"/>
  <line x1="{x0}" y1="{price_y:.0f}" x2="{w - 40}" y2="{price_y:.0f}" stroke="{AMBER}" stroke-width="12"
        stroke-dasharray="40 18"/>
  <text x="{x0 + 30}" y="{y0 + 30}" font-family="{BODY_FAMILY}" font-size="40" fill="{GREEN}">cost per chip</text>
  <text x="{w - 520}" y="{price_y - 26:.0f}" font-family="{BODY_FAMILY}" font-size="40" fill="{AMBER}"
        font-style="italic">price, set low from day one</text>
  <text x="{w - 360}" y="{h - 14}" font-family="{BODY_FAMILY}" font-size="36" fill="{WALNUT}">volume &rarr;</text>
</svg>
<div class="lo" style="font-size:44px;font-style:italic;color:{WALNUT};margin-top:16px">{s['small']}</div>""")


def person(color):
    return (f'<div style="display:flex;flex-direction:column;align-items:center">'
            f'<div style="width:40px;height:40px;border-radius:50%;background:{color}"></div>'
            f'<div style="width:70px;height:44px;border-radius:35px 35px 6px 6px;background:{color};margin-top:6px"></div></div>')


def spec_designers(s):
    if not s.get("open"):
        people = "".join(person(PAPER) for _ in range(5))
        return on_paper(f"""
<div style="display:flex;align-items:stretch">
  <div style="width:900px;height:440px;background:{GREEN};display:flex;flex-direction:column;align-items:center;
       justify-content:center;gap:40px">
    <div class="ab" style="font-size:44px;color:{PAPER};letter-spacing:.06em">BIG CHIP COMPANY</div>
    <div style="display:flex;gap:40px">{people}</div>
    <div class="lo" style="font-size:38px;font-style:italic;color:{AMBER}">designers who wanted to leave</div>
  </div>
  <div style="width:70px;background:{WALNUT}"></div>
  <div style="width:300px;display:flex;align-items:center;padding-left:40px">
    <div class="ab" style="font-size:44px;line-height:1.15;color:{WALNUT}">THE COST<br>OF A<br>FACTORY</div></div>
</div>
<div class="lo" style="font-size:46px;font-style:italic;color:{WALNUT};margin-top:56px">{s['small']}</div>""")
    startups = "".join(f"""
<div style="display:flex;align-items:center;gap:26px">
  <div style="width:250px;height:118px;border:5px solid {GREEN};display:flex;align-items:center;justify-content:center;
       gap:20px;background:rgba({PRIMARY_RGB},.06)">{person(GREEN)}<div class="ab" style="font-size:28px;color:{GREEN}">STARTUP</div></div>
  <div style="width:180px;height:8px;background:{AMBER}"></div>
  <div class="ab" style="font-size:44px;color:{AMBER};margin-left:-24px">&#9654;</div>
</div>""" for _ in range(4))
    return on_paper(f"""
<div style="display:flex;align-items:center;gap:20px">
  <div style="display:flex;flex-direction:column;gap:22px">{startups}</div>
  <div style="width:460px;height:560px;background:{GREEN};display:flex;flex-direction:column;align-items:center;
       justify-content:center;gap:20px">
    <div class="ab" style="font-size:64px;color:{PAPER}">{s.get('factory', 'ONE FACTORY')}</div>
    <div class="lo" style="font-size:38px;font-style:italic;color:{AMBER}">makes everyone's chips</div>
  </div>
</div>
<div class="lo" style="font-size:46px;font-style:italic;color:{WALNUT};margin-top:50px">{s['small']}</div>""")


def spec_models(s):
    def box(text, w, h, fill, fg, size=40):
        return (f'<div class="ab" style="width:{w}px;height:{h}px;background:{fill};color:{fg};font-size:{size}px;'
                f'display:flex;align-items:center;justify-content:center">{text}</div>')
    old = "".join(box(x, 420, 120, GREEN, PAPER) for x in ("DESIGN", "MAKE", "SELL"))
    new = "".join(f'<div style="display:flex;align-items:center;gap:14px">{box("DESIGN", 230, 86, "transparent", GREEN, 30).replace("background:transparent", f"border:5px solid {GREEN}")}'
                  f'<div style="width:90px;height:7px;background:{AMBER}"></div></div>' for _ in range(4))
    return on_paper(f"""
<div style="display:flex;gap:150px;align-items:flex-start">
  <div style="display:flex;flex-direction:column;align-items:center">
    <div class="ab" style="font-size:44px;color:{WALNUT};margin-bottom:34px">THE OLD WAY</div>
    <div style="display:flex;flex-direction:column;gap:8px;padding:18px;border:6px solid {WALNUT}">{old}</div>
    <div class="lo" style="font-size:36px;font-style:italic;color:{WALNUT};margin-top:26px">one company does everything</div>
  </div>
  <div style="display:flex;flex-direction:column;align-items:center">
    <div class="ab" style="font-size:44px;color:{AMBER};margin-bottom:34px">CHANG'S WAY</div>
    <div style="display:flex;align-items:center">
      <div style="display:flex;flex-direction:column;gap:20px">{new}</div>
      {box("MAKE<br>ONLY", 260, 440, AMBER, INK, 52)}
    </div>
    <div class="lo" style="font-size:36px;font-style:italic;color:{WALNUT};margin-top:26px">it never competes with its customers</div>
  </div>
</div>""")


def spec_list(s):
    # the list video's "turn" card as data: a big title, an italic line, and the numbered items
    grid = "".join(f'<div class="lo" style="font-size:34px;color:{WALNUT};white-space:nowrap"><span class="ab" '
                   f'style="color:{AMBER};font-size:28px">{i + 1}</span>&nbsp; {x}</div>'
                   for i, x in enumerate(s["items"]))
    return on_paper(f"""
<div class="ab" data-fit="{CARD_FIT}" style="font-size:190px;line-height:1;color:{GREEN}">{s['big']}</div>
<div style="width:100%;height:16px;background:{AMBER};margin:34px 0 26px"></div>
<div class="lo" style="font-size:52px;color:{WALNUT};font-style:italic">{s['small']}</div>
<div style="display:grid;grid-template-columns:repeat({s.get('cols', 5)},auto);gap:22px 56px;margin-top:64px">{grid}</div>""")


def spec_frame(s):
    # a person with no usable photo (video 6: Feeney avoided cameras): an empty picture frame and a name
    # plate; "stamp" lands across the empty mat, "small" is an italic line under the plate
    stamp = (f'<div class="ab" style="position:absolute;left:50%;top:50%;transform:translate(-50%,-50%) rotate(-8deg);'
             f'font-size:52px;color:{WALNUT};border:7px solid {WALNUT};padding:4px 28px;border-radius:10px;'
             f'white-space:nowrap;background:rgba({BG_RGB},.6)">{s["stamp"]}</div>') if s.get("stamp") else ""
    small = (f'<div class="lo" style="font-size:44px;font-style:italic;color:{WALNUT};margin-top:34px">'
             f'{s["small"]}</div>') if s.get("small") else ""
    sub = (f'<div class="lo" style="font-size:34px;color:{WALNUT};margin-top:6px">{s["sub"]}</div>'
           if s.get("sub") else "")
    return on_paper(f"""
<div style="padding:30px;background:{WALNUT};box-shadow:0 18px 40px rgba({DARK_RGB},.35),inset 0 0 0 6px rgba({ACCENT_RGB},.55)">
  <div style="padding:40px;background:#E6D8BD;box-shadow:inset 0 6px 18px rgba({DARK_RGB},.35)">
    <div style="position:relative;width:400px;height:500px;background:{PAPER};
         box-shadow:inset 0 0 0 3px rgba({TEXT_RGB},.18)">{stamp}</div>
  </div>
</div>
<div style="margin-top:38px;padding:16px 50px 18px;background:linear-gradient(#EBC27A,{AMBER} 55%,#B9802C);
     border-radius:6px;box-shadow:0 6px 14px rgba({DARK_RGB},.3);text-align:center">
  <div class="ab" style="font-size:44px;letter-spacing:.04em;color:{INK}">{s['name'].upper()}</div>{sub}
</div>{small}""")


def spec_shelftag(s):
    # a store's shelf tag (video 10): the big price everyone reads and the small per-ounce price under it;
    # "tags" holds one or two, "small" is the italic line under them
    def tag(t):
        return f"""
<div style="width:680px;box-sizing:border-box;background:#FFFDF7;border:6px solid {WALNUT};padding:30px 40px 34px;
     box-shadow:0 14px 30px rgba({DARK_RGB},.25)">
  <div class="ab" style="font-size:38px;color:{WALNUT};white-space:nowrap">{t['name'].upper()}</div>
  <div class="ab" style="font-size:176px;line-height:1.12;color:{GREEN}">{t['price']}</div>
  <div class="ab" style="display:inline-block;font-size:50px;color:{INK};background:{AMBER};padding:8px 22px">{t['unit']}</div>
</div>"""
    return on_paper(f"""
<div style="display:flex;gap:70px">{"".join(tag(t) for t in s["tags"])}</div>
<div class="lo" style="font-size:44px;font-style:italic;color:{WALNUT};margin-top:50px">{s.get('small', '')}</div>""")


CARD_TYPES = {"quote": spec_quote, "statement": spec_statement, "dates": spec_dates, "route": spec_route,
              "ledger": spec_ledger, "bars": spec_bars, "names": spec_names, "curve": spec_curve,
              "designers": spec_designers, "models": spec_models, "list": spec_list, "frame": spec_frame,
              "shelftag": spec_shelftag}


def still(src, out, crop=None):
    """Archival photo framed on a blurred, darkened copy of itself, 3840x2160.
    crop: [left, top, right, bottom] as fractions, e.g. to cut an archive's mount and typed label off a scan."""
    photo = ImageOps.exif_transpose(Image.open(src)).convert("RGB")
    if crop:
        w0, h0 = photo.size
        photo = photo.crop((round(crop[0] * w0), round(crop[1] * h0), round(crop[2] * w0), round(crop[3] * h0)))
    w, h = 3840, 2160
    bg = ImageOps.fit(photo, (w, h)).filter(ImageFilter.GaussianBlur(60))
    bg = Image.blend(bg, Image.new("RGB", (w, h), INK), 0.55)
    # leave room at the top for the chapter badge, even after the slow zoom
    scale = min(1440 / photo.height, 2900 / photo.width)
    fg = photo.resize((int(photo.width * scale), int(photo.height * scale)), Image.LANCZOS)
    framed = ImageOps.expand(fg, border=14, fill=PAPER)
    # sit slightly low so the top-left badge never touches the frame
    bg.paste(framed, ((w - framed.width) // 2, (h - framed.height) // 2 + 80))
    out.parent.mkdir(parents=True, exist_ok=True)
    bg.save(out)


def main():
    name = sys.argv[1]
    only_cards = sys.argv[2:] == ["cards"]  # `graphics.py NAME cards` re-renders just the full-screen cards
    plan = json.loads((project(name) / "visuals.json").read_text())
    build = ROOT / "build" / name
    timeline = json.loads((build / "timeline.json").read_text())
    chapter_of = {b["id"]: plan["chapters"].get(seg["id"]) for seg in timeline for b in seg["beats"]}
    first_in_segment = {seg["beats"][0]["id"] for seg in timeline}
    # list videos number their chapters "3 / 10"; story videos set "chapter_total": null
    total = plan.get("chapter_total", 10)

    for beat_id, beat in ({} if only_cards else plan["beats"]).items():
        chapter, tag = chapter_of.get(beat_id), beat.get("tag")
        # the chapter label shows on the first beat of each item, and on any beat with a date tag
        if tag or (chapter and beat_id in first_in_segment):
            render(badge(chapter, tag, total), build / "overlays" / f"badge_{beat_id}.png")
        for i, n in enumerate(beat.get("numbers", [])):
            render(number(n["big"], n["small"]), build / "overlays" / f"number_{beat_id}_{i}.png")
    specs = plan.get("cards", {})
    for card in {s["card"] for b in plan["beats"].values() for s in b["shots"] if "card" in s}:
        html = CARD_TYPES[specs[card]["type"]](specs[card]) if card in specs else CARDS[card]()
        render(html, build / "cards" / f"{card}.png", transparent=False)
    if only_cards:
        print("cards done")
        return
    credits = json.loads((build / "media" / "credits.json").read_text())
    for key, title in plan["photos"].items():
        fname = next(k for k, v in credits.items() if v.get("title") == title)
        still(build / "media" / fname, build / "stills" / f"{key}.png", plan.get("crops", {}).get(key))
    print("graphics done")


if __name__ == "__main__":
    main()
