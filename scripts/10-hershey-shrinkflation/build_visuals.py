#!/usr/bin/env python3
"""Write visuals.json for video 10. Cuts and number cards are timed to the spoken words, read from the voice
alignment, so re-voicing a segment moves them with it. Run it again after any edit or re-voice:
python3 scripts/10-hershey-shrinkflation/build_visuals.py
"""
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "tools" / "video"))
from beats import spoken  # noqa: E402

BUILD = ROOT / "build" / "10-hershey-shrinkflation"
TIMELINE = json.loads((BUILD / "timeline.json").read_text())
BEATS = {b["id"]: (seg, b) for seg in TIMELINE for b in seg["beats"]}
LEAD = 0.12  # cut just before the word

photos = {
    "hershey": "File:Milton S. Hershey c1905.jpg",
    "caramel_factory": "File:Lancaster Caramel Hershsey.jpg",
    "cocoa_room": "File:Industries of War - Cocoa - INDUSTRIES OF WAR. Mixing room in a big chocolate factory - NARA - 31487947.jpg",
    "aerial": "File:Pennsylvania - Hershey - NARA - 68148304.jpg",
    "wrapper_1912": "File:Hershey's Milk Chocolate wrapper (1912-1926).png",
    "wrapper_1928": "File:Hershey's Milk Chocolate wrapper (1928-1935).png",
    "nickel": "File:NNC-US-1887-5C-Liberty Nickel (cents).jpg",
    "hart": "File:Philip Hart 1965.png",
    "dration": "File:D ration chocolate bar.jpg",
    "lbj": "File:37 Lyndon Johnson 3x4.jpg",
    "cacao": "File:Matadecacao.jpg",
    "harvest": "File:Fotg cocoa d029 cacao harvest in trinidad.png",
    "chips": "File:Potato-Chips.jpg",
    "cartons": "File:Metric Labeling; Measurement (5941038574).jpg",
    "milka": "File:Milka cow in a local supermarket.jpg",
    "bremen": "File:Landgericht Bremen Portal.jpg",
}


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




def frac(n, d):
    """⅛ and ⅞ aren't in Archivo Black and fall back to a thin font, so build them from its own digits."""
    return (f'<span style="font-size:.6em;vertical-align:.36em">{n}</span><span style="font-size:.8em">/</span>'
            f'<span style="font-size:.6em">{d}</span>')


DIAL = [["Cocoa up", "the bar gets lighter"], ["Cocoa down", "the bar gets heavier"]]
LABELS = [["Giant half quart", "1 pint"], ["Jumbo half gallon", "2 quarts"], ["The weight", "tiny print, or none"]]
VOTES = [["Senate · June", "72–9"], ["House · October", "300–8"], ["The power over sizes", "removed"]]
RAISES = [["1995", "+11%, wholesale"], ["2002", "+10.8%"], ["2025", "low double digits"]]
LBJ = "Lyndon B. Johnson, Nov 3, 1966"
BAR = "Chocolate bar · "

