#!/usr/bin/env python3
"""Write visuals.json for video 13. Cuts and number cards are timed to the spoken words, read from the voice
alignment, so re-voicing a segment moves them with it. Run it again after any edit or re-voice:
python3 scripts/13-mclean-containers/build_visuals.py
"""
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "tools" / "video"))
from beats import spoken  # noqa: E402

BUILD = ROOT / "build" / "13-mclean-containers"
TIMELINE = json.loads((BUILD / "timeline.json").read_text())
BEATS = {b["id"]: (seg, b) for seg in TIMELINE for b in seg["beats"]}
LEAD = 0.12  # cut just before the word

photos = {
    "ideal": "File:Ideal X.jpg",
    "tanker": "File:Type T2-SE-A1 tanker Hat Creek underway at sea on 16 August 1943.jpg",
    "cotton": "File:African-American longshore men and bales of cotton on the dock, by Havens..jpg",
    "cotton2": "File:Men rolling large cotton bales down a ramp from the steamship NATCHEZE to the docks, New Orleans, December 10, 1903 (TRANSPORT 954).jpg",
    "ship": "File:The Sea Land Container ship SS \"Raphael Semmes\" arrives at Newport.jpg",
    "vietnam": "File:35-foot Sea-land containers being offloaded from a ship in Da Nang.jpg",
    "crane": "File:Gantry crane lifts a Sea-Land container at Da Nang.jpg",
    "later": "File:Sea-Land Performance Port of Rotterdam 11-Feb-2006.jpg",
}

# Pixabay clips, picked from build/13-mclean-containers/sheets/
CONT_DUSK = 23232   # aerial container port + highway at dusk (the first frame)
YARD = 23008        # aerial container yard, stacks
YARD2 = 141044      # another container yard aerial
LIFT = 141056       # a reach-stacker lifting a container
SPREAD = 23215      # a crane spreader lowering onto containers
TERMINAL = 29021    # a straddle carrier at a modern terminal
IDLE = 237249       # a cargo ship idle on calm water at dawn
BUSY = 23544        # a busy container terminal with cranes at dusk
OCEAN = 11011       # open ocean, sun, ships on the horizon
HAPAG = 216619      # a container ship with a tug, under way
WAKE = 32052        # a ship under way, seen from above, wake
TRUCK_OLD = 217279  # an old truck in a field
DEPOT = 143479      # an aerial truck depot, trailers
HIGHWAY = 8359      # an empty foggy highway
REFINERY = 79634    # a refinery lit up at night
STACKS = 67364      # smokestacks against dramatic clouds
VALVE = 43629       # a pipeline valve, close-up
SUNSET = 201308     # sunset over the water
# reused generic stock, proven in earlier videos
TICKER = 204306     # a blue stock ticker
FALL = 33805        # a red falling chart
MONEY = 198751      # a spread of dollar bills
PAPERS = 13477      # a form and a pen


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


def quote(text, who):
    return {"type": "quote", "text": text, "who": who}


cards = {
    # hook and turn
    "nov1986": statement(["NOVEMBER 1986"], "United States Lines files for bankruptcy", 170),
    "turn": {"type": "dates", "rows": [["1937", "the pier"], ["1956", "the box"],
                                       ["1969", "he sells"], ["1986", "bankrupt"]]},
    # 1. THE PIER
    "hoboken": statement(["HOBOKEN", "1937"], "a day waiting on the pier", 170),
    "trailer": statement(["WHY NOT LIFT THE", "WHOLE TRAILER?"], "", 150),
    # 2. THE BOX
    "byhand": statement(["BEFORE 1956", "LOADED BY HAND"], "break-bulk cargo", 150),
    "allin": statement(["1955", "ALL IN"], "he leaves trucking to buy ships", 220),
    "idealx": statement(["IDEAL X"], "Port Newark → Houston · April 26, 1956", 260),
    "cost": statement(["$5.83 → 16¢"], "to load one ton of cargo, the old way vs. the box", 220),
    "thirtysix": statement(["36× CHEAPER"], "to load a ship", 260, dark=True),
    # 3. THE BOX WINS
    "sealand": statement(["SEA-LAND"], "McLean's container line", 300),
    # 4. SELLING AT THE TOP
    "reynolds": statement(["$530 MILLION"], "R.J. Reynolds buys Sea-Land · 1969", 220),
    "onesixty": statement(["$160 MILLION"], "to Malcom McLean, personally", 220),
    "forbes": statement(["$400,000,000"], "Forbes 400 · the first list · 1982", 220),
    "frame": {"type": "frame", "name": "Malcom McLean", "stamp": "NO PHOTO", "sub": "1913–2001"},
    # 5. THE SECOND BET
    "oilshocks": statement(["THE 1970s", "OIL SHOCKS"], "1973 and 1979", 170),
    "buysagain": statement(["1978", "HE BUYS A", "SHIPPING LINE AGAIN"], "United States Lines", 150),
    "roundworld": statement(["SLOW · THRIFTY", "AROUND THE WORLD"], "the whole bet: oil stays dear", 150),
    # 6. OIL COLLAPSES
    "oilcrash": statement(["1985–86", "OIL CRASHES"], "the price fell by more than half", 170),
    "typo": statement(["$92,885,000"], "typed into a 1986 contract as $92,885", 200),
    "windfall": quote("Equity, we believe, abhors a windfall.",
                      "the U.S. Court of Appeals, Second Circuit, 1989"),
    "bankrupt": statement(["NOV 24, 1986", "CHAPTER 11"], "United States Lines · ~$1.3 billion owed", 170),
    # 7. WHERE THE SHIPS WENT
    "arrested": statement(["ARRESTED", "SINGAPORE · HONG KONG"], "Econships seized · 1986–87", 150),
    "sealand_bought": statement(["SOLD TO SEA-LAND."], "the company McLean founded, and sold", 150, dark=True),
    "fraction": statement(["~$47 MILLION"], "to build each · sold for a fraction of that", 220),
    # 8. HE DIDN'T STOP
    "trailerbridge": statement(["1991", "TRAILER BRIDGE"], "another shipping line, in his late seventies", 170),
    "horns": statement(["THEY SOUNDED", "THEIR HORNS."], "container ships worldwide · May 30, 2001", 150, dark=True),
    # the end
    "end": statement(["HE BET IT ALL.", "TWICE."], "", 150, dark=True),
}

