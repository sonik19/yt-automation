#!/usr/bin/env python3
"""Build scripts/05-ceo-bets/visuals.json. Shot switches and number cards are timed to spoken phrases,
using the ElevenLabs character timings in build/05-ceo-bets/voice/."""
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
NAME = "05-ceo-bets"
timeline = json.loads((ROOT / "build" / NAME / "timeline.json").read_text())
beats = [b for s in timeline for b in s["beats"]]
seg_of = {b["id"]: s for s in timeline for b in s["beats"]}
start_of = {b["id"]: b["start"] for b in beats}
next_start = {b["id"]: (beats[i + 1]["start"] if i + 1 < len(beats) else timeline[-1]["end"] + 6)
              for i, b in enumerate(beats)}
voice = {s["id"]: json.loads((ROOT / "build" / NAME / "voice" / f"{s['id']}.json").read_text()) for s in timeline}


import sys  # noqa: E402
sys.path.insert(0, str(ROOT / "tools" / "video"))
from beats import load, spoken  # noqa: E402

# where each beat's text starts and ends inside its segment's spoken text (beats are joined by one space)
span = {}
for seg in load(NAME):
    pos = 0
    for bt in seg["beats"]:
        text = spoken(bt["text"])
        span[bt["id"]] = (pos, pos + len(text))
        pos += len(text) + 1


def t_abs(beat_id, phrase):
    seg = seg_of[beat_id]
    v = voice[seg["id"]]
    a, z = span[beat_id]
    i = v["text"].find(phrase, a, z)
    if i < 0:
        raise SystemExit(f"{beat_id}: phrase not found in this beat: {phrase!r}")
    return seg["start"] + v["alignment"]["character_start_times_seconds"][i]


def sec(beat_id, phrase, lead=0.15):
    """Seconds from the beat's start until just before the phrase is spoken."""
    return round(max(0.5, t_abs(beat_id, phrase) - start_of[beat_id] - lead), 2)


def frac(beat_id, phrase, lead=0.2):
    dur = next_start[beat_id] - start_of[beat_id]
    return round(max(0.02, (t_abs(beat_id, phrase) - start_of[beat_id] - lead) / dur), 3)


def shots(beat_id, *items):
    """items: ("px", id) / ("photo", key) / ("card", name), optionally followed by the phrase that starts the next shot."""
    out, parts = [], list(items)
    prev = 0.0
    for i, it in enumerate(parts):
        kind, val = it[0], it[1]
        shot = {kind: val}
        if len(it) > 2 and isinstance(it[2], dict):
            shot.update(it[2])
        if i + 1 < len(parts):
            cut = parts[i + 1][3] if len(parts[i + 1]) > 3 else None
            if cut:
                t = sec(beat_id, cut)
                shot["sec"] = round(t - prev, 2)
                prev = t
        out.append(shot)
    return out


def S(kind, val, opts=None, at=None):
    return (kind, val, opts or {}, at)


B = {}
ids = [b["id"] for b in beats]
it = iter(ids)


def beat(spec):
    B[next(it)] = spec


# ---------- HOOK ----------
beat({"tag": "1973", "shots": shots(ids[0], S("px", 55731)),
      "numbers": [{"big": "$5,000", "small": "the last money FedEx had", "from": frac(ids[0], "last five thousand")}]})
beat({"shots": shots(ids[1], S("px", 62116), S("card", "reason", at="But he had a reason"))})
# ---------- TURN ----------
beat({"shots": [{"card": "turn"}]})

# ---------- 1. FEDEX ----------
b = list(B)  # noqa
beat({"tag": "Federal Express &middot; 1971", "shots": shots(ids[3], S("px", 10690), S("px", 8686, at="fly every package"),
                                                             S("px", 213126, at="and fly it back"))})
