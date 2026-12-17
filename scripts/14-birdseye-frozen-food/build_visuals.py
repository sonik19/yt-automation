#!/usr/bin/env python3
"""Write visuals.json for video 14. Cuts and number cards are timed to the spoken words, read from the
voice alignment, so re-voicing a segment moves them with it. Run again after any edit or re-voice:
python3 scripts/14-birdseye-frozen-food/build_visuals.py
"""
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "tools" / "video"))
from beats import spoken  # noqa: E402

BUILD = ROOT / "build" / "14-birdseye-frozen-food"
TIMELINE = json.loads((BUILD / "timeline.json").read_text())
BEATS = {b["id"]: (seg, b) for seg in TIMELINE for b in seg["beats"]}
LEAD = 0.12  # cut just before the word

photos = {
    "portrait": "File:Clarence Birdseye 1930.jpg",
    "early": "File:Birdseye-1910-olio1.jpg",
    "patent": "File:US Patent 1773079 (Fig 1).jpg",
}

# Pixabay clips, picked from build/14-birdseye-frozen-food/sheets/
AISLE = 366932    # a bright supermarket aisle, someone walking (the first frame)
STORE = 21117     # a busy grocery checkout
SHELVES = 151     # a produce / grocery market stand
FROST = 7141      # a frozen soap bubble, frost crystals forming
ICEFLAT = 385077  # a frozen, cracked flat of ice
NORTH = 7418      # aerial snowy wilderness at sunrise
SNOWROAD = 192357  # a snow-covered forest road
FISH = 16166      # a school of fish underwater
FACTORY = 262484  # a bright factory conveyor line
TICKER = 204306   # a blue stock ticker
CASH = 208082     # dollar bills falling on black
COUNT = 50622     # hands counting cash
TRAIN = 3178      # a train at a platform
WAR = 138115      # a soldier silhouette against fire
KITCHEN = 11323   # a postwar kitchen with appliances
HEATLAMP = 2818   # a glowing molten-orange heat source
BULB = 11414      # a glowing red filament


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
    "name": statement(["SPLIT IN TWO.", "MISSPELLED."], "his name on the package", 170),
    "turn": {"type": "dates", "rows": [["1924", "the freezer"], ["1929", "the $22M sale"],
                                       ["1930", "the first aisle"], ["today", "$300 billion"]]},
    # 1. the easy part
    "easy": statement(["YOU COULD MAKE IT.", "YOU COULDN'T SELL IT."], "", 108, dark=True),
    # 2. labrador
    "fast": statement(["FREEZE IT FAST."], "slow freezing makes mush; fast freezing doesn't", 150),
    # 3. the machine
    "machine": statement(["THE MACHINE WORKED.", "NO ONE TO SELL TO."], "", 125, dark=True),
    # 4. the $22M exit
    "sold": statement(["$22,000,000"], "1929 · the company and all the patents", 205),
    "rename": statement(["POSTUM → GENERAL FOODS"], "and the product becomes \"Birds Eye\"", 100),
    # 5. inventing the aisle
    "springfield": statement(["18 STORES"], "Springfield, Massachusetts · March 6, 1930", 255),
    "coldchain": statement(["THEY LEASED", "THE COLD CHAIN."], "freezer cases to grocers, railcars to ship it", 150),
    # 6. why it was a hard sell
    "hardsell": statement(["COST MORE.", "NO FREEZER AT HOME."], "through the whole 1930s", 118),
    # 7. what broke it open
    "war": statement(["NOT AN AD.", "A WAR."], "", 230, dark=True),
    "points": statement(["10 vs 16"], "ration points, 1943 · frozen peas vs a can", 300),
    "homes": statement(["1 IN 3 HOMES"], "had a home freezer by the mid-1950s", 180),
    "spend": statement(["~$3 BILLION"], "a year on frozen food · 1959", 200),
    # 8. birdseye never stopped
    "patents": statement(["~300 PATENTS"], "frozen food was just one of them", 190),
    # 9. someone else's result
    "today": statement(["$300 BILLION"], "frozen food, a year, worldwide", 190),
    # the end
    "end": statement(["THE INVENTION WAS HIS.", "THE FORTUNE WASN'T."], "", 102, dark=True),
}