beats = {
    # HOOK: a container port at dusk is the first frame
    "s00b0": beat("s00b0", px(CONT_DUSK), ("Almost everything you own", px(YARD))),
    "s00b1": beat("s00b1", card("nov1986"), ("his company filed", px(IDLE)),
                  numbers=[("one point three billion", None, "$1.3 BILLION", "the company's debt · 1986")]),
    # THE TURN
    "s01b0": beat("s01b0", card("turn"), ("He beat the cost", px(BUSY)), ("The first time", px(IDLE, at=6))),
    # 1. THE PIER
    "s02b0": beat("s02b0", photo("cotton"), ("he drove a load", card("hoboken"))),
    "s02b1": beat("s02b1", photo("cotton2")),
    "s02b2": beat("s02b2", card("trailer")),
    "s02b3": beat("s02b3", px(TRUCK_OLD), ("By the 1950s", px(DEPOT)), ("But he never let go", px(HIGHWAY)),
                  numbers=[("one used truck back in 1935", "By the 1950s", "1935", "one used truck")]),
    # 2. THE BOX
    "s03b0": beat("s03b0", photo("cotton"), ("Sacks, barrels and crates", card("byhand"))),
    "s03b1": beat("s03b1", px(LIFT), ("lift the boxes straight", px(SPREAD)), ("But there was a rule", px(YARD, at=4))),
    "s03b2": beat("s03b2", card("allin"), ("borrowed about twenty-two", photo("tanker")),
                  ("He was betting everything", px(IDLE)), tag="a WWII T-2 tanker, the kind McLean bought",
                  numbers=[("twenty-two million", "and bought a steamship", "$22 MILLION", "borrowed to buy ships · 1955")]),
    "s03b3": beat("s03b3", photo("ideal"), ("with fifty-eight steel boxes", card("idealx")), tag="the Ideal X, 1956",
                  numbers=[("fifty-eight steel boxes", None, "58 BOXES", "Newark → Houston · 1956")]),
    "s03b4": beat("s03b4", px(SPREAD, at=4), ("McLean's own people", card("cost")),
                  ("roughly thirty-six times cheaper", card("thirtysix"))),
    # 3. THE BOX WINS
    "s04b0": beat("s04b0", card("sealand"), ("within a few years", photo("ship")),
                  ("he let the rest of the industry", photo("crane")), tag="the Sea-Land ship SS Raphael Semmes"),
    "s04b1": beat("s04b1", photo("vietnam"), ("By the late nineteen-sixties", px(OCEAN)),
                  tag="Sea-Land in Da Nang, Vietnam",
                  numbers=[("about forty percent", None, "40%", "of Sea-Land's revenue · 1968–69")]),
    "s04b2": beat("s04b2", px(HAPAG), ("stop in Japan", px(YARD2)), ("The container was quietly", px(CONT_DUSK, at=4))),
    # 4. SELLING AT THE TOP
    "s05b0": beat("s05b0", px(TICKER), ("bought Sea-Land", card("reynolds")),
                  ("personally walked away", card("onesixty"))),
    "s05b1": beat("s05b1", px(MONEY), ("its very first list", card("forbes")),
                  ("He had done what almost nobody", px(CONT_DUSK, at=8))),
    "s05b2": beat("s05b2", card("frame"), ("He didn't stop", px(IDLE, at=10))),
    # 5. THE SECOND BET
    "s06b0": beat("s06b0", card("oilshocks"), ("Two oil shocks", px(REFINERY)), ("fuel is most of what", px(STACKS))),
    "s06b1": beat("s06b1", card("buysagain"), ("And then he built", px(WAKE))),
    "s06b2": beat("s06b2", px(HAPAG, at=6), ("the largest, most fuel-efficient", px(WAKE, at=4)),
                  numbers=[("about four thousand four hundred", "They were called Econships", "4,400 EACH", "standard containers"),
                           ("five hundred and seventy million", None, "$570 MILLION", "12 Econships · court record")]),
    "s06b3": beat("s06b3", px(OCEAN), ("It was the biggest bet", card("roundworld"))),
    # 6. OIL COLLAPSES
    "s07b0": beat("s07b0", card("oilcrash"), ("It fell by more than half", px(FALL)),
                  ("every assumption", px(WAKE, at=8))),
    "s07b1": beat("s07b1", px(BUSY, at=4), ("Freight rates were falling", px(FALL, at=3)),
                  ("the wrong ships", px(IDLE))),
    "s07b2": beat("s07b2", px(PAPERS), ("was accidentally typed", card("typo")),
                  ("Equity, they wrote", card("windfall"))),
    "s07b3": beat("s07b3", px(IDLE, at=12), ("United States Lines filed", card("bankrupt"))),
    # 7. WHERE THE SHIPS WENT
    "s08b0": beat("s08b0", px(HAPAG, at=10), ("Some were seized", card("arrested")),
                  ("Then they were auctioned", px(IDLE, at=4))),
    "s08b1": beat("s08b1", photo("later"), ("now owned the ships", card("sealand_bought")),
                  ("by one account", card("fraction")), tag="a Sea-Land container ship"),
    "s08b2": beat("s08b2", px(TERMINAL), ("The man who invented it", px(IDLE, at=16))),
    # 8. HE DIDN'T STOP
    "s09b0": beat("s09b0", px(WAKE), ("started yet another", card("trailerbridge"))),
    "s09b1": beat("s09b1", card("frame")),
    "s09b2": beat("s09b2", px(OCEAN), ("sounded their horns", card("horns")), ("A salute for a man", px(SUNSET))),
    # THE END
    "s10b0": beat("s10b0", photo("ideal"), ("Both times, he bet", px(TERMINAL, at=6)),
                  ("The oil bet took", px(SUNSET, at=4))),
    "s10b1": beat("s10b1", px(CONT_DUSK), ("being right once", card("end"))),
    # CLOSE
    "s11b0": {"shots": [{"card": "close"}]},
}