beat({"tag": "Fred Smith, founder", "shots": shots(ids[4], S("photo", "smith"), S("px", 10690, at="fourteen small")),
      "numbers": [{"big": "186 PACKAGES", "small": "25 cities &middot; the first night, April 17, 1973",
                   "from": frac(ids[4], "one hundred eighty-six")}]})
beat({"shots": shots(ids[5], S("px", 3586), S("px", 20857, at="And the money"))})
beat({"shots": shots(ids[6], S("card", "gd_no"), S("px", 205875, at="So instead")),
      "numbers": [{"big": "$5,000", "small": "the company's last money", "from": frac(ids[6], "last five thousand")}]})
beat({"tag": "Las Vegas &middot; blackjack", "shots": shots(ids[7], S("px", 55661), S("px", 91678)),
      "numbers": [{"big": "$5,000 &rarr; $32,000", "small": "he won $27,000", "from": 0.05}]})
beat({"shots": [{"card": "name_frock"}]})
beat({"shots": [{"card": "quote_smith"}]})
beat({"shots": shots(ids[10], S("px", 3586)),
      "numbers": [{"big": "$24,000", "small": "the fuel bill it paid &middot; one more week of flying", "from": 0.08}]})
beat({"shots": shots(ids[11], S("px", 213126), S("card", "true", at="decades later"))})
beat({"shots": shots(ids[12], S("px", 177909)),
      "numbers": [{"big": "$94.7 BILLION", "small": "FedEx revenue, fiscal 2026", "from": frac(ids[12], "ninety-four")}]})

# ---------- 2. HERSHEY ----------
beat({"tag": "Lancaster, Pennsylvania &middot; 1890s",
      "shots": shots(ids[13], S("px", 98283), S("photo", "hershey", at="Milton Hershey"), S("px", 317975, at="caramels"))})
beat({"shots": shots(ids[14], S("photo", "caramel_factory")),
      "numbers": [{"big": "800 WORKERS", "small": "and over $1 million a year &middot; 1894", "from": frac(ids[14], "eight hundred")}]})
beat({"tag": "Chicago World's Fair &middot; 1893", "shots": shots(ids[15], S("photo", "fair"))})
beat({"shots": [{"card": "quote_fad"}]})
beat({"tag": "Milk chocolate &middot; a Swiss luxury", "shots": shots(ids[17], S("px", 28115), S("px", 44022, at="Nobody in America"))})
beat({"shots": shots(ids[18], S("photo", "hershey"), S("px", 98283, at="He kept only")),
      "numbers": [{"big": "$1,000,000", "small": "Lancaster Caramel, sold August 10, 1900", "from": frac(ids[18], "for one million")}]})
beat({"tag": "Hershey, Pennsylvania", "shots": shots(ids[19], S("px", 180690), S("photo", "cocoa_room", at="built a huge factory"),
                                                    S("photo", "hershey_town", at="A whole town"))})
beat({"shots": shots(ids[20], S("px", 98283, {"at": 5.0})),
      "numbers": [{"big": "$11.7 BILLION", "small": "Hershey net sales, 2025", "from": frac(ids[20], "eleven point")}]})

# ---------- 3. DISNEY ----------
beat({"tag": "Walt Disney &middot; 1934", "shots": shots(ids[21], S("photo", "disney_mickey"), S("px", 9597, at="Then Walt decided"))})
beat({"shots": [{"card": "disney_cost"}]})
beat({"shots": [{"card": "folly"}]})
beat({"shots": shots(ids[24], S("photo", "disney"), S("px", 144961, at="And with the film"))})
beat({"tag": "Bank of America", "shots": shots(ids[25], S("px", 20857)),
      "numbers": [{"big": "$250,000", "small": "one more loan, to finish the film", "from": frac(ids[25], "two hundred fifty")}]})
