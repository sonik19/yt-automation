#!/usr/bin/env python3
"""Write visuals.json for video 11. Cuts and number cards are timed to the spoken words, read from the voice
alignment, so re-voicing a segment moves them with it. Run it again after any edit or re-voice:
python3 scripts/11-rudolph-montgomery-ward/build_visuals.py
"""
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "tools" / "video"))
from beats import spoken  # noqa: E402

BUILD = ROOT / "build" / "11-rudolph-montgomery-ward"
TIMELINE = json.loads((BUILD / "timeline.json").read_text())
BEATS = {b["id"]: (seg, b) for seg in TIMELINE for b in seg["beats"]}
LEAD = 0.12  # cut just before the word

photos = {
    "avery": "File:Sewell Avery 1949.jpg",
    "ward_building": "File:Montgomery Ward & Co. Building in Chicago postcard.png",
    "ward_store": "File:Montgomery Ward & Company (20088476).jpg",
    "autry": "File:Gene Autry, NPG 94 39.jpg",
    "rudolph_title": "File:Rudolph the Red-Nosed Reindeer (1948) title card.jpg",
    "rudolph_still": "File:Rudolph the Red-Nosed Reindeer (1948) Rudolph.jpg",
}

# public-domain film that isn't on Pixabay or Commons: fetch_media.py downloads it to media/px_<key>.mp4
archival = {
    "fleischer1948": {
        "url": "https://archive.org/download/rudolph-the-red-nosed-reindeer-1948-kit-parker-print/"
               "Rudolph%20the%20Red-Nosed%20Reindeer%20%281948%2C%20Kit%20Parker%20print%29.mp4",
        "credit": "Rudolph the Red-Nosed Reindeer (1948), Max Fleischer for the Jam Handy Organization, public domain "
                  "(Kit Parker print, Internet Archive)",
    },
}
CARTOON = "fleischer1948"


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


MERCH = [["1947", "record album"], ["", "17-inch stuffed toy"], ["", "jigsaw puzzles"], ["", "sterling silver charm"],
         ["", "slippers and T-shirts"]]
LATER = [["1958", "back at Ward's, writing catalog copy"], ["1970", "retires"], ["1976", "dies, aged 71"]]

cards = {
    # hook and turn
    "ward_dates": statement(["MONTGOMERY WARD", "1872–2001"], "Chicago · No. 2 to Sears", 170),
    "both": statement(["THE SAME MAN", "MADE BOTH DECISIONS."], "", dark=True),
    "turn": {"type": "dates", "rows": [["1939", "a free booklet"], ["1947", "given away"], ["1949", "the song"],
                                       ["2000", "the store closes"]]},
    # 1
    "no2": statement(["NO. 2"], "the second-biggest retailer in America, 1939 · behind only Sears", 300),
    "may": {"type": "frame", "name": "Robert L. May", "sub": "copywriter, Montgomery Ward · 1939"},
    "quote_debt": quote("heavily in debt at age 35, still grinding out catalog copy.", "Robert L. May, 1975"),
    "quote_festive": quote("My wife was suffering from a long illness and I didn't feel very festive.", "Robert L. May, 1975"),
    # 2
    "quote_better": quote("For gosh sakes, Bob, can't you do better than that?", "May's boss, as May remembered it"),
    "quote_finished": quote("forget what I said and put the story into finished form.", "May's boss, as May remembered it"),
    "summer": ledger("Summer 1939", [["July", "Evelyn dies"], ["August", "Rudolph is done"]], 1),
    "quote_needed": quote("But I needed Rudolph now more than ever.", "Robert L. May, 1975"),
    # 3
    "copies_39": statement(["2,400,000"], "free copies · Christmas 1939 · \"the largest first edition yet recorded\"", 240),
    "copies_46": statement(["+3,600,000"], "free copies · 1946 · after the war's paper shortage", 220),
    "copies_47": statement(["5,841,016"], "copies by 1947 · sold: 0 · Dartmouth Alumni Magazine", 240),
    "owned": statement(["MONTGOMERY WARD", "OWNED RUDOLPH."], "written on the job · the copyright was the company's", 150,
                       dark=True),
    # 4
    "turnaround": ledger("Montgomery Ward · Avery's first three years", [["1931", "$9 million loss"],
                                                                          ["Three years later", "$9 million profit"]], 1),
    "quote_window": quote("If anybody ventures to differ with me, I throw them out the window.",
                          "Sewell Avery's credo, as TIME put it"),
    "seized": statement(["1944"], "Roosevelt has the company seized · Avery is carried out by two soldiers", 300),
    "quote_new_dealer": quote("You New Dealer!", "Avery to the Attorney General, 1944 · TIME"),
    # 5
    "blocked": statement(["A RECORD DEAL,", "BLOCKED."], "1946 · Rudolph wasn't May's to sign", 170),
    "free_clear": statement(["FREE AND CLEAR."], "January 1, 1947 · the copyright goes to May", 200, dark=True),
    "first_time": statement(["A FIRST"], "as far as anyone has found, for a Ward employee", 260),
    "why": statement(["WHY?"], "nobody wrote down a reason", 300),
    # 6
    "merch": ledger("Rudolph, licensed", MERCH, None),
    "songwriter": {"type": "frame", "name": "Johnny Marks", "sub": "songwriter · May's brother-in-law"},
    "passed": ledger("Who said no", [["Bing Crosby", "passed"], ["Dinah Shore", "passed"], ["Gene Autry", "1949 · No. 1"]], 2),
    "two_million": statement(["~2,000,000"], "Autry's record, pressed within a year · Chicago Tribune, 1950", 230),
    "house_car": statement(["THE HOUSE.", "THE CAR."], "what Rudolph paid for · May, 1950", 200),
    "comfortable": statement(["COMFORTABLE,", "NOT RICH."], "Nate Bloom, after talking to both families", 190),
    # 7
    "depression": statement(["\"A DEPRESSION", "IS COMING.\""], "what Avery believed, after the war", 170),
    "zero_stores": statement(["NEW STORES: 0"], "Montgomery Ward, after the war · TIME, 1960", 170),
    "hoard": statement(["$327,000,000"], "cash and government securities · TIME, 1960", 220),
    "sears_ward": {"type": "bars", "title": "Sales, ten years after the war", "note": "American Heritage, 1994", "rows": [
        {"label": "Sears", "value": 200, "text": "doubled", "accent": True}, {"label": "Ward's", "value": 90, "text": "−10%"}]},
    "careful": statement(["CAREFUL ABOUT", "THE WRONG THINGS."], "our reading, not his", 170, dark=True),
    # 8
    "later": {"type": "dates", "rows": LATER},
    "closing": statement(["250 STORES", "37,000 JOBS"], "Montgomery Ward closes · announced Dec 28, 2000", 190),
    "still": statement(["THE STORE: GONE.", "THE REINDEER: STILL HERE."], "", 100, dark=True),
    # the end
    "last": statement(["THE RISK IT DIDN'T", "KNOW IT WAS TAKING."], "", 125, dark=True),
}