chapters = {
    "s02": ["1", "A day on the pier"], "s03": ["2", "The box that works"],
    "s04": ["3", "The container takes over"], "s05": ["4", "He cashes out on top"],
    "s06": ["5", "The second bet: oil"], "s07": ["6", "Oil crashes, he's broke"],
    "s08": ["7", "Where the ships went"], "s09": ["8", "A worldwide salute"],
}

plan = {
    "photos": photos,
    # the Ideal X is a line drawing of the whole ship; crop (left,top,right,bottom) to the full-width
    # ship, trimming the white above the masts and below the hull (it letterboxes in a 16:9 frame)
    "crops": {"ideal": [0.0, 0.11, 1.0, 0.84]},
    "chapter_total": None,
    "chapters": chapters,
    "youtube_chapters": [["s00", "Intro"]] + [[sid, title] for sid, (_, title) in chapters.items()],
    # no track twice in a row; every section fits inside its 2:00 track (offset + length < 115 s)
    "music": [
        {"segments": ["s00", "s01"], "track": "tension", "offset": 0},
        {"segments": ["s02"], "track": "curious-main", "offset": 0},
        {"segments": ["s03"], "track": "triumphant", "offset": 0},
        {"segments": ["s04"], "track": "curious-main", "offset": 55},
        {"segments": ["s05"], "track": "triumphant", "offset": 40},
        {"segments": ["s06"], "track": "tension", "offset": 40},
        {"segments": ["s07"], "track": "curious-main", "offset": 0},
        {"segments": ["s08"], "track": "warm-outro", "offset": 0},
        {"segments": ["s09"], "track": "triumphant", "offset": 0},
        {"segments": ["s10", "s11"], "track": "warm-outro", "offset": 40},
    ],
    "cards": cards,
    "beats": beats,
}

missing = set(BEATS) - set(beats)
assert not missing, f"no shots for {sorted(missing)}"
for entry in plan["music"]:
    length = max(next(s for s in TIMELINE if s["id"] == sid)["end"] for sid in entry["segments"]) \
        - min(next(s for s in TIMELINE if s["id"] == sid)["start"] for sid in entry["segments"])
    assert entry["offset"] + length < 115, f"{entry['segments']} runs past its music track"
for a, b in zip(plan["music"], plan["music"][1:]):
    assert a["track"] != b["track"], f"{a['track']} twice in a row"
out = Path(__file__).with_name("visuals.json")
out.write_text(json.dumps(plan, indent=1, ensure_ascii=False) + "\n")
print(f"{out}: {len(beats)} beats, {len(cards)} cards, {len(photos)} photos, "
      f"{len({s['px'] for b in beats.values() for s in b['shots'] if 'px' in s})} clips")
