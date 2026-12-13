#!/usr/bin/env python3
"""Write visuals.json for video 9. The progressive ledgers (the flips, the seven sales, the $2,000 example) are
easier to keep consistent as code than by hand. Run it again after any edit: python3 scripts/09-simmons-mattress/build_visuals.py
"""
import json
from pathlib import Path

photos = {
    "zalmon": "File:Zalmon Simmons.png",
    "chief": "File:Zalmon G. Simmon II, The Chief.jpg",
    "chief2": "File:Zalmon G. Simmons II.jpg",
    "roosevelt_ad": "File:Simmons - Eleanor Roosevelt - May 1927 Vogue.jpg",
    "wyeth_1948": "File:Only Simmons makes Beautyrest, 1948.jpg",
    "pikes_timber": "File:Crossing the timber line, Pike's Peak railway-LCCN2008676315.jpg",
    "pikes_summit_1900": "File:Detroit Publishing - Summit, cog wheel train, Manitou and Pike's Peak Railway, Colo..jpg",
    "loco_1": "File:Manitou & Pike's Peak Railway - 1 steam locomotive (Baldwin 0-4-2T) 1 (22811471315).jpg",
    "pikes_today": "File:Pikes Peak Cog Railroad near the Summit.jpg",
    "simon": "File:William E Simon.jpg",
}

SALES = [["1986 · Wesray", "$120 million"], ["1989 · its workers' plan", "$241 million"],
         ["1991 · Merrill Lynch", "$32 million, for 60%"], ["1996 · Investcorp", "$265 million"],
         ["1998 · Fenway Partners", "$513 million"], ["2003 · Thomas H. Lee", "$1.1 billion"]]
FLIP = [["1986 · bought", "$120 million"], ["1989 · sold to its workers", "$241 million"],
        ["1991 · Merrill Lynch: 60%", "$32 million"]]
EXAMPLE = [["The store", "about $670"], ["The maker", "about $680"], ["Making it", "about $650"]]


def ledger(title, rows, highlight):
    return {"type": "ledger", "title": title, "highlight": highlight, "rows": rows}


def statement(big, small, size=150, dark=False):
    card = {"type": "statement", "big": big, "size": size, "small": small}
    if dark:
        card["dark"] = True
    return card