beats = {
    # HOOK: a real deer, recognizable at a glance, is the first frame
    "s00b0": beat("s00b0", px(312758), ("He gave something", photo("ward_building")), ("He handed", px(6949))),
    "s00b1": beat("s00b1", card("ward_dates"), ("The reindeer is on", px(CARTOON, at=60)),
                  ("And the same man", card("both")),
                  numbers=[("It announced", "The reindeer is on", "DEC 28, 2000", "three days after Christmas")]),
    "s01b0": beat("s01b0", card("turn"), ("By the end", photo("avery"))),
    # 1. A COLORING BOOK
    "s02b0": beat("s02b0", photo("ward_building"), ("It sold everything", photo("ward_store")),
                  ("through a catalog", card("no2")), tag="Montgomery Ward · Chicago"),
    "s02b1": beat("s02b1", px(143498), ("gave children", px(86242)), ("In 1939, someone", px(30643))),
    "s02b2": beat("s02b2", card("may"), ("He was thirty-four", px(50826)), ("Years later", card("quote_debt"))),
    "s02b3": beat("s02b3", card("quote_festive")),
    # 2. CAN'T YOU DO BETTER?
    "s03b0": beat("s03b0", px(40797), ("His four-year-old", px(312758, at=4)), ("And he gave his", px(260397)),
                  ("A bright red nose", photo("rudolph_still"))),
    "s03b1": beat("s03b1", px(28237), ("For gosh sakes", card("quote_better"))),
    "s03b2": beat("s03b2", px(8256), ("Gillen sketched", px(54095)), ("When the boss", px(87592)),
                  ("In May's words", card("quote_finished"))),
    "s03b3": beat("s03b3", card("may"), ("That summer", card("summer")), ("His boss offered", px(40797, at=8)),
                  ("But I needed", card("quote_needed"))),
    # 3. TWO POINT FOUR MILLION
    "s04b0": beat("s04b0", px(5807), ("two point four", card("copies_39")), ("and every copy", px(30291))),
    "s04b1": beat("s04b1", px(34594), ("when Ward gave", card("copies_46"))),
    "s04b2": beat("s04b2", card("copies_47")),
    "s04b3": beat("s04b3", photo("ward_building"), ("He'd written", card("owned")), ("For seven years", px(1335))),
    # 4. THE MOST STUBBORN MAN IN RETAIL
    "s05b0": beat("s05b0", photo("ward_building"), ("Sewell Avery", photo("avery")),
                  tag="Sewell Avery · chairman, 1931–1955"),
    "s05b1": beat("s05b1", photo("ward_store"), ("within three years", card("turnaround")),
                  ("His business credo", card("quote_window"))),
    "s05b2": beat("s05b2", photo("ward_building"), ("President Roosevelt", card("seized")),
                  ("On the way out", card("quote_new_dealer"))),
    "s05b3": beat("s05b3", px(28237, at=20), ("This was the man", photo("avery"))),
    # 5. FREE AND CLEAR
    "s06b0": beat("s06b0", px(8437), ("May couldn't sign", card("blocked")), ("So people inside", photo("ward_store"))),
    "s06b1": beat("s06b1", photo("avery"), ("He gave May", card("free_clear")), ("As far as anyone", card("first_time"))),
    "s06b2": beat("s06b2", photo("avery"), ("Nobody wrote", card("why")), ("What happened next", px(CARTOON, at=40))),
    # 6. THE RICH UNCLE
    "s07b0": beat("s07b0", px(7267), ("a seventeen-inch", card("merch")), ("A publisher", px(5807, at=8))),
    "s07b1": beat("s07b1", photo("rudolph_title"), ("made Rudolph into", px(CARTOON, at=335)),
                  ("Then May asked", card("songwriter"))),
    "s07b2": beat("s07b2", card("passed"), ("The singing cowboy", photo("autry")), ("Within a year", card("two_million"))),
    "s07b3": beat("s07b3", px(215303), ("Rudolph had paid", card("house_car")), ("By 1951", px(143498, at=6)),
                  ("The historian", card("comfortable"))),
    # 7. WAITING FOR THE CRASH
    "s08b0": beat("s08b0", photo("avery"), ("After every great war", card("depression"))),
    "s08b1": beat("s08b1", px(29458), ("Avery refused", card("zero_stores"))),
    "s08b2": beat("s08b2", px(120177), ("three hundred", card("hoard"))),
    "s08b3": beat("s08b3", px(215303, at=8), ("In the ten years", card("sears_ward"))),
    "s08b4": beat("s08b4", photo("avery"), ("Ward's spent", px(138498))),
    "s08b5": beat("s08b5", photo("rudolph_still"), ("It's our reading", card("careful")),
                  ("gave away, for nothing", px(CARTOON, at=415))),
    # 8. THREE DAYS AFTER CHRISTMAS
    "s09b0": beat("s09b0", card("may"), ("By 1958", card("later"))),
    "s09b1": beat("s09b1", px(29483), ("In 1964", px(143498, at=10))),
    "s09b2": beat("s09b2", px(138501), ("the company announced", card("closing"))),
    "s09b3": beat("s09b3", px(30291, at=4), ("Rudolph is still", card("still"))),
    # THE END
    "s10b0": beat("s10b0", photo("avery"), ("With one signature", photo("rudolph_still")),
                  ("The store bet", px(138498, at=12)), ("The reindeer was", card("last"))),
    # CLOSE
    "s11b0": {"shots": [{"card": "close"}]},
}

