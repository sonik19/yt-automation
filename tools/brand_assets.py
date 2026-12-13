#!/usr/bin/env python3
"""Build the YouTube branding files for The Dime Story from the approved logo.

Writes to brandkit/youtube/:
  the-dime-story-mark.svg     approved logo, background removed (geometry verified)
  the-dime-story-mark.png     logo mark, transparent, 1024 px tall
  the-dime-story-lockup.png   logo + channel name, transparent
  profile-picture-800.png     800x800 profile picture
  watermark-150.png           150x150 video watermark, transparent outside the circle
  banner-2560x1440.png        channel banner
Each PNG keeps its HTML source next to it, so a layout can be edited and re-rendered.

Usage: python3 tools/brand_assets.py
"""
import os
import subprocess
import sys
from pathlib import Path

from PIL import Image

ROOT = Path(__file__).resolve().parent.parent
SKILL_SCRIPTS = Path.home() / ".claude/skills/higgsfield-brandkit/scripts"
SOURCE_SVG = ROOT / "brandkit/logo/candidate-1-ledger-d.svg"
APPROVED_FINGERPRINT = "cf87948058d4156786d280cd7a65100027905df00404be05908bbe95ded04755"
OUT = ROOT / "brandkit/youtube"
SCREENSHOT = ROOT / "tools/screenshot.sh"

PAPER, WALNUT, GREEN, AMBER = "#F2E8D5", "#4A3426", "#1F3B2D", "#E0A243"
NAME, TAGLINE = "The Dime Story", "The story behind the money."
FONTS = ('<link href="https://fonts.googleapis.com/css2?family=Archivo+Black'
         '&family=Lora&display=block" rel="stylesheet">')

# YouTube banner: 2560x1440 canvas; the strip shown on every device is 1546x423, centered.
BANNER_W, BANNER_H = 2560, 1440
SAFE_TOP, SAFE_BOTTOM = (BANNER_H - 423) // 2, (BANNER_H + 423) // 2


def clean_logo():
    """Remove Recraft's full-canvas background with the brandkit skill's own code."""
    sys.path.insert(0, str(SKILL_SCRIPTS))
    import brandkit
    svg, removed = brandkit.strip_full_canvas_background(brandkit.read_svg(str(SOURCE_SVG)))
    if brandkit.geometry_fingerprint(svg) != APPROVED_FINGERPRINT:
        sys.exit("Logo geometry does not match the approved fingerprint, stopping")
    path = OUT / "the-dime-story-mark.svg"
    path.write_text(svg + "\n")
    print(f"  logo SVG: background removed={removed}, geometry matches approval")
    return path


def render(html, name, width, height, transparent=False):
    page = OUT / f"{name}.html"
    page.write_text(html)
    png = OUT / f"{name}.png"
    env = {**os.environ, **({"TRANSPARENT": "1"} if transparent else {})}
    subprocess.run([str(SCREENSHOT), str(page), str(png), str(width), str(height)],
                   check=True, env=env, stdout=subprocess.DEVNULL)
    return png


def page(body, width, height, background="transparent", script=""):
    return f"""<!doctype html><html><head><meta charset="utf-8">{FONTS}<style>
html,body{{margin:0;width:{width}px;height:{height}px;overflow:hidden;background:{background}}}
.word{{font-family:'Archivo Black',sans-serif;color:{GREEN};line-height:1;white-space:nowrap}}
.tag{{font-family:'Lora',serif;color:{WALNUT};line-height:1.2;white-space:nowrap}}
</style></head><body>{body}<script>{script}</script></body></html>"""


def measure_mark(svg_path):
    """Find the mark's bounding box and its amber bar on a transparent 2048 px render."""
    png = render(page(f'<img src="{svg_path.name}" style="width:2048px;height:2048px;display:block">',
                      2048, 2048), "_measure", 2048, 2048, transparent=True)
    img = Image.open(png).convert("RGBA")
    bbox = img.getchannel("A").getbbox()
    amber = Image.new("L", img.size)
    amber.putdata([255 if a > 200 and abs(r - 224) < 30 and abs(g - 162) < 30 and abs(b - 67) < 30
                   else 0 for r, g, b, a in img.get_flattened_data()])
    abox = amber.getbbox()
    png.unlink()
    (OUT / "_measure.html").unlink()
    x0, y0, x1, y1 = bbox
    h = y1 - y0
    return {"bbox": bbox, "amber_center": ((abox[1] + abox[3]) / 2 - y0) / h,
            "amber_thickness": (abox[3] - abox[1]) / h}


def mark_html(geo, height, element_id="mark"):
    """The approved SVG, cropped to its bounding box and scaled to `height` px (no redrawing)."""
    x0, y0, x1, y1 = geo["bbox"]
    s = height / (y1 - y0)
    return (f'<div id="{element_id}" style="width:{(x1 - x0) * s:.2f}px;height:{height}px;'
            f'overflow:hidden;flex:none"><img src="the-dime-story-mark.svg" style="display:block;'
            f'width:{2048 * s:.2f}px;height:{2048 * s:.2f}px;margin-left:{-x0 * s:.2f}px;'
            f'margin-top:{-y0 * s:.2f}px"></div>')


