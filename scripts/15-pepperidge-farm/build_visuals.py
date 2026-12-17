#!/usr/bin/env python3
"""Write visuals.json for video 15. Cuts and number cards are timed to the spoken words, read from the
voice alignment, so re-voicing a segment moves them with it. Run again after any edit or re-voice:
python3 scripts/15-pepperidge-farm/build_visuals.py
"""
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "tools" / "video"))
from beats import spoken  # noqa: E402

BUILD = ROOT / "build" / "15-pepperidge-farm"
TIMELINE = json.loads((BUILD / "timeline.json").read_text())
BEATS = {b["id"]: (seg, b) for seg in TIMELINE for b in seg["beats"]}
LEAD = 0.12  # cut just before the word

# No usable public-domain photo of Margaret Rudkin exists on Commons, so she is a `frame` card and
# everything else is Pixabay footage. Products (bread, cookies, crackers) are stock, not archival.
photos = {}

# Pixabay clips, picked from the search cache (scripts/15-pepperidge-farm/_pick.py)
LOAF = 14239      # a loaf of bread sliced on a wooden board (the first frame + the closing callback)
BREAD2 = 63066    # rustic bread, sliced on a wooden table
DOUGH = 42040     # a baker kneading dough by hand
MILL = 784        # a historic windmill, grain and flour sacks (the stone-ground recipe)
WHEAT = 17285     # a golden wheat field swaying
TREE = 23881      # an autumn tree in gold and orange (the pepperidge / black tupelo)
AUTUMN = 242945   # fall trees and foliage (the Connecticut countryside)
NYC = 1044        # black-and-white Manhattan street, 1930s feel (the Depression)
CROWD = 6387      # a black-and-white crowd of pedestrians, overhead (the Depression)
GROCERY = 151     # an old market stall, a vendor and a customer
MARKET = 4730     # an indoor food market with shoppers
STREET = 2121     # shoppers and department-store windows, time lapse
COUNT = 50622     # hands counting dollar bills (money tight)
FACTORY = 88221   # loaves on a bakery conveyor belt (the factory)
TV = 29483        # a vintage CRT television, warm light
MILK = 129723     # milk pouring into a glass
BUTTER = 72930    # butter melting in a pan
HONEY = 39117     # honey pouring into a jar
AIRPLANE = 995    # an airplane window over the clouds (the Europe trip)
COOKIES = 153817  # elegant French macarons on a display (the Distinctive cookies)
CRACKER = 35577   # small golden ring biscuits falling (the Goldfish)
AISLE = 47600     # a supermarket aisle, shelves and price tags (the mass-market irony)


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


def statement(big, small="", size=None, dark=False):
    longest = max(len(x) for x in big)
    spec = {"type": "statement", "big": big, "size": size or min(260, int(2300 / longest)), "small": small}
    if dark:
        spec["dark"] = True
    return spec


cards = {
    # hook and turn
    "depression": statement(["THE GREAT", "DEPRESSION"], "1937 · the worst economy the country had ever seen", 150),
    "turn": {"type": "dates", "rows": [["1937", "one loaf"], ["1939", "national"],
                                       ["1961", "$28 million"], ["today", "in every aisle"]]},
    # 1. one loaf, 1937
    "pepperidge": statement(["PEPPERIDGE", "FARM"], "the name of a tree on her farm · a black tupelo", 175),
    # 2. the price
    "opposite": statement(["SHE DID", "THE OPPOSITE."], "everyone else cut prices · she raised hers", 185, dark=True),
    # 3. the break
    "digest": statement(["READER'S DIGEST", "DECEMBER 1939"], "\"Bread deLuxe\" · orders from across the US and Canada", 140),
    "factory40": statement(["1940 · FIRST FACTORY"], "Norwalk, Connecticut · about 50,000 loaves a week", 150),
    # 4. why expensive worked
    "product": statement(["THE PRICE WAS", "THE PRODUCT."], "", 150, dark=True),
    # 5 and the end: Margaret Rudkin, no public-domain photo
    "rudkin": {"type": "frame", "name": "Margaret Rudkin", "sub": "1897 – 1967",
               "small": "no public-domain photograph survives"},
    # 6. the cookies and the fish
    "distinctive": statement(["BRUSSELS · 1955"], "the \"Distinctive\" cookies · the Milano", 185),
    "goldfish": statement(["SWITZERLAND, 1958", "→ AMERICA, 1962"], "the Goldfish · licensed from a Swiss baker", 130),
    # 7. the sale, 1961
    "sale": statement(["$28.2 MILLION"], "Campbell Soup buys Pepperidge Farm · 1961", 200),
    "firstwoman": statement(["FIRST WOMAN", "ON THE BOARD"], "Campbell Soup Company · 1961", 150),
    # 8. the irony
    "billions": statement(["70 BILLION+"], "Goldfish baked a year · by one count", 230),
    # the end
    "end": statement(["SHE BET YOU'D PAY MORE.", "SHE WAS RIGHT."], "", 105, dark=True),
}