beat({"shots": shots(ids[26], S("px", 9597), S("px", 28014, at="Then he turned"))})
beat({"shots": [{"card": "quote_rosenberg"}]})
beat({"tag": "December 21, 1937", "shots": shots(ids[28], S("px", 144961), S("px", 197970, at="In its first release")),
      "numbers": [{"big": "$8 MILLION+", "small": "first release &middot; the biggest movie of 1938", "from": frac(ids[28], "more than eight")}]})

# ---------- 4. IBM ----------
beat({"tag": "IBM &middot; early 1960s", "shots": shots(ids[29], S("photo", "s360_panel"), S("photo", "s360_japan", at="But its computers"),
                                                         S("px", 1335, at="If a customer"))})
beat({"tag": "Thomas J. Watson Jr.", "shots": shots(ids[30], S("photo", "watson_jr"), S("photo", "s360", at="decided to throw"))})
beat({"shots": [{"card": "ibm_cost"}]})
beat({"shots": [{"card": "quote_watson"}]})
beat({"tag": "April 7, 1964", "shots": shots(ids[33], S("photo", "s360")),
      "numbers": [{"big": "1,000+", "small": "System/360s ordered within four weeks", "from": frac(ids[33], "Within four weeks")}]})
beat({"shots": shots(ids[34], S("photo", "s360_japan"), S("card", "payroll", at="By the spring"), S("px", 204306, at="It quietly")),
      "numbers": [{"big": "$370 MILLION", "small": "of new stock, sold quietly &middot; 1966", "from": frac(ids[34], "three hundred seventy")}]})
beat({"shots": shots(ids[35], S("card", "ibm_rev"), S("photo", "s360_panel", at="and the System/360"))})

# ---------- 5. BOEING ----------
beat({"tag": "1965", "shots": shots(ids[36], S("px", 33386), S("photo", "trippe", at="Juan Trippe"), S("photo", "allen", at="He took it"))})
beat({"shots": [{"card": "handshake"}]})
beat({"shots": shots(ids[38], S("px", 204453)),
      "numbers": [{"big": "25 JUMBO JETS", "small": "Pan Am's order, 1966 &middot; due in three years", "from": frac(ids[38], "ordered twenty-five")}]})
beat({"tag": "Everett, Washington", "shots": shots(ids[39], S("photo", "b747_proto"), S("photo", "everett", at="So it built")),
      "numbers": [{"big": "No. 1", "small": "the largest building in the world, by volume", "from": frac(ids[39], "By volume")}]})
beat({"shots": shots(ids[40], S("px", 276047)),
      "numbers": [{"big": "$1 BILLION", "small": "borrowed for the 747, by 1970", "from": frac(ids[40], "borrowed a billion")}]})
beat({"shots": [{"card": "zero_orders"}]})
beat({"tag": "T. A. Wilson &middot; Boeing's new boss, 1968", "shots": shots(ids[42], S("photo", "allen"))})
beat({"shots": shots(ids[43], S("px", 200123)),
      "numbers": [{"big": "&minus;60%", "small": "Boeing's workforce, 1968&ndash;1971", "from": frac(ids[43], "more than sixty")}]})
beat({"shots": [{"card": "billboard"}]})
beat({"shots": shots(ids[45], S("px", 33386, {"at": 9.0}), S("px", 204453, at="and Boeing built")),
      "numbers": [{"big": "1,574", "small": "747s built &middot; the last delivered in 2023", "from": frac(ids[45], "one thousand five")}]})

# ---------- 6. HYUNDAI ----------
beat({"tag": "South Korea &middot; 1971", "shots": shots(ids[46], S("px", 63189), S("photo", "chung", at="ran Hyundai"),
                                                          S("px", 7338, at="He wanted to build"))})
beat({"tag": "London &middot; 1971", "shots": shots(ids[47], S("px", 21472), S("photo", "chung", at="To win over"))})
beat({"shots": shots(ids[48], S("card", "turtle"), S("px", 79147, at="We built ships"))})
beat({"shots": [{"card": "barclays"}]})
beat({"tag": "Ulsan, South Korea", "shots": shots(ids[50], S("px", 70796), S("px", 95239, at="A Greek shipowner")),
      "numbers": [{"big": "2 SUPERTANKERS", "small": "ordered from a shipyard that didn't exist yet", "from": frac(ids[50], "ordered two")}]})
