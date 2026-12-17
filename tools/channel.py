"""The channel this folder makes videos for: name, brand colors, fonts, logo. Read from channel.json in the
channel folder (the folder that holds tools/, scripts/, videos/ ...), written by the setup skill.

Every tool imports from here instead of hard-coding a brand, so one engine serves any channel.
Colors have roles, not names:
  background  light "paper" behind full-screen cards
  text        body text on the background
  primary     headlines and big words on the background
  accent      highlights: numbers, rules, chapter numbers
  dark        dark panels, shadows, the badge shade, photo backdrops
"""
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
TOOLS = ROOT / "tools"
CHANNEL_FILE = ROOT / "channel.json"

DEFAULTS = {
    "name": "My Channel",
    "slug": "mychannel",
    "tagline": "",
    "end_card_line": "Subscribe for the next story.",
    "contact": "",
    "colors": {"background": "#F4EFE6", "text": "#3A3A3A", "primary": "#1E2A44", "accent": "#E0A243",
               "dark": "#141414"},
    "fonts": {
        "headline": {"family": "Archivo Black", "fallback": "sans-serif",
                     "ttf": "brandkit/fonts/ArchivoBlack-Regular.ttf"},
        "body": {"family": "Lora", "fallback": "serif"},
        "css": "https://fonts.googleapis.com/css2?family=Archivo+Black"
               "&family=Lora:ital,wght@0,400;0,600;1,400&display=block",
    },
    "logo": "brandkit/logo.png",
}


def load():
    data = json.loads(CHANNEL_FILE.read_text()) if CHANNEL_FILE.exists() else {}
    out = {**DEFAULTS, **data}
    out["colors"] = {**DEFAULTS["colors"], **data.get("colors", {})}
    fonts = data.get("fonts", {})
    out["fonts"] = {"css": fonts.get("css", DEFAULTS["fonts"]["css"]),
                    "headline": {**DEFAULTS["fonts"]["headline"], **fonts.get("headline", {})},
                    "body": {**DEFAULTS["fonts"]["body"], **fonts.get("body", {})}}
    return out


CHANNEL = load()
NAME = CHANNEL["name"]
SLUG = CHANNEL["slug"]


def rgb(hex_color):
    """'#15130F' -> '21,19,15', for rgba() with an alpha."""
    h = hex_color.lstrip("#")
    return ",".join(str(int(h[i:i + 2], 16)) for i in (0, 2, 4))


def user_agent(tool):
    """User-Agent for Wikimedia, Pixabay and archive downloads (Wikimedia asks for a contact)."""
    contact = CHANNEL.get("contact") or "YouTube documentary production"
    return f"{NAME.replace(' ', '')}VideoTools/1.0 ({tool}; {contact})"


def headline_ttf():
    """The headline font as a TTF file, for Pillow captions; None if there isn't one."""
    p = ROOT / CHANNEL["fonts"]["headline"].get("ttf", "")
    return p if p.is_file() else None