beats = {
    # HOOK: a loaf of bread is the first frame
    "s00b0": beat("s00b0", px(LOAF),
                  numbers=[("a dime", "Hers cost", "10¢", "ordinary bread, 1937"),
                           ("twenty-five cents", None, "25¢", "Pepperidge Farm bread")]),
    "s00b1": beat("s00b1", card("depression"), ("So why did the priciest", px(LOAF, at=4))),
    # THE TURN
    "s01b0": beat("s01b0", card("turn"), ("The Goldfish, the Milano", px(CRACKER)),
                  ("By the end", px(LOAF, at=2))),
    # 1. ONE LOAF, 1937
    "s02b0": beat("s02b0", px(AUTUMN), tag="Margaret Rudkin · 1897–1967"),
    "s02b1": beat("s02b1", px(MILL), ("stone-ground whole wheat", px(HONEY)), ("He asked her to bake", px(DOUGH))),
    "s02b2": beat("s02b2", px(TREE), ("That's where the name", card("pepperidge")), ("And then the Depression", px(NYC))),
    # 2. THE PRICE
    "s03b0": beat("s03b0", px(BREAD2),
                  numbers=[("ten cents", "Rudkin priced", "10¢", "ordinary bread"),
                           ("twenty-five", None, "25¢", "Pepperidge Farm bread · 1937")]),
    "s03b1": beat("s03b1", px(GROCERY), ("Money was tight", px(COUNT))),
    "s03b2": beat("s03b2", px(DOUGH), ("And that's the part", card("opposite"))),
    # 3. THE BREAK
    "s04b0": beat("s04b0", px(MARKET), ("Then a specialty grocer", px(STREET))),
    "s04b1": beat("s04b1", px(BREAD2, at=5), ("Reader's Digest ran", card("digest")), ("Orders came in", px(STREET, at=10))),
    "s04b2": beat("s04b2", px(FACTORY), ("she moved into her first real factory", card("factory40")),
                  ("until the company was making", px(FACTORY, at=4))),
    # 4. WHY EXPENSIVE WORKED
    "s05b0": beat("s05b0", px(WHEAT)),
    "s05b1": beat("s05b1", px(BUTTER), ("Rudkin was never selling", px(LOAF, at=8)),
                  ("A high price, done on purpose", card("product"))),
    # 5. THE WOMAN WAS THE BRAND
    "s06b0": beat("s06b0", card("rudkin"), ("Her own name was on the bag", px(BREAD2, at=8))),
    "s06b1": beat("s06b1", px(TV), ("One magazine would later", card("rudkin"))),
    # 6. THE COOKIES AND THE FISH
    "s07b0": beat("s07b0", px(AIRPLANE)),
    "s07b1": beat("s07b1", px(COOKIES), ("That became Pepperidge Farm's", card("distinctive")),
                  ("Same idea as the bread", px(COOKIES, at=4))),
    "s07b2": beat("s07b2", px(CRACKER), ("A Swiss baker named", card("goldfish")), ("You know it as the Goldfish", px(CRACKER, at=3))),
    # 7. THE SALE, 1961
    "s08b0": beat("s08b0", px(FACTORY, at=6), ("Campbell's bought Pepperidge Farm", card("sale"))),
    "s08b1": beat("s08b1", card("firstwoman"), ("Two years later, in 1963", px(BREAD2, at=3)),
                  ("The housewife whose bread", px(LOAF, at=4))),
    # 8. THE IRONY
    "s09b0": beat("s09b0", px(AISLE)),
    "s09b1": beat("s09b1", px(FACTORY), ("Today it bakes Goldfish", card("billions")), ("The brand that won", px(AISLE, at=8))),
    # THE END
    "s10b0": beat("s10b0", card("rudkin"), ("By then the little kitchen", px(STREET, at=4))),
    "s10b1": beat("s10b1", px(LOAF), ("She built Pepperidge Farm proving", card("end")),
                  ("And the next time you pay", px(LOAF, at=10))),
    # CLOSE
    "s11b0": {"shots": [{"card": "close"}]},
}

chapters = {
    "s02": ["1", "One loaf, 1937"], "s03": ["2", "The 25-cent bread"], "s04": ["3", "It goes national"],
    "s05": ["4", "Why the price won"], "s06": ["5", "She was the brand"], "s07": ["6", "Cookies and Goldfish"],
    "s08": ["7", "The 1961 sale"], "s09": ["8", "The irony"],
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
        {"segments": ["s04"], "track": "curious-main", "offset": 40},
        {"segments": ["s05"], "track": "triumphant", "offset": 0},
        {"segments": ["s06"], "track": "curious-main", "offset": 0},
        {"segments": ["s07"], "track": "tension", "offset": 0},
        {"segments": ["s08"], "track": "triumphant", "offset": 40},
        {"segments": ["s09"], "track": "curious-main", "offset": 0},
        {"segments": ["s10", "s11"], "track": "warm-outro", "offset": 40},
    ],
    "cards": cards,
    "beats": beats,
}

missing = set(BEATS) - set(beats)
assert not missing, f"no shots for {sorted(missing)}"
by_seg = {}
for m in plan["music"]:
    for sid in m["segments"]:
        by_seg[sid] = m
for seg in TIMELINE:
    m = by_seg[seg["id"]]
    if seg["id"] == m["segments"][-1]:
        total = sum(s["end"] - s["start"] for s in TIMELINE if s["id"] in m["segments"])
        assert m["offset"] + total < 115, f"{m['segments']} runs past its music track ({m['offset'] + total:.0f}s)"
out = Path(__file__).with_name("visuals.json")
out.write_text(json.dumps(plan, indent=1, ensure_ascii=False) + "\n")
print(f"{out}: {len(beats)} beats, {len(cards)} cards, {len(photos)} photos, "
      f"{len({s['px'] for b in beats.values() for s in b['shots'] if 'px' in s})} clips")