beat({"shots": [{"card": "hyundai_dates"}]})
beat({"shots": shots(ids[52], S("photo", "ulsan")),
      "numbers": [{"big": "5,000 SHIPS", "small": "HD Hyundai, 2025 &middot; a world first", "from": frac(ids[52], "five thousand")}]})

# ---------- 7. SAMSUNG ----------
beat({"tag": "Tokyo &middot; February 1983", "shots": shots(ids[53], S("px", 13370), S("px", 243075, at="made an announcement"),
                                                             S("px", 47221, at="Samsung would"))})
beat({"tag": "Lee Byung-chul &middot; Samsung's founder", "shots": shots(ids[54], S("photo", "lee"))})
beat({"shots": shots(ids[55], S("px", 29483), S("px", 181114, at="and the chip market"))})
beat({"shots": [{"card": "five_reasons"}]})
beat({"shots": shots(ids[57], S("px", 365154)),
      "numbers": [{"big": "6 MONTHS", "small": "to Samsung's first memory chip", "from": 0.05}]})
beat({"shots": [{"card": "dram_price"}]})
beat({"shots": shots(ids[59], S("px", 33805)),
      "numbers": [{"big": "&#8361;130 BILLION", "small": "Samsung's losses on chips", "from": 0.1}]})
beat({"tag": "Lee Byung-chul &middot; 1910&ndash;1987", "shots": shots(ids[60], S("photo", "lee"), S("px", 47215, at="Some of Samsung"))})
beat({"shots": shots(ids[61], S("px", 311619)),
      "numbers": [{"big": "No. 1", "small": "in memory chips, 1992&ndash;2025", "from": frac(ids[61], "number one")}]})

# ---------- 8. INTEL ----------
beat({"tag": "Intel &middot; founded 1968", "shots": shots(ids[62], S("photo", "i386"), S("photo", "intel_leaders", at="Intel was founded"),
                                                            S("px", 181114, at="By the 1980s"))})
beat({"shots": [{"card": "intel1985"}]})
beat({"tag": "Andy Grove &middot; Intel's president", "badge_sec": sec(ids[64], "Grove asked him"),
      "shots": shots(ids[64], S("photo", "grove"), S("card", "question", at="Grove asked him"))})
beat({"shots": [{"card": "quote_moore"}]})
beat({"shots": [{"card": "quote_grove"}]})
beat({"shots": shots(ids[67], S("px", 47222), S("px", 1311, at="It closed")),
      "numbers": [{"big": "7,200 JOBS", "small": "cut &middot; and eight plants closed", "from": frac(ids[67], "seven thousand")}]})
beat({"shots": [{"card": "quote_toughest"}]})
beat({"shots": shots(ids[69], S("photo", "i386", {}), S("px", 13370, at="By the early")),
      "numbers": [{"big": "No. 1", "small": "the world's biggest chipmaker, early 1990s", "from": frac(ids[69], "the biggest chipmaker")}]})

# ---------- 9. FUJIFILM ----------
beat({"tag": "Fujifilm &middot; 2000", "shots": shots(ids[70], S("px", 184133), S("px", 40890, at="and as much")),
      "numbers": [{"big": "60% &middot; 70%", "small": "film's share of Fujifilm's sales &middot; profit", "from": frac(ids[70], "sixty percent")}]})
beat({"tag": "Shigetaka Komori &middot; president, 2000", "shots": shots(ids[71], S("photo", "komori"))})
beat({"shots": shots(ids[72], S("px", 8255), S("photo", "kodak", at="Kodak")),
      "numbers": [{"big": "BANKRUPT", "small": "Kodak, January 2012", "from": frac(ids[72], "filed for")}]})