beats = {
    # HOOK: the freezer aisle is the first frame
    "s00b0": beat("s00b0", px(AISLE),
                  numbers=[("twenty-two million", "never got", "$22 MILLION", "1929 · frozen food, sold")]),
    "s00b1": beat("s00b1", photo("portrait"), ("by the time the first", card("name")),
                  tag="Clarence Birdseye · 1886–1956"),
    # THE TURN
    "s01b0": beat("s01b0", card("turn"), ("Everyone tells", px(FISH)), ("Almost nobody", photo("portrait"))),
    # 1. THE EASY PART
    "s02b0": beat("s02b0", px(FROST), ("the freezing itself was basically solved", px(ICEFLAT))),
    "s02b1": beat("s02b1", px(SHELVES), ("No shopper trusted", px(STORE)), ("nobody who wanted it", card("easy"))),
    # 2. LABRADOR
    "s03b0": beat("s03b0", px(NORTH), ("he went to Labrador", px(SNOWROAD))),
    "s03b1": beat("s03b1", px(ICEFLAT), ("The fish froze solid", px(FISH)), ("it still tasted", card("fast")),
                  numbers=[("forty below", "The fish froze", "40 BELOW", "Labrador, Canada")]),
    # 3. THE MACHINE
    "s04b0": beat("s04b0", photo("patent"), tag="Patent 1,773,079 · filed 1927"),
    "s04b1": beat("s04b1", px(FACTORY), ("In 1924, he started a company", photo("patent")),
                  ("nobody was asking yet", card("machine"))),
    # 4. THE $22 MILLION EXIT
    "s05b0": beat("s05b0", card("sold")),
    "s05b1": beat("s05b1", px(TICKER), ("the trucks, the warehouses", px(CASH)),
                  numbers=[("Twenty million of that", "believed to be", "$20 MILLION",
                            "for the patents alone · said to be a record")]),
    "s05b2": beat("s05b2", card("rename"), ("Birdseye himself stayed on", photo("portrait"))),
    # 5. INVENTING THE AISLE
    "s06b0": beat("s06b0", px(SHELVES), ("still no place to sell it", px(STORE))),
    "s06b1": beat("s06b1", card("springfield"), ("Eighteen grocery stores", px(STORE))),
    "s06b2": beat("s06b2", px(FACTORY), ("So General Foods leased the cases", px(TRAIN)),
                  ("actually made frozen food a business", card("coldchain"))),
    # 6. WHY IT WAS A HARD SELL
    "s07b0": beat("s07b0", px(COUNT)),
    "s07b1": beat("s07b1", px(SHELVES), ("frozen meant second-rate", card("hardsell"))),
    # 7. WHAT BROKE IT OPEN
    "s08b0": beat("s08b0", px(WAR), ("It was a war", card("war"))),
    "s08b1": beat("s08b1", px(FACTORY, at=4), ("By 1943", card("points"))),
    "s08b2": beat("s08b2", px(KITCHEN), ("about a third of American homes", card("homes")),
                  ("nearly three billion dollars", card("spend"))),
    # 8. BIRDSEYE NEVER STOPPED
    "s09b0": beat("s09b0", photo("portrait"), ("Off inventing something else", px(HEATLAMP))),
    "s09b1": beat("s09b1", px(HEATLAMP), ("an infrared heat lamp", px(BULB)),
                  ("around three hundred patents", card("patents"))),
    # 9. SOMEONE ELSE'S RESULT
    "s10b0": beat("s10b0", px(AISLE)),
    "s10b1": beat("s10b1", photo("portrait"), ("frozen food is worth more than", card("today")),
                  ("Clarence Birdseye died", photo("portrait"))),
    # THE END
    "s11b0": beat("s11b0", px(AISLE), ("He invented the aisle", card("end"))),
    # CLOSE
    "s12b0": {"shots": [{"card": "close"}]},
}

chapters = {
    "s02": ["1", "The easy part"], "s03": ["2", "A fish froze solid"], "s04": ["3", "The double-belt freezer"],
    "s05": ["4", "He sold in 1929"], "s06": ["5", "Inventing the aisle"], "s07": ["6", "Why nobody bought it"],
    "s08": ["7", "What the war changed"], "s09": ["8", "Three hundred patents"], "s10": ["9", "Someone else got rich"],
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
        {"segments": ["s07"], "track": "tension", "offset": 0},
        {"segments": ["s08"], "track": "triumphant", "offset": 40},
        {"segments": ["s09"], "track": "curious-main", "offset": 50},
        {"segments": ["s10", "s11", "s12"], "track": "warm-outro", "offset": 40},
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
    # the last segment in each music group bounds the track usage
    if seg["id"] == m["segments"][-1]:
        total = sum(s["end"] - s["start"] for s in TIMELINE if s["id"] in m["segments"])
        assert m["offset"] + total < 115, f"{m['segments']} runs past its music track ({m['offset'] + total:.0f}s)"
out = Path(__file__).with_name("visuals.json")
out.write_text(json.dumps(plan, indent=1, ensure_ascii=False) + "\n")
print(f"{out}: {len(beats)} beats, {len(cards)} cards, {len(photos)} photos, "
      f"{len({s['px'] for b in beats.values() for s in b['shots'] if 'px' in s})} clips")