cards = {
    # hook and turn
    "price_3950": statement(["$39.50"], "the Beautyrest's price, set by the Chief · 1925", 260),
    "sold_7": statement(["SOLD 7 TIMES"], "in 23 years · 1986–2009", 170),
    "turn": {"type": "dates", "rows": [["1870", "Kenosha"], ["1925", "$39.50"], ["1986", "the first buyout"],
                                       ["2009", "bankrupt"], ["2023", "bankrupt again"]]},
    # 1
    "cheese_boxes": statement(["CHEESE BOXES"], "a factory bought to make his telegraph insulators · around 1870", 150),
    "patent": statement(["PAID IN A PATENT"], "for a bedspring woven out of wire", 130),
    "mayor": statement(["MAYOR OF KENOSHA"], "1884–1886 · and the cheese-box factory makes beds", 120),
    # 2
    "year_1888": statement(["1888"], "Simmons goes up Pikes Peak · 14,115 feet", 260),
    "two_days": statement(["TWO DAYS", "BY MULE"], "the view was grand · the trip was miserable", 150),
    "first_train": statement(["JUNE 30, 1891"], "the first train reaches the summit", 150),
    # 3
    "national": ledger("The Chief's Simmons", [["1916", "first national ad campaign"],
                                               ["From 1919", "factories across the U.S. and Canada"],
                                               ["1920s", "on the New York Stock Exchange"]], 0),
    "marshall": ledger("James Marshall's mattress · around 1900", [["Each spring", "sewn into its own pocket"],
                                                                   ["Each coil", "moves on its own"],
                                                                   ["Made", "by hand"],
                                                                   ["Sold to", "luxury hotels"]], 2),
    "machine": statement(["1922 → 1925"], "one engineer, John Franklin Gail · one machine for the pockets", 200),
    # 4
    "multiple": statement(["2× TO 4×"], "what an ordinary mattress cost, depending on the account", 220),
    "quote_ten": {"type": "quote", "text": "Other Simmons Mattresses, from $10.00 up.", "who": "Simmons ad, Vogue, May 1927"},
    "today_700": statement(["MORE THAN $700"], "the Beautyrest's 1925 price, in today's money", 150),
    "held": statement(["HE DIDN'T MOVE."], "the shops pushed back", 140, dark=True),
    "sold_units": {"type": "bars", "title": "Beautyrests sold", "rows": [
        {"label": "1925", "value": 16168, "text": "16,168"},
        {"label": "1929", "value": 464214, "text": "464,214", "accent": True}]},
    # 5
    "quote_comfort": {"type": "quote", "text": "I've never known such comfort.", "who": "Mrs. Franklin D. Roosevelt, Simmons ad, 1927"},
    "post_names": ledger("The Saturday Evening Post · 1928–29", [["Thomas Edison", "inventor"], ["Henry Ford", "carmaker"],
                                                                 ["H. G. Wells", "novelist"],
                                                                 ["George Bernard Shaw", "playwright"]], None),
    "sleep_lab": statement(["1924"], "a Simmons fellowship to study sleep · Mellon Institute, Pittsburgh", 260),
    "two_things": statement(["THE SPRINGS.", "THE NAME."], "the expensive mattress, from the start", 150),
    # 6
    "only_simmons": statement(["ONLY SIMMONS", "MAKES BEAUTYREST"], "the ads, 1948", 130),
    "size_1958": statement(["1958"], "the first king- and queen-size mattresses for the mass market", 260),
    "earnings": statement(["−50%"], "Simmons's earnings, 1973 to 1977 · and Sealy pulls ahead", 260),
    "june_1978": statement(["JUNE 1978"], "the board asks Grant Simmons to resign", 180),
    "gw_1979": statement(["GULF+WESTERN"], "the owner of Paramount Pictures takes over · 1979", 150),
    "for_sale": statement(["108 YEARS.", "4 GENERATIONS."], "then the name was for sale", 130, dark=True),
    # 7
    "owners": {"type": "route", "title": "Who owned Simmons",
               "stops": ["The Simmons family", "Gulf+Western · 1979", "Wickes · 1985", "Wesray · 1986"]},
    "wesray_120": statement(["$120 MILLION"], "Wesray and Simmons's managers buy it, almost all of it borrowed · 1986", 170),
    "flip_a": ledger("Wesray and Simmons", FLIP[:2], 1),
    "flip_b": ledger("Wesray and Simmons", FLIP, 2),
    "settled": statement(["ABOUT $15 MILLION"], "the settlement, paid to the employees' plan", 140),
    # 8
    "sales_b": ledger("Simmons, sold and sold again", SALES[:4], 3),
    "sales_c": ledger("Simmons, sold and sold again", SALES[:5], 4),
    "sales_d": ledger("Simmons, sold and sold again", SALES, 5),
    "dividends": {"type": "bars", "title": "Dividends to Thomas H. Lee", "note": "paid for with new debt", "rows": [
        {"label": "2004", "value": 137, "text": "$137 million"},
        {"label": "2007", "value": 238, "text": "$238 million", "accent": True}]},
    "debt": {"type": "bars", "title": "What Simmons owed", "rows": [
        {"label": "1991", "value": 164, "text": "$164 million"},
        {"label": "2009", "value": 1300, "text": "$1.3 billion", "accent": True}]},
    "jobs_1000": statement(["1,000 JOBS"], "cut in 2008 · more than a quarter of the workforce", 200),
    "bankrupt_2009": statement(["BANKRUPT"], "and sold for the seventh time in about two decades · 2009", 200),
    "profit_750": statement(["$750 MILLION"], "the buyout firms' profit from Simmons, by the New York Times' count", 170),
    "quote_hellyer": {"type": "quote", "text": "…none of the private equity firms were building a brand for the future.",
                      "who": "Robert Hellyer, former president of Simmons, 2009"},
    # 9
    "serta_simmons": statement(["SIMMONS + SERTA"], "rivals for decades · one owner from 2009: Ares Management", 150),
    "share_34": statement(["34%"], "Serta and Simmons, of the U.S. mattress market · 2012", 300),
    "bankrupt_2023": statement(["JANUARY 2023"], "Serta Simmons goes bankrupt, to cut $1.9 billion of debt", 170),
    "tempur": {"type": "route", "title": "The other two big names",
               "stops": ["Tempur-Pedic", "+ Sealy · 2013", "+ Mattress Firm · 2025", "Somnigroup"]},
    "mf_stores": statement(["2,100+"], "Mattress Firm stores, owned by the maker of Tempur-Pedic and Sealy", 260),
    "who_owns": ledger("Who owns the names · 2026", [["Serta", "Serta Simmons Bedding"], ["Simmons", "Serta Simmons Bedding"],
                                                     ["Sealy", "Somnigroup"], ["Tempur-Pedic", "Somnigroup"],
                                                     ["Mattress Firm", "Somnigroup"]], 4),
    "four_two": statement(["4 NAMES.", "2 COMPANIES."], "and one of them owns the stores", 140, dark=True),
    # 10
    "margins": ledger("Somnigroup's 2025 annual report", [["Its mattress maker", "51% kept as gross profit"],
                                                          ["Its stores", "33% kept as gross profit"]], None),
    "ex_make": ledger("A $2,000 mattress · our arithmetic", EXAMPLE, 2),
    "ex_store": ledger("A $2,000 mattress · our arithmetic", EXAMPLE, 0),
    "ex_maker": ledger("A $2,000 mattress · our arithmetic", EXAMPLE, 1),
    "cr_quote": {"type": "quote", "text": "Paying more doesn't guarantee a better bed.", "who": "Consumer Reports, 2015"},
    "dux": ledger("Consumer Reports, 2015: the priciest bed", [["Price", "$7,600"],
                                                                         ["Firmness", "softer than claimed"],
                                                                         ["Back support", "less consistent"]], 0),
    "cr_names": {"type": "quote", "text": "Many model names are also exclusive to a given seller…", "who": "Consumer Reports, 2015"},
    "half_off": statement(["50% OFF"], "or more, in the specialty chains' frequent sales · Consumer Reports, 2015", 240),
    "partly_real": statement(["PARTLY REAL."], "what's inside isn't the same", 170),
    # the end
    "last_line": statement(["THEY SOLD MATTRESSES.", "EVERYONE AFTER THEM", "SOLD SIMMONS."], "", 100, dark=True),
}