beat({"shots": shots(ids[73], S("photo", "komori"), S("px", 192281, at="and bought")),
      "numbers": [{"big": "5,000+ JOBS", "small": "cut at Fujifilm", "from": frac(ids[73], "cut more than")}]})
beat({"shots": [{"card": "quote_komori"}]})
beat({"shots": shots(ids[75], S("px", 197486), S("px", 103255, at="That became"), S("px", 40487, at="Its chemistry"),
                     S("px", 57049, at="medicines"))})
beat({"shots": shots(ids[76], S("px", 197483)),
      "numbers": [{"big": "&yen;3.36 TRILLION", "small": "record revenue &middot; year to March 2026", "from": frac(ids[76], "record revenue")},
                  {"big": "&yen;1 TRILLION+", "small": "from health care alone", "from": frac(ids[76], "Health care")}]})

# ---------- 10. NVIDIA ----------
beat({"tag": "Nvidia &middot; 1995", "shots": shots(ids[77], S("px", 8064), S("photo", "dreamcast", at="Sega's next"),
                                                     S("photo", "huang", at="its CEO"), S("px", 49050, at="The rest of"))})
beat({"shots": shots(ids[78], S("photo", "huang2"))})
beat({"shots": [{"card": "quote_huang"}]})
beat({"shots": shots(ids[80], S("photo", "dreamcast")),
      "numbers": [{"big": "$5 MILLION", "small": "Sega's investment &middot; about six more months", "from": frac(ids[80], "invested")}]})
beat({"shots": shots(ids[81], S("px", 1311)),
      "numbers": [{"big": "100 &rarr; 50", "small": "Nvidia's employees", "from": frac(ids[81], "half of")}]})
beat({"shots": [{"card": "quote_30days"}]})
beat({"shots": shots(ids[83], S("px", 365154), S("px", 1625, at="So they tested"), S("card", "no_prototype", at="and ordered production"))})
beat({"tag": "August 1997 &middot; RIVA 128", "shots": shots(ids[84], S("px", 8064)),
      "numbers": [{"big": "1 MONTH", "small": "of payroll left", "from": frac(ids[84], "down to one month")},
                  {"big": "1 MILLION", "small": "sold in its first four months", "from": frac(ids[84], "It sold")}]})
beat({"shots": shots(ids[85], S("px", 311619), S("px", 13370, at="This October")),
      "numbers": [{"big": "~$15 MILLION", "small": "what Sega sold its stake for", "from": 0.04},
                  {"big": "$5.17 TRILLION", "small": "Nvidia, October 2026 &middot; No. 1 on Earth", "from": frac(ids[85], "five point one seven")}]})

# ---------- PAYOFF ----------
beat({"shots": shots(ids[86], S("px", 55731, {"at": 0.5}), S("card", "quote_smith", at="Remember what"))})
beat({"shots": shots(ids[87], S("card", "why"), S("card", "standing_still", at="From the outside"))})
beat({"tag": "To be fair", "shots": shots(ids[88], S("px", 141507), S("px", 55661, at="But when"))})
# ---------- CLOSE ----------
beat({"shots": [{"card": "close"}]})
assert len(B) == len(ids), (len(B), len(ids))

