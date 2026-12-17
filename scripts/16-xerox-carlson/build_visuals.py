#!/usr/bin/env python3
"""Write visuals.json for video 16 (Chester Carlson / Xerox). Cuts are timed to the spoken words, read
from the voice alignment, so re-voicing a segment moves them with it. Run again after any edit or
re-voice: python3 scripts/16-xerox-carlson/build_visuals.py

Carlson has no public-domain photo on Commons, so he is a `frame` card (the channel's pattern for
Feeney, May, Gruen, Rudkin). Visual variety comes from the CC BY Xerox 914 photo and varied Pixabay.
"""
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "tools" / "video"))
from beats import spoken  # noqa: E402

NAME = "16-xerox-carlson"
BUILD = ROOT / "build" / NAME
TIMELINE = json.loads((BUILD / "timeline.json").read_text())
BEATS = {b["id"]: (seg, b) for seg in TIMELINE for b in seg["beats"]}
LEAD = 0.12  # cut just before the word

photos = {
    # the only CC BY photo of a real Xerox 914, Marcin Wichary / Museum of Business History (Commons)
    "nine14": "File:Museumofbusinesshistoryandtechnology (32000832472).jpg",
}

# Pixabay clips, picked from build/16-xerox-carlson/sheets/
COPIER = 197210    # a modern office copier running (the first frame)
OFFICE_BW = 4737   # a black-and-white office interior
OPENOFFICE = 27091  # an open-plan office
DESK = 1046        # hands at a keyboard and a coffee on a desk
HANDS = 2340       # hands at a table, papers and reading glasses
KEYTYPE = 10822    # fingers on a dark keyboard
MOUSE = 3174       # a hand on a white keyboard
LAPTOP = 3160      # a hand on a laptop
PAPER = 170043     # a crumpled paper texture
LAB_MICRO = 262188  # gloved hands and a petri dish under a microscope
LAB_TUBES = 76395  # a rack of test tubes
LAB_BENCH = 262464  # a scientist at lab benches
LAB_TWO = 192281   # two scientists in white coats
PRESS = 174330     # a black type printing press
PRINTER = 34594    # a wide-format printer feeding paper
MONEY = 173613     # sheets of dollar bills on a press
SEATTLE = 176991   # the Seattle skyline at dusk
CAMPUS = 90933     # a green campus lawn and a grand building
CAMPUS2 = 90907    # a grand campus building with columns
TYPEWRITER = 50826  # hands on a vintage typewriter
TYPEKEYS = 1335    # vintage typewriter keys and ink
FACTORY = 265360   # a paper/textile factory line
FACTORY2 = 262484  # a factory worker on a line
CINEMA_PPL = 190117  # people watching in a cinema
CINEMA_INT = 197970  # a cinema interior, empty seats
FILMSTRIP = 5129   # a film strip and projector light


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
    The badge leaves before the first paper card."""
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


def statement(big, small="", size=None, dark=False):
    longest = max(len(x) for x in big)
    spec = {"type": "statement", "big": big, "size": size or min(260, int(2300 / longest)), "small": small}
    if dark:
        spec["dark"] = True
    return spec


def quote(text, who):
    return {"type": "quote", "text": text, "who": who}


def frame(name, sub="", small=""):
    spec = {"type": "frame", "name": name}
    if sub:
        spec["sub"] = sub
    if small:
        spec["small"] = small
    return spec


cards = {
    # hook and turn
    "nos20": statement(["MORE THAN 20", "COMPANIES SAID NO"], "IBM · GE · RCA · Kodak · and more", 150),
    "carlson": frame("Chester Carlson", "1906 – 1968", "no photo of him is in the public domain"),
    # 1. who he was
    "working8": statement(["WORKING AT 8"], "the family's main support by high school · Seattle, 1906", 230),
    "caltech": statement(["CALTECH · 1930"], "a physics degree, and $1,500 in debt", 230),
    "betterway": statement(["THERE HAS TO BE", "A BETTER WAY."], "", 190, dark=True),
    # 2. the idea nobody wanted
    "astoria": statement(["10 · 22 · 38", "ASTORIA"], "the first dry copy in history, recreated", 230),
    # 3. the twenty no's
    "patent": statement(["U.S. PATENT", "2,297,691"], "\"electrophotography\" · granted 1942", 190),
    "nos": statement(["IBM · GE", "RCA · KODAK"], "more than twenty companies · every one said no", 180),
    "problem": statement(["A SOLUTION TO A", "PROBLEM NOBODY HAD."], "", 150, dark=True),
    # 4. someone says maybe
    "xerography": statement(["XEROGRAPHY"], "Greek: dry writing · the new name, 1948", 260),
    # 5. the company that bet everything
    "haloid": statement(["HALOID"], "Rochester, New York · licensed it in 1947 · in Kodak's shadow", 300),
    "names": {"type": "dates", "rows": [["1947", "Haloid licenses it"], ["1958", "Haloid Xerox"],
                                        ["1961", "just Xerox"]]},
    # 6. the 914
    "rented": statement(["RENTED,", "NOT SOLD."], "about $25 a month · plus a few cents a copy", 220),
    "profit": statement(["$243,000,000"], "the Xerox 914 · two-thirds of Xerox revenue · 1965", 220),
    # 7. the money
    "fortune": statement(["~$150,000,000"], "Carlson's Xerox royalties", 230),
    "gave": statement(["$100,000,000+"], "given away · much of it without his name on it", 230),
    "quote_poor": quote("My ambition is to die a poor man.",
                        "Chester Carlson, to his wife (as reported)"),
    "carlson_end": frame("Chester Carlson", "1906 – 1968", "he gave most of it away, and told almost no one"),
    # the end
    "end": statement(["20 SAID NO.", "HE GAVE THE REST AWAY."], "", 120, dark=True),
}

beats = {
    # HOOK: an office copier is the first frame
    "s00b0": beat("s00b0", px(COPIER), ("IBM", px(OFFICE_BW))),
    "s00b1": beat("s00b1", card("nos20"), ("the man who invented it", px(COPIER, at=8))),
    # THE TURN
    "s01b0": beat("s01b0", card("carlson")),
    # 1. WHO HE WAS
    "s02b0": beat("s02b0", px(SEATTLE), ("His father had", px(PAPER)),
                  tag="Chester Carlson · 1906–1968"),
    "s02b1": beat("s02b1", card("working8")),
    "s02b2": beat("s02b2", px(CAMPUS), ("graduated in physics", card("caltech"))),
    "s02b3": beat("s02b3", px(TYPEWRITER), ("The job meant copying", px(PRESS)),
                  ("Carlson had arthritis", px(HANDS))),
    "s02b4": beat("s02b4", card("betterway")),
    # 2. THE IDEA NOBODY WANTED
    "s03b0": beat("s03b0", px(LAB_MICRO), ("He ran the experiments", px(PAPER))),
    "s03b1": beat("s03b1", card("astoria"), ("The powder stuck", px(COPIER, at=4))),
    "s03b2": beat("s03b2", px(PAPER), ("That is still", px(COPIER, at=12))),
    # 3. THE TWENTY NO'S
    "s04b0": beat("s04b0", card("patent"), ("he went looking", px(OFFICE_BW))),
    "s04b1": beat("s04b1", px(OPENOFFICE), ("IBM. General Electric", card("nos"))),
    "s04b2": beat("s04b2", px(PRESS), ("They had carbon paper", px(TYPEKEYS))),
    "s04b3": beat("s04b3", card("problem")),
    # 4. SOMEONE SAYS MAYBE
    "s05b0": beat("s05b0", px(LAB_BENCH), ("Battelle agreed to develop", px(LAB_TWO))),
    "s05b1": beat("s05b1", card("xerography")),
    "s05b2": beat("s05b2", px(COPIER, at=2), ("What it couldn't do", px(FACTORY))),
    # 5. THE COMPANY THAT BET EVERYTHING
    "s06b0": beat("s06b0", px(FACTORY2), ("it made it in the same town", px(FACTORY))),
    "s06b1": beat("s06b1", card("haloid"), ("poured money", px(MONEY))),
    "s06b2": beat("s06b2", card("names")),
    # 6. THE 914
    "s07b0": beat("s07b0", photo("nine14"), ("press a button", px(COPIER))),
    "s07b1": beat("s07b1", card("rented"), ("Xerox was betting", px(COPIER, at=6))),
    "s07b2": beat("s07b2", px(COPIER, at=10), ("The 914 could run", px(PRINTER))),
    "s07b3": beat("s07b3", card("profit"), ("The exact machine", photo("nine14"))),
    # 7. THE MONEY
    "s08b0": beat("s08b0", card("carlson"), ("made Chester Carlson one", px(MONEY))),
    "s08b1": beat("s08b1", card("fortune"), ("He hated it", px(HANDS))),
    "s08b2": beat("s08b2", px(HANDS), ("When Fortune magazine", px(DESK))),
    "s08b3": beat("s08b3", card("gave"), ("the University of Rochester", px(CAMPUS2))),
    "s08b4": beat("s08b4", card("quote_poor")),
    "s08b5": beat("s08b5", px(MOUSE), ("let other companies", px(LAPTOP))),
    # 8. THE END
    "s09b0": beat("s09b0", px(CINEMA_PPL), ("He had a heart attack", px(CINEMA_INT))),
    "s09b1": beat("s09b1", card("carlson_end"), ("so quietly", px(FILMSTRIP))),
    "s09b2": beat("s09b2", card("end"), ("The copier on the wall", px(COPIER, at=14))),
    # CLOSE
    "s10b0": {"shots": [{"card": "close"}]},
}

chapters = {
    "s02": ["1", "The poorest inventor"], "s03": ["2", "The idea nobody wanted"],
    "s04": ["3", "Twenty companies say no"], "s05": ["4", "Someone finally says maybe"],
    "s06": ["5", "The company that bet"], "s07": ["6", "The machine arrives"],
    "s08": ["7", "He gave it away"], "s09": ["8", "The man who refused"],
}

plan = {
    "photos": photos,
    "chapter_total": None,
    "chapters": chapters,
    "youtube_chapters": [["s00", "Intro"]] + [[sid, title] for sid, (_, title) in chapters.items()],
    # no track twice in a row; every section fits inside its 2:00 track (offset + length < 115 s)
    "music": [
        {"segments": ["s00", "s01"], "track": "tension", "offset": 0},
        {"segments": ["s02"], "track": "curious-main", "offset": 0},
        {"segments": ["s03"], "track": "warm-outro", "offset": 0},
        {"segments": ["s04"], "track": "curious-main", "offset": 50},
        {"segments": ["s05"], "track": "triumphant", "offset": 0},
        {"segments": ["s06"], "track": "curious-main", "offset": 0},
        {"segments": ["s07"], "track": "triumphant", "offset": 40},
        {"segments": ["s08"], "track": "curious-main", "offset": 0},
        {"segments": ["s09", "s10"], "track": "warm-outro", "offset": 40},
    ],
    "cards": cards,
    "beats": beats,
}

missing = set(BEATS) - set(beats)
assert not missing, f"no shots for {sorted(missing)}"
# no track twice in a row, and every section fits inside its 2:00 track
starts = {seg["id"]: seg["start"] for seg in TIMELINE}
ends = {seg["id"]: seg["end"] for seg in TIMELINE}
prev = None
for m in plan["music"]:
    assert m["track"] != prev, f"{m['segments']} repeats {prev}"
    prev = m["track"]
    span = ends[m["segments"][-1]] - starts[m["segments"][0]]
    assert m["offset"] + span < 115, f"{m['segments']} runs past its music track ({m['offset'] + span:.0f}s)"
out = Path(__file__).with_name("visuals.json")
out.write_text(json.dumps(plan, indent=1, ensure_ascii=False) + "\n")
print(f"{out}: {len(beats)} beats, {len(cards)} cards, {len(photos)} photos, "
      f"{len({s['px'] for b in beats.values() for s in b['shots'] if 'px' in s})} clips")
