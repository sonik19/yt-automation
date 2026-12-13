#!/usr/bin/env python3
"""Write visuals.json for video 12. Cuts and number cards are timed to the spoken words, read from the voice
alignment, so re-voicing a segment moves them with it. Run it again after any edit or re-voice:
python3 scripts/12-kreuger-swedish-match/build_visuals.py
"""
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "tools" / "video"))
from beats import spoken  # noqa: E402

BUILD = ROOT / "build" / "12-kreuger-swedish-match"
TIMELINE = json.loads((BUILD / "timeline.json").read_text())
BEATS = {b["id"]: (seg, b) for seg in TIMELINE for b in seg["beats"]}
LEAD = 0.12  # cut just before the word

photos = {
    "kreuger": "File:Kreuger ca1920.jpg",
    "kreuger16": "File:Ivar Kreuger 1896.png",
    "office": "File:Ivar Kreuger office Stockholm.jpg",
    "reading": "File:Ivar-Kreuger-reading-a-newspaper-391753887059.jpg",
    "flight": "File:Ivar Kreuger business flight.jpg",
    "toll": "File:Paul Toll 1932.jpg",
    "cert": "File:AB Kreuger & Toll 1927.jpg",
    "nyt": "File:New York Times - 1929.10.24 - 39 - Kreuger and Toll Company.png",
    "factory1930": "File:Jönköpings westra tandsticksfabrik 1930.jpg",
    "factory": "File:Jönköpings Westra tändsticksfabrik 01.jpg",
    "palace": "File:Tändstickspalatset fasad mot öst.jpg",
}

# Pixabay clips, picked from build/12-kreuger-swedish-match/sheets/
STRIKE = 33870     # a match head flaring (the first frame)
HAND = 90996       # a lit match held in the dark
BURN = 18201       # a match burning down
CANDLE = 143419    # a match lighting a candle
LOGS = 230494      # stacked logs on a forest road
SAW = 91377        # wood on a circular saw
STEEL = 42923      # a steel frame going up
BRIDGE = 64919     # New York from the Brooklyn Bridge
STOCKHOLM = 262218  # Stockholm waterfront
MONEY = 198751     # a spread of dollar bills
COUNT = 172888     # counting hundred-dollar bills
TICKER = 204306    # blue stock ticker
FALL = 33805       # red falling chart
SMOKE = 199788     # a smokestack at dusk
PRESS = 34594      # a printing press
TYPE = 1335        # typewriter keys
SEINE = 215421     # Paris, the Seine and the Eiffel Tower
RAIN = 28236       # rain on a window
FILES = 164603     # archive binders
PAPERS = 13477     # a form and a pen
FIELD = 260027     # a green field
CIGAR = 72658      # tobacco smoke on black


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
    # hook and turn
    "founded": statement(["SWEDISH MATCH", "FOUNDED 1917"], "Stockholm, Sweden", 170),
    "quote_swindler": quote("We all know that Kreuger was a great swindler.",
                            "the Senate committee's investigator, January 1933"),
    "turn": {"type": "dates", "rows": [["1917", "the match company"], ["1932", "the shot in Paris"],
                                       ["1933", "the Senate"], ["2022", "$16 billion"]]},
    # 1
    "dividend": statement(["REMEMBER", "THAT DIVIDEND."], "", 190, dark=True),
    # 2
    "question": statement(["WHAT IF YOU MADE", "ALL OF THEM?"], "", 150),
    # 3
    "us_money": statement(["$100,000,000+"], "Kreuger & Toll securities sold to Americans · US Senate, 1933", 220),
    "route": {"type": "route", "title": "Loans for match monopolies, 1925–1930",
              "stops": ["Sweden", "Poland", "Hungary", "Yugoslavia", "Germany"]},
    "germany": statement(["$125,000,000"], "Germany · agreed 1929 · a match monopoly by law", 220),
    "sixty": statement(["60%"], "of the world's matches, 1930 · match companies in 33 countries", 300),
    # 4
    "time": statement(["THE COVER", "OF TIME."], "October 28, 1929 · \"Swedish Match King\"", 190),
    "sixtyfour": statement(["64%"], "of all trading on the Stockholm exchange, 1930 · by one count", 300),
    "homes": statement(["STOCKHOLM · NEW YORK", "PARIS · WARSAW"], "his homes · he never married", 120),
    "auditors": statement(["~140 COMPANIES"], "different auditors · only Kreuger saw the whole picture", 170),
    # 5
    "bonds": statement(["£21,000,000"], "Italian government bonds · Italy never issued them", 230),
    "quote_forge": quote("When it came to the point, Kreuger was always prepared to forge a document.",
                         "George O. May, Price Waterhouse, to the US Senate, 1933"),
    "itt": statement(["$11,000,000"], "early 1932 · ITT makes Kreuger give it back", 220),
    # 6
    "paris": ledger("1932", [["March 12", "found dead in Paris"], ["April", "most of the empire bankrupt"]], 1),
    "senate": statement(["THE US SENATE"], "January 11, 1933 · Washington", 190, dark=True),
    "profits": ledger("The Kreuger group · 1918–1932 · kronor", [["Reported profits", "1,179,000,000"],
                                                                 ["Real profits", "151,000,000"],
                                                                 ["Paid in dividends", "668,000,000"]], 2),
    "quote_exactly": quote("And they paid in dividends more than four times what they earned? — Exactly.",
                           "the committee chairman and George O. May, January 1933"),
    # 7
    "cents": statement(["98¢ → 14¢"], "Kreuger & Toll bonds · sold in 1929 · their value in January 1933", 220),
    "took": statement(["$100,000,000+"], "taken out by Kreuger himself · Price Waterhouse", 220),
    "fake_real": statement(["THE PAPER WAS FAKE.", "THE FACTORIES WEREN'T."], "", 120, dark=True),
    "share": {"type": "bars", "title": "Swedish Match's share of the world's matches", "note": "Wikipedia; FundingUniverse",
              "rows": [{"label": "1930", "value": 60, "text": "60%", "accent": True},
                       {"label": "1938", "value": 20, "text": "20%"}]},
    "germany_1983": statement(["1930 → 1983"], "Germany's match monopoly · ended with the last loan payment", 220),
    # 8
    "names": {"type": "dates", "rows": [["1980", "renamed Swedish Match"], ["1992", "bought by Procordia"],
                                        ["1994", "matches + tobacco, one group"], ["1996", "on the stock market again"]]},
    "zyn": statement(["ZYN"], "a tobacco-free nicotine pouch · launched in Colorado, 2014", 300),
    "cans": statement(["794,000,000"], "cans of Zyn shipped in 2025 · Philip Morris", 230),
    "sixteen": statement(["$16,000,000,000"], "Philip Morris buys Swedish Match · November 2022", 200),
    "matchsticks": statement(["59,000,000,000"], "matchsticks made in 2021 · Swedish Match", 200),
    # the end
    "end": statement(["THE FRAUD WAS THE MONEY.", "THE MATCHES WERE REAL."], "", 105, dark=True),
}

