"""Split a video script (scripts/NN-name/script.md) into segments and beats.

A beat is one [ON SCREEN: ...] note plus the narration that follows it, up to the next note or heading.
Segments are the `## ` sections after the first `---`.
"""
import json
import re
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]

# How the voice should say words it tends to get wrong. Applied to narration only, never to the script.
# The channel's own list is channel/pronunciation.json (an ordered object; keys starting with "#" are
# comments), applied in order after these engine-wide ones, so an engine update never loses it.
PRONUNCIATION = {}
_CHANNEL_WORDS = ROOT / "channel" / "pronunciation.json"
if _CHANNEL_WORDS.exists():
    PRONUNCIATION.update({k: v for k, v in json.loads(_CHANNEL_WORDS.read_text()).items() if not k.startswith("#")})


def project(name):
    return ROOT / "scripts" / name


def load(name):
    text = (project(name) / "script.md").read_text()
    body = text.split("\n---\n", 1)[1]
    segments = []
    for block in re.split(r"(?m)^## ", body)[1:]:
        title, _, rest = block.partition("\n")
        title = re.sub(r"\s*\(\d+:\d\d–\d+:\d\d\)", "", title).strip()
        beats = []
        for m in re.finditer(r"\[ON SCREEN:(.*?)\]\s*(.*?)(?=\n\[ON SCREEN:|\Z)", rest, re.S):
            narration = " ".join(line.strip() for line in m.group(2).split("\n")
                                 if line.strip() and line.strip() != "---")
            beats.append({"id": f"s{len(segments):02d}b{len(beats)}",
                          "note": " ".join(m.group(1).split()), "text": narration})
        segments.append({"id": f"s{len(segments):02d}", "title": title, "beats": beats})
    return segments


def spoken(text):
    for written, said in PRONUNCIATION.items():
        text = text.replace(written, said)
    return text