cards = {
    "reason": {"type": "statement", "dark": True, "big": ["HE HAD", "A REASON."], "size": 160,
               "small": "the same one behind every bet in this video"},
    "turn": {"type": "list", "big": "10 BETS", "small": "that could have sunk the whole company", "items":
             ["FedEx", "Hershey's", "Disney", "IBM", "Boeing", "Hyundai", "Samsung", "Intel", "Fujifilm", "Nvidia"]},
    "gd_no": {"type": "statement", "big": ["GENERAL DYNAMICS:", "NO."], "size": 140,
              "small": "Smith asked its board to invest in FedEx, 1973"},
    "name_frock": {"type": "statement", "big": ["ROGER FROCK"], "size": 150,
                   "small": "FedEx's first chief operating officer &middot; &ldquo;You took our last $5,000?&rdquo;"},
    "quote_smith": {"type": "quote", "text": "What difference does it make? Without the funds for the fuel companies, we couldn't have flown anyway.",
                    "who": "Fred Smith, as told by Roger Frock"},
    "true": {"type": "statement", "big": ["IT WAS TRUE."], "size": 160,
             "small": "Fred Smith, asked live on a podcast by his son, 2021"},
    "quote_fad": {"type": "quote", "text": "Caramels are a fad. Chocolate is permanent.",
                  "who": "Milton Hershey, as reported"},
    "disney_cost": {"type": "bars", "title": "Snow White's budget", "rows": [
        {"label": "The plan, 1934", "value": 250000, "text": "$250,000"},
        {"label": "The real cost", "value": 1488423, "text": "$1,488,423", "accent": True}],
        "note": "almost six times the plan"},
    "folly": {"type": "statement", "dark": True, "big": ["&ldquo;DISNEY'S", "FOLLY.&rdquo;"], "size": 160,
              "small": "what Hollywood called it"},
    "quote_rosenberg": {"type": "quote", "text": "Walt, that thing is going to make a hatful of money.",
                        "who": "Joseph Rosenberg, Bank of America"},
    "ibm_cost": {"type": "ledger", "title": "The System/360 bet", "highlight": 0, "rows": [
        ["The cost", "about $5 billion"], ["IBM's revenue, 1962", "about $2.6 billion"],
        ["Fortune", "&ldquo;IBM's $5,000,000,000 Gamble&rdquo;"]]},
    "quote_watson": {"type": "quote", "text": "The biggest, riskiest decision I ever made.",
                     "who": "Thomas J. Watson Jr., Father, Son &amp; Co., 1990"},
    "payroll": {"type": "statement", "dark": True, "big": ["MISSING", "PAYROLL?"], "size": 160,
                "small": "IBM, spring 1966 &middot; for the first time in its history"},
    "ibm_rev": {"type": "bars", "title": "IBM's revenue", "rows": [
        {"label": "1964", "value": 3.2, "text": "$3.2 billion"},
        {"label": "1970", "value": 7.5, "text": "$7.5 billion", "accent": True}]},
    "handshake": {"type": "ledger", "title": "The story goes · 1965", "rows": [
        ["Trippe", "&ldquo;If you build it, I'll buy it.&rdquo;"],
        ["Allen", "&ldquo;If you buy it, I'll build it.&rdquo;"]], "highlight": 1},
    "zero_orders": {"type": "statement", "dark": True, "big": ["1970:", "ZERO ORDERS."], "size": 160,
                    "small": "from U.S. airlines, for any Boeing plane"},
    "billboard": {"type": "statement", "big": ["WILL THE LAST PERSON", "LEAVING SEATTLE &mdash;", "TURN OUT THE LIGHTS."],
                  "size": 110, "small": "a billboard near Seattle's airport, April 1971"},
    "turtle": {"type": "statement", "big": ["500 WON.", "THE TURTLE SHIP."], "size": 140,
               "small": "on the banknote: Korea's armored warship of the 1500s"},
    "barclays": {"type": "statement", "big": ["BARCLAYS:", "BRING US A CUSTOMER."], "size": 120,
                 "small": "the one condition for the loan, 1971"},
    "hyundai_dates": {"type": "dates", "rows": [["1972", "March: ground broken"], ["1974", "shipyard + 2 tankers, done"]]},
    "five_reasons": {"type": "statement", "big": ["&ldquo;FIVE REASONS WHY", "SAMSUNG CANNOT DO", "SEMICONDUCTORS&rdquo;"],
                     "size": 110, "small": "a report from a Japanese research institute, 1983"},
    "dram_price": {"type": "bars", "title": "Price of a 64K memory chip", "rows": [
        {"label": "1984", "value": 4, "text": "$4"},
        {"label": "Mid-1985", "value": 0.3, "text": "30&cent;", "accent": True}]},
    "intel1985": {"type": "ledger", "title": "Intel, 1985", "highlight": 1, "rows": [
        ["Revenue", "down 16%"], ["Profit", "one cent a share"]]},
    "question": {"type": "statement", "big": ["WHAT WOULD", "A NEW CEO DO?"], "size": 150,
                 "small": "Andy Grove's question to Gordon Moore, 1985"},
    "quote_moore": {"type": "quote", "text": "He would get us out of memories.",
                    "who": "Gordon Moore, as told in Only the Paranoid Survive"},
    "quote_grove": {"type": "quote", "text": "Why shouldn't you and I walk out the door, come back and do it ourselves?",
                    "who": "Andy Grove, Only the Paranoid Survive, 1996"},
    "quote_toughest": {"type": "quote", "text": "It was, without question, the toughest year in Intel's history.",
                       "who": "Intel's letter to shareholders, 1986"},
    "quote_komori": {"type": "quote", "text": "We saw expenditures for restructuring as a temporary price for survival.",
                     "who": "Shigetaka Komori, Fujifilm"},
    "quote_huang": {"type": "quote", "text": "I needed Sega to pay us in whole or Nvidia would be out of business.",
                    "who": "Jensen Huang, 2023"},
    "quote_30days": {"type": "quote", "text": "Our company is thirty days from going out of business.",
                     "who": "the saying inside Nvidia, 1990s"},
    "no_prototype": {"type": "statement", "big": ["NO PROTOTYPE."], "size": 170,
                     "small": "the RIVA 128 went straight to production"},
    "why": {"type": "ledger", "title": "Before the bet", "rows": [
        ["FedEx", "no money for fuel"], ["Intel", "memory was losing"],
        ["Fujifilm", "film was dying"], ["Nvidia", "the first chip was wrong"]]},
    "standing_still": {"type": "statement", "dark": True, "big": ["STANDING STILL", "WAS THE BIGGER RISK."], "size": 120,
                       "small": "from the inside"},
}

