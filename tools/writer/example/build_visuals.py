#!/usr/bin/env python3
"""FORMAT EXAMPLE (placeholders, not a real video): write visuals.json for video NN. Cuts and number cards are timed to the spoken words, read from the voice
alignment, so re-voicing a segment moves them with it. Run it again after any edit or re-voice:
python3 scripts/NN-name/build_visuals.py
"""
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "tools" / "video"))
from beats import spoken  # noqa: E402

BUILD = ROOT / "build" / Path(__file__).resolve().parent.name
TIMELINE = json.loads((BUILD / "timeline.json").read_text())
BEATS = {b["id"]: (seg, b) for seg in TIMELINE for b in seg["beats"]}
LEAD = 0.12  # cut just before the word

photos = {
    # key: the Wikimedia Commons file title (PD/CC0/CC BY only; check with tools/video/commons.py)
    "subject": "File:[Subject portrait, 1920].jpg",
    "factory": "File:[The factory, 1930].jpg",
}

# Pixabay clips, picked from build/NN-name/sheets/ (pixabay.py sheet)
OPEN = 123456     # [the opening image]
MONEY = 234567    # [a spread of bills]


def at(beat_id, phrase):
    """Seconds from the start of a beat to where a phrase is spoken."""
    seg, beat = BEATS[beat_id]
    info = json.loads((BUILD / "voice" / f"{seg['id']}.json").read_text())
    text, starts = info["text"], info["alignment"]["character_start_times_seconds"]
    said, i = spoken(phrase), -1
    while True:
        i = text.find(said, i + 1)
        assert i >= 0, f"{beat_id}: {phrase!r} is not spoken in this beat"
        t = seg["start"] + starts[i] - beat["start"]
        if t >= 0:
            return max(0.0, t - LEAD)


def px(video_id, **kw):
    return {"px": video_id, **kw}


def photo(key):
    return {"photo": key}


def card(key):
    return {"card": key}


def beat(beat_id, first, *rest, tag=None, numbers=()):
    """The first shot, then ("phrase", shot) pairs: each shot starts where its phrase is spoken.
    numbers: (first words, last words or None, big, small). The badge leaves before the first paper card."""
    shots, times = [dict(first)], [0.0]
    for phrase, shot in rest:
        shots.append(dict(shot))
        times.append(at(beat_id, phrase))
    for i in range(len(shots) - 1):
        shots[i]["sec"] = round(times[i + 1] - times[i], 2)
    out = {"shots": shots}
    if tag:
        out["tag"] = tag
    first_card = next((i for i, s in enumerate(shots) if "card" in s), None)
    if first_card:
        out["badge_sec"] = round(times[first_card], 2)
    seg, b = BEATS[beat_id]
    length = b["end"] - b["start"]
    if numbers:
        out["numbers"] = []
        for start, end, big, small in numbers:
            n = {"big": big, "small": small, "from": round(at(beat_id, start) / length, 4)}
            if end:
                n["to"] = round(at(beat_id, end) / length, 4)
            out["numbers"].append(n)
    return out


def ledger(title, rows, highlight):
    return {"type": "ledger", "title": title, "highlight": highlight, "rows": rows}


def statement(big, small="", size=None, dark=False):
    longest = max(len(x) for x in big)
    spec = {"type": "statement", "big": big, "size": size or min(260, int(2300 / longest)), "small": small}
    if dark:
        spec["dark"] = True
    return spec



def quote(text, who):
    return {"type": "quote", "text": text, "who": who}


cards = {
    "stake": statement(["$16,000,000,000"], "[what the number is · source, year]", 200),
    "quote_main": quote("[Exact words from the source.]", "[who said it, where, year]"),
    "end": statement(["[THE IDEA THAT RUNS", "THROUGH THE VIDEO.]"], "", 105, dark=True),
    # "close" needs no spec: it is the built-in end card (logo, channel name, end_card_line from channel.json)
}

# one entry per beat in build/NN-name/timeline.json (s00b0, s00b1, ...): the first shot, then
# ("words where the next shot starts", shot) pairs
beats = {
    "s00b0": beat("s00b0", photo("subject"), ("[a phrase in this beat]", px(OPEN, at=2))),
    "s00b1": beat("s00b1", px(MONEY), ("[a phrase]", card("stake")),
                  numbers=[("[first words]", None, "$16B", "[what it is]")]),
    "s01b0": beat("s01b0", photo("factory"), tag="[Place, year]"),
    "s01b1": beat("s01b1", card("quote_main")),
    "s02b0": beat("s02b0", card("end"), ("[a phrase]", card("close"))),
}

chapters = {"s01": ["1", "[Chapter title]"]}

plan = {
    "photos": photos,
    # "crops": {"factory": [left, top, right, bottom]} as fractions, to cut a mount or label off a scan
    "chapter_total": None,
    "chapters": chapters,
    "youtube_chapters": [["s00", "Intro"]] + [[sid, title] for sid, (_, title) in chapters.items()],
    # tracks from music/ (make_music.py); each section must fit inside its 2:00 track
    "music": [
        {"segments": ["s00"], "track": "tension", "offset": 0},
        {"segments": ["s01"], "track": "curious-main", "offset": 0},
        {"segments": ["s02"], "track": "warm-outro", "offset": 40},
    ],
    "cards": cards,
    "beats": beats,
}

missing = set(BEATS) - set(beats)
assert not missing, f"no shots for {sorted(missing)}"
out = Path(__file__).with_name("visuals.json")
out.write_text(json.dumps(plan, indent=1, ensure_ascii=False) + "\n")
print(f"{out}: {len(beats)} beats, {len(cards)} cards, {len(photos)} photos")