cards = {
    # hook and turn
    "stood_moved": statement(["THE PRICE NEVER MOVED.", "THE BAR DID."], "the Hershey bar · 1900 to 1969", dark=True),
    "turn": {"type": "dates", "rows": [["1900", "a nickel"], ["1962", "back to a full ounce"], ["1966", "the label law"],
                                       ["1969", "the nickel dies"], ["2026", "cocoa crashes"]]},
    # 1
    "million": statement(["$1,000,000"], "the caramel business, sold · and he kept the chocolate · 1900"),
    "standard": statement(["5¢"], "the standard for the American candy industry, until 1969 · Hershey's archive", 300),
    # 2
    "cocoa_range": {"type": "bars", "title": "Cocoa a pound, since the war", "note": "TIME, 1962", "rows": [
        {"label": "Low", "value": 8, "text": "8¢"}, {"label": "High", "value": 74, "text": "74¢", "accent": True}]},
    "quote_outsold": quote("its nickel bars have always vastly outsold its dime bars", "TIME, 1962"),
    "two_to_one": statement(["2 TO 1"], "at least, over any rival nickel bar · TIME, 1962"),
    "dial_a": ledger("The dial", DIAL, 0),
    "dial_b": ledger("The dial", DIAL, 1),
    "oz_range": statement([f"1 OZ ↔ {frac(7, 8)} OZ"], "the nickel bar, since the war · TIME, 1962", 200),
    "quote_razor": quote("Hershey is packaging a nice razor blade now.", "A joke reported by TIME, 1962"),
    "hinkle": {"type": "frame", "name": "Samuel F. Hinkle", "sub": "chairman, Hershey Chocolate · 1962"},
    "quote_hinkle": quote("we try to keep the size as close as possible to the size of 40 years ago.",
                          "Samuel F. Hinkle, to TIME, 1962"),
    # 3
    "under_25": statement(["UNDER 25¢"], "cocoa, a pound, in the early 1960s · and the big buyers stocked up"),
    "quote_raised": quote("when cocoa prices tumbled below 30¢, the bar was raised back to a full ounce.",
                          "TIME, March 2, 1962"),
    "raised_big": statement(["RAISED BACK", "TO A FULL OUNCE"], "TIME, March 2, 1962", 150),
    "fell_grew": statement(["COCOA FELL.", "THE BAR GREW."], "same nickel", 190, dark=True),
    "results_1961": ledger("Hershey · 1961", [["Sales", "$177 million"], ["Profit before tax", "$41 million"]], None),
    "the_size": statement(["THE SIZE"], "was what you were really paying for"),
    # 4
    "labels_a": ledger("What the label said, and what it meant", LABELS, 0),
    "labels_b": ledger("What the label said, and what it meant", LABELS, 1),
    "labels_c": ledger("What the label said, and what it meant", LABELS, 2),
    "chips_71": statement(["71 SIZES"], "potato chips, under 3½ pounds · Senate hearings, 1965"),
    "trick": ledger("One trick · 1967", [["Reduce", "the contents"], ["Change", "the shape of the package"],
                                         ["Hide", "the weight"]], None),
    "quote_trick": quote("…so that the consumer is not aware that he is getting less for the same price.",
                         "Boston College Industrial and Commercial Law Review, 1967"),
    "bills": {"type": "dates", "rows": [["1962", "S. 3745"], ["1963", "S. 387"], ["1965", "S. 985"]]},
    # 5
    "s985": statement(["S. 985"], "too many sizes? regulators could set them"),
    "votes_a": ledger("S. 985 · 1966", VOTES[:1], 0),
    "votes_b": ledger("S. 985 · 1966", VOTES, 2),
    "voluntary": statement(["VOLUNTARY"], "the Commerce Department could only ask · no force of law"),
    "net_wt": statement(["NET WT."], "on the front · in the same place · the law, from 1967", 260),
    "quote_scale": quote("The housewife should not need a scale or a yardstick or a slide rule or computer when she shops.", LBJ),
    "quote_jumbo": quote("…which is bigger — the full jumbo quart or the giant economy quart.", LBJ),
    "deal": statement(["SMALLER: ALLOWED.", "THE NUMBER: REQUIRED."], "the Fair Packaging and Labeling Act · 1966", dark=True),
    # 6
    "cost": statement(["THE CHEAP YEARS", "HAD A COST"], "fewer new trees · neglected old ones"),
    "x3": statement(["×3"], "cocoa in two years, to 30¢ a pound · TIME, Feb 1968", 300),
    "cut_1": statement([f"−{frac(1, 8)} OZ"], "off the nickel bar · early 1968", 260),
    "high_47": statement(["47¢"], "cocoa futures, a pound · a 10-year high · Dec 1968", 300),
    "cut_2": statement([f"ANOTHER {frac(1, 8)} OZ"], "off the nickel bar · Dec 1968", 190),
    "bar_weights": {"type": "bars", "title": "The 5¢ Hershey bar", "rows": [
        {"label": "1962", "value": 1, "text": "1 oz"}, {"label": "Early 1968", "value": 0.875, "text": f"{frac(7, 8)} oz"},
        {"label": "Dec 1968", "value": 0.75, "text": "¾ oz", "accent": True}]},
    "quarter": statement(["A QUARTER GONE."], "and the price never changed", dark=True),
    # 7
    "quote_died": quote("Died. The 5¢ Hershey Bar; of acute inflation; in Hershey, Pa.", "TIME, Nov 21, 1969"),
    "quote_survived": quote("It survived wars, depressions and rising taxes, but suffered from weight loss in recent years…",
                            "TIME, Nov 21, 1969"),
    "gone": statement(["NOV 24, 1969"], "the nickel bar is discontinued", 200),
    "dime": statement(["10¢"], "the new standard bar · more than twice the chocolate", 300),
    "price_move": statement(["NOW THE PRICE", "COULD MOVE, TOO."], "", dark=True),
    # 8
    "heavier_1982": statement(["PRICIER, AND HEAVIER"], "Hershey's bars, March 1982 · cheaper by the ounce"),
    "raises_a": ledger("The standard bar's price", RAISES, 0),
    "raises_b": ledger("The standard bar's price", RAISES, 1),
    "raises_c": ledger("The standard bar's price", RAISES, 2),
    "changed": statement(["IT CHANGED ITS SIZE", "BECAUSE IT COULDN'T", "CHANGE ITS PRICE."], "", dark=True),
    # 9
    "ons": {"type": "bars", "title": "UK products, Jan 2012–Jun 2017", "note": "Office for National Statistics", "rows": [
        {"label": "Shrank", "value": 2529, "text": "2,529", "accent": True}, {"label": "Grew", "value": 614, "text": "614"}]},
    "quarter_often": statement(["ABOUT ¼ AS OFTEN"], "how often things grew, next to how often they shrank"),
    "cocoa_peak": {"type": "bars", "title": "Cocoa futures, $ a ton", "rows": [
        {"label": "Dec 2024", "value": 12900, "text": "$12,900+", "accent": True}]},
    "cocoa_fall": {"type": "bars", "title": "Cocoa futures, $ a ton", "rows": [
        {"label": "Dec 2024", "value": 12900, "text": "$12,900+"},
        {"label": "Mar 2, 2026", "value": 2846, "text": "$2,846 (−78%)", "accent": True}]},
    "misleading": statement(["MISLEADING"], "Regional Court of Bremen · May 13, 2026 · the 90 g Milka bar"),
    "appeal": statement(["NOT FINAL"], "Mondelez has appealed"),
    "recipes": statement(["2027"], "a small number of Hershey products go back to classic recipes", 300),
    "no_size": statement(["NOTHING ABOUT SIZE."], "the announcement · May 2026", dark=True),
    # 10
    "remember": statement(["THE PRICE: YOU REMEMBER.", "THE WEIGHT: YOU DON'T."], ""),
    "tag_one": {"type": "shelftag", "small": "the second price on the tag · example prices", "tags": [
        {"name": BAR + "1.55 oz", "price": "$2.00", "unit": "$1.29 per oz"}]},
    "tag_two": {"type": "shelftag", "small": "same price, smaller bar · example prices", "tags": [
        {"name": BAR + "1.55 oz", "price": "$2.00", "unit": "$1.29 per oz"},
        {"name": BAR + "1.40 oz", "price": "$2.00", "unit": "$1.43 per oz"}]},
    # the end
    "last": statement(["TODAY'S BARS", "DON'T HAVE TO."], "", dark=True),
}