beats = {
    # HOOK
    "s00b0": {"shots": [{"px": 363408}], "numbers": [{"big": "$200", "small": "one price tag", "from": 0.36},
                                                      {"big": "$2,000", "small": "the other", "from": 0.64}]},
    "s00b1": {"shots": [{"photo": "chief", "sec": 5.0}, {"card": "price_3950", "sec": 4.5}, {"photo": "roosevelt_ad"}]},
    "s00b2": {"shots": [{"px": 120177, "sec": 5.0}, {"card": "sold_7"}]},
    "s01b0": {"shots": [{"card": "turn"}]},
    # 1. THE PATENT IN THE TILL
    "s02b0": {"tag": "Kenosha, Wisconsin", "shots": [{"photo": "zalmon"}]},
    "s02b1": {"shots": [{"px": 2151, "sec": 5.5}, {"card": "cheese_boxes"}]},
    "s02b2": {"shots": [{"card": "patent", "sec": 4.5}, {"px": 18148}]},
    "s02b3": {"shots": [{"px": 143326, "sec": 4.2}, {"card": "mayor"}]},
    # 2. THE MULE
    "s03b0": {"badge_sec": 6.5, "shots": [{"photo": "pikes_timber", "sec": 6.5}, {"card": "year_1888"}]},
    "s03b1": {"shots": [{"px": 190643, "sec": 4.5}, {"card": "two_days"}]},
    "s03b2": {"shots": [{"photo": "loco_1", "sec": 4.5}, {"card": "first_train", "sec": 4.3}, {"photo": "pikes_summit_1900"}],
              "numbers": [{"big": "A CHURCH CHOIR", "small": "the first passengers to the top · from Denver", "from": 0.72}]},
    "s03b3": {"shots": [{"photo": "pikes_today", "sec": 5.0}, {"px": 363408}]},
    # 3. THE CHIEF
    "s04b0": {"tag": "Zalmon G. Simmons II · “the Chief”", "shots": [{"photo": "chief"}]},
    "s04b1": {"shots": [{"px": 5807, "sec": 4.0}, {"card": "national"}]},
    "s04b2": {"shots": [{"px": 121537, "sec": 5.0}, {"card": "marshall", "sec": 9.0}, {"px": 362909}]},
    "s04b3": {"shots": [{"card": "machine", "sec": 6.0}, {"px": 146300}]},
    # 4. $39.50
    "s05b0": {"tag": "1925 · the Beautyrest", "shots": [{"px": 107573}]},
    "s05b1": {"shots": [{"photo": "chief", "sec": 6.5}, {"card": "price_3950", "sec": 4.0}, {"card": "multiple", "sec": 7.0},
                        {"card": "quote_ten", "sec": 4.0}, {"card": "today_700"}]},
    "s05b2": {"shots": [{"card": "held"}]},
    "s05b3": {"shots": [{"card": "sold_units"}]},
    # 5. THE FAMOUS NAMES
    "s06b0": {"tag": "Vogue · May 1927", "badge_sec": 9.5,
              "shots": [{"photo": "roosevelt_ad", "sec": 9.5}, {"card": "quote_comfort"}]},
    "s06b1": {"shots": [{"card": "post_names"}]},
    "s06b2": {"shots": [{"px": 42966, "sec": 5.5}, {"card": "sleep_lab"}]},
    "s06b3": {"shots": [{"px": 121537, "sec": 4.5}, {"photo": "roosevelt_ad", "sec": 3.5}, {"card": "two_things"}]},
    # 6. THE FAMILY GETS OUT
    "s07b0": {"tag": "Ladies' Home Journal · 1948", "badge_sec": 6.0,
              "shots": [{"photo": "wyeth_1948", "sec": 6.0}, {"card": "only_simmons", "sec": 3.8}, {"card": "size_1958"}]},
    "s07b1": {"shots": [{"px": 2340, "sec": 6.0}, {"card": "earnings"}]},
    "s07b2": {"shots": [{"card": "june_1978", "sec": 6.5}, {"card": "gw_1979"}]},
    "s07b3": {"shots": [{"card": "for_sale"}]},
    # 7. THE FIRST FLIP
    "s08b0": {"badge_sec": 4.5, "shots": [{"px": 120177, "sec": 4.5}, {"card": "owners", "sec": 5.5}, {"card": "wesray_120"}]},
    "s08b1": {"tag": "William E. Simon · Wesray", "badge_sec": 7.0, "shots": [{"photo": "simon", "sec": 7.0}, {"px": 208082}]},
    "s08b2": {"shots": [{"card": "flip_a"}]},
    "s08b3": {"shots": [{"card": "flip_b"}]},
    "s08b4": {"shots": [{"px": 254922, "sec": 4.5}, {"card": "settled"}]},
    # 8. SEVEN SALES
    "s09b0": {"badge_sec": 4.0, "shots": [{"px": 2340, "sec": 4.0}, {"card": "sales_b", "sec": 5.0},
                                         {"card": "sales_c", "sec": 4.6}, {"card": "sales_d"}]},
    "s09b1": {"shots": [{"px": 208082, "sec": 5.0}, {"card": "dividends"}]},
    "s09b2": {"shots": [{"card": "debt"}]},
    "s09b3": {"shots": [{"px": 63752, "sec": 2.5}, {"card": "jobs_1000", "sec": 5.0}, {"card": "bankrupt_2009"}]},
    "s09b4": {"shots": [{"card": "profit_750"}]},
    "s09b5": {"shots": [{"card": "quote_hellyer"}]},
    # 9. ONE OWNER
    "s10b0": {"badge_sec": 6.0, "shots": [{"px": 120483, "sec": 6.0}, {"card": "serta_simmons"}]},
    "s10b1": {"shots": [{"card": "share_34"}]},
    "s10b2": {"shots": [{"card": "bankrupt_2023"}]},
    "s10b3": {"shots": [{"card": "tempur", "sec": 9.5}, {"card": "mf_stores"}]},
    "s10b4": {"shots": [{"card": "who_owns", "sec": 6.5}, {"card": "four_two"}]},
    # 10. THE $1,800 QUESTION
    "s11b0": {"badge_sec": 4.5, "shots": [{"px": 363408, "sec": 4.5}, {"card": "margins"}]},
    "s11b1": {"shots": [{"card": "ex_make", "sec": 7.5}, {"card": "ex_store", "sec": 3.5}, {"card": "ex_maker"}]},
    "s11b2": {"shots": [{"card": "cr_quote", "sec": 8.0}, {"card": "dux"}]},
    "s11b3": {"shots": [{"card": "cr_names", "sec": 7.0}, {"card": "half_off"}]},
    "s11b4": {"shots": [{"px": 121537, "sec": 4.0}, {"px": 169000}]},
    "s11b5": {"shots": [{"card": "partly_real", "sec": 5.5}, {"photo": "roosevelt_ad", "sec": 4.5}, {"card": "two_things"}]},
    # THE END
    "s12b0": {"shots": [{"photo": "chief2", "sec": 6.5}, {"photo": "wyeth_1948", "sec": 6.5}, {"card": "last_line"}]},
    # CLOSE
    "s13b0": {"shots": [{"card": "close"}]},
}