def centered(inner, width, height, background="transparent"):
    return page(f'<div style="width:{width}px;height:{height}px;display:flex;align-items:center;'
                f'justify-content:center">{inner}</div>', width, height, background)


def build_mark_png(geo):
    x0, y0, x1, y1 = geo["bbox"]
    width = round(1024 * (x1 - x0) / (y1 - y0))
    return render(centered(mark_html(geo, 1024), width, 1024), "the-dime-story-mark", width, 1024,
                  transparent=True)


def build_lockup(geo):
    body = (f'<div style="display:flex;align-items:center;gap:64px;padding:60px">{mark_html(geo, 320)}'
            f'<div class="word" style="font-size:196px">{NAME}</div></div>')
    png = render(page(body, 2600, 440), "the-dime-story-lockup", 2600, 440, transparent=True)
    img = Image.open(png)
    x0, y0, x1, y1 = img.getchannel("A").getbbox()
    pad = 40
    img.crop((x0 - pad, y0 - pad, x1 + pad, y1 + pad)).save(png)
    return png


def build_profile_picture(geo):
    return render(centered(mark_html(geo, 430), 800, 800, PAPER), "profile-picture-800", 800, 800)


def build_watermark(geo):
    inner = (f'<div style="width:150px;height:150px;border-radius:50%;background:{PAPER};display:flex;'
             f'align-items:center;justify-content:center">{mark_html(geo, 82)}</div>')
    return render(centered(inner, 150, 150), "watermark-150", 150, 150, transparent=True)


def build_banner(geo):
    rules = (f"repeating-linear-gradient(to bottom,transparent 0 62px,rgba(74,52,38,.13) 62px 64px)")
    body = f"""
<div style="position:relative;width:{BANNER_W}px;height:{BANNER_H}px;background:{PAPER}">
  <div style="position:absolute;left:0;right:0;top:0;height:{SAFE_TOP - 44}px;background:{rules}"></div>
  <div style="position:absolute;left:0;right:0;top:{SAFE_BOTTOM + 44}px;bottom:0;background:{rules}"></div>
  <div style="position:absolute;left:0;right:0;top:{SAFE_TOP - 44}px;height:3px;background:{WALNUT}"></div>
  <div style="position:absolute;left:0;right:0;top:{SAFE_BOTTOM + 41}px;height:3px;background:{WALNUT}"></div>
  <div id="lockup" style="position:absolute;left:50%;top:50%;transform:translate(-50%,-50%);
       display:flex;align-items:center;gap:52px">
    {mark_html(geo, 214)}
    <div id="text"><div class="word" style="font-size:126px">{NAME}</div>
      <div class="tag" style="font-size:48px;margin-top:16px">{TAGLINE}</div></div>
  </div>
  <div id="lineL" style="position:absolute;left:0;background:{AMBER}"></div>
  <div id="lineR" style="position:absolute;background:{AMBER}"></div>
</div>"""
    # The amber line runs out from the D's own amber bar, with a gap so the logo itself is untouched.
    script = f"""
document.fonts.ready.then(() => {{
  const m = document.getElementById('mark').getBoundingClientRect();
  const t = document.getElementById('text').getBoundingClientRect();
  const th = {geo['amber_thickness']:.5f} * m.height, y = m.top + {geo['amber_center']:.5f} * m.height - th / 2;
  const gap = 56, L = document.getElementById('lineL').style, R = document.getElementById('lineR').style;
  Object.assign(L, {{top: y + 'px', height: th + 'px', width: (m.left - gap) + 'px'}});
  Object.assign(R, {{top: y + 'px', height: th + 'px', left: (t.right + gap) + 'px',
                     width: ({BANNER_W} - t.right - gap) + 'px'}});
}});"""
    return render(page(body, BANNER_W, BANNER_H, PAPER, script), "banner-2560x1440", BANNER_W, BANNER_H)


def main():
    OUT.mkdir(parents=True, exist_ok=True)
    svg = clean_logo()
    geo = measure_mark(svg)
    print(f"  mark bbox {geo['bbox']}, amber bar at {geo['amber_center']:.3f} of its height")
    for png in [build_mark_png(geo), build_lockup(geo), build_profile_picture(geo),
                build_watermark(geo), build_banner(geo)]:
        img = Image.open(png)
        alpha = img.mode == "RGBA" and img.getchannel("A").getextrema()[0] < 255
        print(f"  {png.name:<28} {img.width}x{img.height}  "
              f"{'transparent' if alpha else 'opaque'}  {png.stat().st_size // 1024} KB")


if __name__ == "__main__":
    main()