beats = {
    # HOOK
    "s00b0": beat("s00b0", px(384497), ("Then, by March", px(386098)), ("So, have you", px(384513)),
                  numbers=[("Then, by March", None, "−78%", "cocoa, from its record · by March 2026")]),
    "s00b1": beat("s00b1", photo("hershey"), ("For almost seventy", photo("wrapper_1912")),
                  ("The price never moved", card("stood_moved")), ("It got smaller", px(385685)),
                  numbers=[("the Hershey bar cost", "The price never moved", "5¢", "the Hershey bar · 1900 to 1969")]),
    "s01b0": beat("s01b0", card("turn"), ("By the end", px(31960, at=39))),
    # 1. A NICKEL
    "s02b0": beat("s02b0", photo("hershey"), ("In 1900", photo("caramel_factory")), ("for a million", card("million")),
                  tag="Milton Hershey"),
    "s02b1": beat("s02b1", photo("nickel"), ("According to", card("standard"))),
    "s02b2": beat("s02b2", px(326912), ("Hershey's bar put", photo("cocoa_room")), ("And that coin", photo("nickel"))),
    # 2. THE DIAL
    "s03b0": beat("s03b0", px(386098), ("Since the Second", photo("harvest")), ("cocoa had swung", card("cocoa_range"))),
    "s03b1": beat("s03b1", px(384513), ("its nickel bars", card("quote_outsold")), ("They outsold", card("two_to_one"))),
    "s03b2": beat("s03b2", px(384497), ("When cocoa got expensive", card("dial_a")), ("When cocoa got cheap", card("dial_b")),
                  ("Since the war", card("oz_range"))),
    "s03b3": beat("s03b3", photo("wrapper_1928"), ("Hershey is packaging", card("quote_razor"))),
    "s03b4": beat("s03b4", photo("hershey"), ("The nickel outlived", photo("nickel")), ("By 1962", card("hinkle")),
                  ("a chemist", photo("dration")),
                  numbers=[("Milton Hershey died", "The nickel outlived", "OCT 13, 1945", "Milton Hershey dies, aged 88")]),
    "s03b5": beat("s03b5", card("quote_hinkle")),
    # 3. THE BAR GROWS BACK
    "s04b0": beat("s04b0", photo("cacao"), ("In the early 1960s", card("under_25"))),
    "s04b1": beat("s04b1", card("quote_raised")),
    "s04b2": beat("s04b2", card("raised_big"), ("and the company", px(384497)), ("for the same nickel", card("fell_grew"))),
    "s04b3": beat("s04b3", photo("aerial"), ("In 1961", card("results_1961")), ("With every rival", card("the_size"))),
    # 4. WASHINGTON
    "s05b0": beat("s05b0", px(239278), ("was looking at", px(47601))),
    "s05b1": {**beat("s05b1", photo("hart"), ("how kitchen", px(47600, at=30)), tag="Sen. Philip Hart · Democrat, Michigan"),
              "badge_sec": round(at("s05b1", "how kitchen"), 2)},
    "s05b2": beat("s05b2", px(20910), ("labels that said", card("labels_a")), ("Jumbo half", card("labels_b")),
                  ("Weights in", card("labels_c"))),
    "s05b3": beat("s05b3", photo("chips"), ("seventy-one", card("chips_71")), ("Try comparing", px(31960, at=9))),
    "s05b4": beat("s05b4", px(159164), ("The maker", card("trick")), ("so that the consumer", card("quote_trick"))),
    "s05b5": beat("s05b5", photo("hart"), ("Then again", card("bills"))),
    # 5. THE DEAL
    "s06b0": beat("s06b0", px(31960, at=14), ("If regulators", card("s985"))),
    "s06b1": beat("s06b1", card("votes_a"), ("Then the House", card("votes_b")), ("In the final law", card("voluntary"))),
    "s06b2": beat("s06b2", photo("cartons"), ("in the same place", card("net_wt")), ("President Johnson", px(87050)),
                  numbers=[("President Johnson", None, "NOV 3, 1966", "the Fair Packaging and Labeling Act is signed")]),
    "s06b3": beat("s06b3", photo("lbj"), ("should not need", card("quote_scale")), ("And she should", card("quote_jumbo"))),
    "s06b4": beat("s06b4", px(20910), ("The law doesn't", card("deal"))),
    # 6. THE SQUEEZE
    "s07b0": beat("s07b0", px(385685), ("Those cheap years", card("cost")), ("With prices low", photo("harvest"))),
    "s07b1": beat("s07b1", card("x3"), ("Hershey, the biggest", photo("aerial")), ("cut an eighth", card("cut_1")),
                  ("It blamed", photo("cocoa_room")),
                  numbers=[("Hershey, the biggest", "cut an eighth", "100,000 TONS", "of cocoa a year · America's biggest buyer"),
                           ("It blamed", None, "6,800 WORKERS", "and their raises, along with cocoa")]),
    "s07b2": beat("s07b2", card("high_47"), ("Hershey cut", card("cut_2"))),
    "s07b3": beat("s07b3", card("bar_weights"), ("A quarter", card("quarter"))),
    # 7. THE OBITUARY
    "s08b0": beat("s08b0", photo("nickel"), ("Died:", card("quote_died"))),
    "s08b1": beat("s08b1", card("quote_survived")),
    "s08b2": beat("s08b2", card("gone"), ("The new standard", card("dime")), ("For sixty-nine", photo("wrapper_1928")),
                  ("Now the price", card("price_move"))),
    # 8. AFTER THE NICKEL
    "s09b0": beat("s09b0", px(384513), ("In March 1982", card("heavier_1982")),
                  numbers=[("In 1974", "In March 1982", "15¢", "the standard bar · 1974")]),
    "s09b1": beat("s09b1", px(384497), ("And when its costs", px(172892)),
                  numbers=[("Today, the standard", "And when its costs", "1.55 OZ", "the standard Hershey bar today")]),
    "s09b2": beat("s09b2", card("raises_a"), ("Ten point eight", card("raises_b")), ("And in July", card("raises_c"))),
    "s09b3": beat("s09b3", card("changed")),
    # 9. THE ONE-WAY DOOR
    "s10b0": beat("s10b0", px(47600)),
    "s10b1": beat("s10b1", px(20910), ("it found", card("ons")), ("Sweets and", px(12669)),
                  ("So things do grow", card("quarter_often"))),
    "s10b2": beat("s10b2", px(386098), ("At the end of 2024", card("cocoa_peak")), ("In Europe", photo("milka")),
                  ("By March", card("cocoa_fall")),
                  numbers=[("In Europe", "By March", "100 G → 90 G", "some Milka bars · almost the same packaging")]),
    "s10b3": beat("s10b3", photo("bremen"), ("ruled that", card("misleading")), ("Mondelez", card("appeal"))),
    "s10b4": beat("s10b4", px(326912), ("a small number", card("recipes")), ("That announcement", card("no_size"))),
    # 10. THE NUMBER ON THE SHELF
    "s11b0": beat("s11b0", px(47601), ("Because the price", card("remember"))),
    "s11b1": beat("s11b1", photo("wrapper_1912"), ("And it gave both ways", card("oz_range")),
                  ("Hershey wanted", px(384513))),
    "s11b2": beat("s11b2", px(31960, at=18), ("But that 1966 law", card("net_wt")), ("And on a lot of shelf", card("tag_one")),
                  ("A smaller package", card("tag_two"))),
    # THE END
    "s12b0": beat("s12b0", photo("hershey"), ("Today it's the other", px(384513)), ("The nickel bar could", photo("nickel")),
                  ("Today's bars", card("last"))),
    # CLOSE
    "s13b0": {"shots": [{"card": "close"}]},
}