photos = {
    "smith": "File:Frederick Smith screenshot.png",
    "hershey": "File:Milton S. Hershey c1905.jpg",
    "caramel_factory": "File:Lancaster Caramel Hershsey.jpg",
    "fair": "File:Chicago World's Columbian Exposition, 1893 (2574825247).jpg",
    "cocoa_room": "File:Industries of War - Cocoa - INDUSTRIES OF WAR. Mixing room in a big chocolate factory - NARA - 31487947.jpg",
    "hershey_town": "File:Hershey High School Home of the Hershey Chocolate Co Hershey Pa A.jpg",
    "disney_mickey": "File:Walt Disney with Mickey Mouse drawing.jpg",
    "disney": "File:Walt disney portrait.jpg",
    "s360": "File:IBM System 360 (4358133497).jpg",
    "s360_japan": "File:IBM System 360 at IBM Japan head office.jpg",
    "s360_panel": "File:IBM System 360 model 40 panel.jpg",
    "watson_jr": "File:Thomas John Watson Jr., 1937.jpg",
    "trippe": "File:Juan Trippe with Stratocruiser.jpg",
    "allen": "File:William McPherson Allen (4727306783).jpg",
    "b747_proto": "File:Boeing 747 prototype.JPG",
    "everett": "File:Boeing Everett Plant.jpg",
    "chung": "File:Chung Ju-yung (Cropped).jpg",
    "ulsan": "File:Hyundai Heavy Industries Ulsan Shipyard from Jujeon Beacon Mound - 2023-07-24.jpg",
    "lee": "File:Lee Byung-chul.jpg",
    "i386": "File:I386DX-25 IV SX543 + i387DX 16-33.jpg",
    "intel_leaders": "File:Intel Leaders.jpg",
    "grove": "File:Andy Grove in His Office.jpg",
    "komori": "File:Shigetaka Komori (2015).jpg",
    "kodak": "File:The Kodak Factory, Harrow (6448693205).jpg",
    "dreamcast": "File:Sega-Dreamcast-Console-FL.jpg",
    "huang": "File:Nvidia CEO Jensen Huang gestikuliert.jpg",
    "huang2": "File:Josep Borrell with NVIDIA CEO and founder Jensen Huang (2024).jpg",
}