chapters = {
    "s02": ["1", "The patent in the till"], "s03": ["2", "The mule"], "s04": ["3", "The Chief"],
    "s05": ["4", "$39.50"], "s06": ["5", "The famous names"], "s07": ["6", "The family gets out"],
    "s08": ["7", "The first flip"], "s09": ["8", "Seven sales"], "s10": ["9", "One owner"],
    "s11": ["10", "The $1,800 question"],
}

plan = {
    "photos": photos,
    "crops": {"pikes_timber": [0.02, 0.03, 0.98, 0.97]},
    "chapter_total": None,
    "chapters": chapters,
    "youtube_chapters": [["s00", "Intro"]] + [[sid, title] for sid, (_, title) in chapters.items()],
    # no track twice in a row; every section fits inside its 2:00 track (offset + length < 115 s)
    "music": [
        {"segments": ["s00", "s01"], "track": "tension", "offset": 0},
        {"segments": ["s02", "s03"], "track": "curious-main", "offset": 0},
        {"segments": ["s04"], "track": "upbeat-list", "offset": 0},
        {"segments": ["s05"], "track": "triumphant", "offset": 0},
        {"segments": ["s06"], "track": "upbeat-list", "offset": 60},
        {"segments": ["s07"], "track": "curious-main", "offset": 0},
        {"segments": ["s08"], "track": "tension", "offset": 0},
        {"segments": ["s09"], "track": "curious-main", "offset": 40},
        {"segments": ["s10"], "track": "tension", "offset": 50},
        {"segments": ["s11"], "track": "curious-main", "offset": 0},
        {"segments": ["s12", "s13"], "track": "warm-outro", "offset": 0},
    ],
    "cards": cards,
    "beats": beats,
}

out = Path(__file__).with_name("visuals.json")
out.write_text(json.dumps(plan, indent=1, ensure_ascii=False) + "\n")
print(f"{out}: {len(beats)} beats, {len(cards)} cards, {len(photos)} photos, "
      f"{len({s['px'] for b in beats.values() for s in b['shots'] if 'px' in s})} clips")