chapters = {
    "s02": ["1", "A nickel"], "s03": ["2", "The dial"], "s04": ["3", "The bar grows back"], "s05": ["4", "Washington"],
    "s06": ["5", "The deal"], "s07": ["6", "The squeeze"], "s08": ["7", "The obituary"], "s09": ["8", "After the nickel"],
    "s10": ["9", "The one-way door"], "s11": ["10", "The number on the shelf"],
}

plan = {
    "photos": photos,
    # the wrappers are flat scans with the back panel upside down above the front; the aerial is on an archive mount
    "crops": {"wrapper_1912": [0.0, 0.46, 1.0, 0.99], "wrapper_1928": [0.0, 0.45, 1.0, 1.0],
              "aerial": [0.10, 0.17, 0.90, 0.91], "cocoa_room": [0.442, 0.107, 0.906, 0.792]},
    "chapter_total": None,
    "chapters": chapters,
    "youtube_chapters": [["s00", "Intro"]] + [[sid, title] for sid, (_, title) in chapters.items()],
    # no track twice in a row; every section fits inside its 2:00 track (offset + length < 115 s)
    "music": [
        {"segments": ["s00", "s01"], "track": "tension", "offset": 0},
        {"segments": ["s02", "s03"], "track": "curious-main", "offset": 0},
        {"segments": ["s04"], "track": "triumphant", "offset": 0},
        {"segments": ["s05"], "track": "upbeat-list", "offset": 0},
        {"segments": ["s06"], "track": "curious-main", "offset": 40},
        {"segments": ["s07"], "track": "tension", "offset": 0},
        {"segments": ["s08"], "track": "warm-outro", "offset": 40},
        {"segments": ["s09"], "track": "curious-main", "offset": 0},
        {"segments": ["s10"], "track": "tension", "offset": 30},
        {"segments": ["s11"], "track": "curious-main", "offset": 50},
        {"segments": ["s12", "s13"], "track": "warm-outro", "offset": 0},
    ],
    "cards": cards,
    "beats": beats,
}

missing = set(BEATS) - set(beats)
assert not missing, f"no shots for {sorted(missing)}"
out = Path(__file__).with_name("visuals.json")
out.write_text(json.dumps(plan, indent=1, ensure_ascii=False) + "\n")
print(f"{out}: {len(beats)} beats, {len(cards)} cards, {len(photos)} photos, "
      f"{len({s['px'] for b in beats.values() for s in b['shots'] if 'px' in s})} clips")