beats = {
    # HOOK: a match flaring is the first frame
    "s00b0": beat("s00b0", px(STRIKE), ("It made", px(CIGAR)), ("It also made", px(HAND)),
                  numbers=[("sixteen billion", "It made", "$16 BILLION", "Philip Morris · November 2022"),
                           ("fifty-nine", None, "59 BILLION", "matches a year")]),
    "s00b1": beat("s00b1", card("founded"), ("by a man", photo("kreuger")), ("as \"a great", card("quote_swindler"))),
    "s01b0": beat("s01b0", card("turn"), ("Most of his empire", photo("cert")), ("But one part", px(SAW)),
                  ("By the end", photo("kreuger"))),
    # 1. THE ENGINEER
    "s02b0": beat("s02b0", photo("kreuger16"), ("His father", photo("factory1930")), ("But he trained", px(STEEL)),
                  tag="Ivar Kreuger · 1880–1932", numbers=[("born in Kalmar", "His father", "KALMAR", "Sweden · 1880")]),
    "s02b1": beat("s02b1", px(BRIDGE), ("He came home", px(STOCKHOLM))),
    "s02b2": beat("s02b2", photo("toll"), ("They built fast", px(STEEL, at=6)), ("By 1917", px(COUNT)),
                  tag="Paul Toll", numbers=[("started a construction", "They built fast", "KREUGER & TOLL", "1908"),
                                            ("fifteen percent", None, "15%", "a dividend by 1917")]),
    "s02b3": beat("s02b3", card("dividend"), ("It would not", photo("kreuger"))),
    # 2. MATCHES
    "s03b0": beat("s03b0", px(HAND, at=6), ("But its match makers", photo("factory1930"))),
    "s03b1": beat("s03b1", px(LOGS), ("merging one group", px(SAW, at=4)), ("In 1917", photo("factory")),
                  ("He owned almost half", photo("office")),
                  numbers=[("He owned almost half", None, "49.6%", "of Swedish Match, his own shares")]),
    "s03b2": beat("s03b2", px(CANDLE), ("Whoever makes all", card("question"))),
    "s03b3": beat("s03b3", photo("kreuger"), ("He wanted every", px(STRIKE, at=2))),
    # 3. BUYING COUNTRIES
    "s04b0": beat("s04b0", px(SMOKE), ("Kreuger had something", px(MONEY)), ("He'd lend", px(PAPERS))),
    "s04b1": beat("s04b1", px(BRIDGE, at=6), ("In 1923", photo("cert")), ("Americans bought", card("us_money")),
                  numbers=[("set up the International", "Kreuger and Toll's own", "INTERNATIONAL MATCH",
                            "New York · 1923")]),
    "s04b2": beat("s04b2", card("route"), ("The biggest was Germany", card("germany")), ("Germany passed", px(TYPE))),
    "s04b3": beat("s04b3", px(BURN), ("about sixty percent", card("sixty"))),
    # 4. THE MATCH KING
    "s05b0": beat("s05b0", photo("office"), ("On October 28", card("time"))),
    "s05b1": beat("s05b1", px(FALL), ("Kreuger and Toll was advertising", photo("nyt")), ("And the crash", px(COUNT, at=4)),
                  numbers=[("Kreuger and Toll was advertising", "And the crash", "OCT 24, 1929", "Black Thursday")]),
    "s05b2": beat("s05b2", px(TICKER), ("sixty-four percent", card("sixtyfour")), ("He ran it all", photo("palace")),
                  ("He had homes", card("homes")),
                  numbers=[("He ran it all", "He had homes", "THE MATCH PALACE", "Stockholm")]),
    "s05b3": beat("s05b3", photo("reading"), ("His group grew", card("auditors"))),
    # 5. THE HOLE
    "s06b0": beat("s06b0", px(SMOKE, at=6), ("As the Depression", px(FALL, at=6)), ("Kreuger's own share", px(TICKER, at=6))),
    "s06b1": beat("s06b1", px(FILES), ("Some of those assets", px(PAPERS, at=3))),
    "s06b2": beat("s06b2", card("bonds"), ("Kreuger had them forged", px(PRESS))),
    "s06b3": beat("s06b3", photo("reading"), ("When it came", card("quote_forge"))),
    "s06b4": beat("s06b4", photo("flight"), ("Then it found", px(FILES, at=5)), ("and it forced", card("itt"))),
    # 6. PARIS
    "s07b0": beat("s07b0", px(SEINE), ("On the morning", px(RAIN)), ("He was fifty-two", photo("kreuger"))),
    "s07b1": beat("s07b1", px(FILES, at=10), ("A month after", card("paris"))),
    "s07b2": beat("s07b2", card("senate"), ("called in the men", px(PRESS, at=8)), ("George O. May", px(PAPERS, at=5))),
    "s07b3": beat("s07b3", card("profits")),
    "s07b4": beat("s07b4", card("quote_exactly")),
    # 7. WHAT WAS LEFT
    "s08b0": beat("s08b0", card("cents"), ("And Price Waterhouse", card("took"))),
    "s08b1": beat("s08b1", px(BURN, at=6), ("The paper was fake", card("fake_real"))),
    "s08b2": beat("s08b2", photo("factory"), ("The banker who led", photo("palace")), ("It lost most", card("share")),
                  ("But it kept", px(HAND, at=12)),
                  numbers=[("Jacob Wallenberg", "It lost most", "JACOB WALLENBERG", "chairman by the late 1930s")]),
    "s08b3": beat("s08b3", px(CANDLE, at=8), ("Germany's match monopoly", card("germany_1983")),
                  ("For fifty-three years", px(STRIKE, at=4))),
    # 8. THE POUCH
    "s09b0": beat("s09b0", photo("palace"), ("In 1980", photo("factory")),
                  numbers=[("Swedish Match stayed", "In 1980", "HQ UNTIL 1991", "the Match Palace")]),
    "s09b1": beat("s09b1", px(STOCKHOLM, at=8), ("Two years later", card("names"))),
    "s09b2": beat("s09b2", px(FIELD), ("In 2014", card("zyn")), ("Last year", card("cans"))),
    "s09b3": beat("s09b3", card("sixteen"), ("But the company", photo("factory1930")), ("and in 2021", card("matchsticks"))),
    # THE END
    "s10b0": beat("s10b0", photo("kreuger"), ("What he couldn't fake", px(LOGS, at=8)), ("Little sticks", px(HAND, at=18))),
    "s10b1": beat("s10b1", px(HAND, at=24), ("The matches are", card("end"))),
    # CLOSE
    "s11b0": {"shots": [{"card": "close"}]},
}

chapters = {
    "s02": ["1", "The engineer"], "s03": ["2", "Matches"], "s04": ["3", "Buying countries"],
    "s05": ["4", "The Match King"], "s06": ["5", "The hole"], "s07": ["6", "Paris"],
    "s08": ["7", "What was left"], "s09": ["8", "The pouch"],
}

plan = {
    "photos": photos,
    # the NYT page is a full-page ad (dated Oct 23, run Oct 24): keep the headline half
    "crops": {"nyt": [0.0, 0.02, 1.0, 0.45]},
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
        {"segments": ["s06"], "track": "curious-main", "offset": 50},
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
for sid in ("s04", "s06", "s08"):
    seg = next(s for s in TIMELINE if s["id"] == sid)
    entry = next(m for m in plan["music"] if sid in m["segments"])
    assert entry["offset"] + seg["end"] - seg["start"] < 115, f"{sid} runs past its music track"
out = Path(__file__).with_name("visuals.json")
out.write_text(json.dumps(plan, indent=1, ensure_ascii=False) + "\n")
print(f"{out}: {len(beats)} beats, {len(cards)} cards, {len(photos)} photos, "
      f"{len({s['px'] for b in beats.values() for s in b['shots'] if 'px' in s})} clips")