chapters = {"s02": ["1", "FedEx"], "s03": ["2", "Hershey's"], "s04": ["3", "Disney"], "s05": ["4", "IBM"],
            "s06": ["5", "Boeing"], "s07": ["6", "Hyundai"], "s08": ["7", "Samsung"], "s09": ["8", "Intel"],
            "s10": ["9", "Fujifilm"], "s11": ["10", "Nvidia"]}
youtube_chapters = [["s00", "Intro"], ["s02", "1. FedEx: the blackjack table"], ["s03", "2. Hershey: selling the caramel company"],
                    ["s04", "3. Disney: Snow White"], ["s05", "4. IBM: the System/360"], ["s06", "5. Boeing: the 747"],
                    ["s07", "6. Hyundai: a shipyard on an empty beach"], ["s08", "7. Samsung: memory chips"],
                    ["s09", "8. Intel: walking out of memory"], ["s10", "9. Fujifilm: life after film"],
                    ["s11", "10. Nvidia: thirty days from going out of business"], ["s12", "Why they bet"]]
music = [
    {"segments": ["s00", "s01", "s02"], "track": "tension", "offset": 0},
    {"segments": ["s03"], "track": "curious-main", "offset": 0},
    {"segments": ["s04"], "track": "upbeat-list", "offset": 0},
    {"segments": ["s05"], "track": "tension", "offset": 0},
    {"segments": ["s06"], "track": "triumphant", "offset": 0},
    {"segments": ["s07"], "track": "curious-main", "offset": 40},
    {"segments": ["s08"], "track": "tension", "offset": 40},
    {"segments": ["s09"], "track": "upbeat-list", "offset": 50},
    {"segments": ["s10"], "track": "curious-main", "offset": 0},
    {"segments": ["s11"], "track": "tension", "offset": 30},
    {"segments": ["s12", "s13"], "track": "warm-outro", "offset": 0},
]

crops = {"cocoa_room": [0.442, 0.107, 0.906, 0.792]}  # the photo without NARA's mount and typed label
plan = {"photos": photos, "crops": crops, "chapters": chapters, "youtube_chapters": youtube_chapters, "music": music,
        "cards": cards, "beats": B}
used_cards = {s["card"] for b in B.values() for s in b["shots"] if "card" in s}
missing = used_cards - set(cards) - {"close"}
assert not missing, missing
used_photos = {s["photo"] for b in B.values() for s in b["shots"] if "photo" in s}
assert used_photos == set(photos), (used_photos ^ set(photos))
for bid, spec in B.items():
    total = sum(s.get("sec", 0) for s in spec["shots"])
    dur = next_start[bid] - start_of[bid]
    if total > dur - 0.8:
        raise SystemExit(f"{bid}: fixed shots {total:.1f}s leave too little of {dur:.1f}s")
    for s in spec["shots"]:
        if "sec" in s and s["sec"] < 1.2:
            print(f"warning {bid}: short shot {s}")
(ROOT / "scripts" / NAME / "visuals.json").write_text(json.dumps(plan, indent=1, ensure_ascii=False) + "\n")
print("beats", len(B), "cards", len(cards), "photos", len(photos),
      "px", len({s['px'] for b in B.values() for s in b['shots'] if 'px' in s}))