chapters = {
    "s02": ["1", "A coloring book"], "s03": ["2", "Can't you do better?"], "s04": ["3", "Two point four million"],
    "s05": ["4", "The most stubborn man in retail"], "s06": ["5", "Free and clear"], "s07": ["6", "The rich uncle"],
    "s08": ["7", "Waiting for the crash"], "s09": ["8", "Three days after Christmas"],
}

plan = {
    "photos": photos,
    "archival": archival,
    "chapter_total": None,
    "chapters": chapters,
    "youtube_chapters": [["s00", "Intro"]] + [[sid, title] for sid, (_, title) in chapters.items()],
    # no track twice in a row; every section fits inside its 2:00 track (offset + length < 115 s)
    "music": [
        {"segments": ["s00", "s01"], "track": "tension", "offset": 0},
        {"segments": ["s02"], "track": "curious-main", "offset": 0},
        {"segments": ["s03"], "track": "warm-outro", "offset": 0},
        {"segments": ["s04"], "track": "curious-main", "offset": 50},
        {"segments": ["s05"], "track": "tension", "offset": 40},
        {"segments": ["s06"], "track": "curious-main", "offset": 0},
        {"segments": ["s07"], "track": "triumphant", "offset": 0},
        {"segments": ["s08"], "track": "tension", "offset": 0},
        {"segments": ["s09"], "track": "curious-main", "offset": 55},
        {"segments": ["s10", "s11"], "track": "warm-outro", "offset": 40},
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
