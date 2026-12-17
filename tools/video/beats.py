"""Split a video script (scripts/NN-name/script.md) into segments and beats.

A beat is one [ON SCREEN: ...] note plus the narration that follows it, up to the next note or heading.
Segments are the `## ` sections after the first `---`.
"""
import re
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]

# How the voice should say words it tends to get wrong. Applied to narration only, never to the script.
PRONUNCIATION = {
    "UK-92480": "U.K. nine-two-four-eight-zero",
    "1401 computer": "fourteen-oh-one computer",
    "Merthyr Tydfil": "Merther Tidvil",
    "Chavannes": "Shavahn",
    "BASF": "B.A.S.F.",
    "CD&R": "C.D. and R.",
    "TSMC": "T.S.M.C.",
    "K.T. Li": "Kay-Tee Lee",
    "Chongqing": "Chong-ching",
    # video 3: read as "us", run together, or anglicized
    "US Shoe": "U.S. Shoe",
    "the US and Ireland": "the U.S. and Ireland",
    "EssilorLuxottica": "Essilor Luxottica",
    "Bausch and Lomb": "Bosh and Lomb",
    # video 4: TTS tends to say "Ick-an"; it's "eye-KAHN"
    "Icahn": "Eye-kahn",
    # video 6: acronyms read as words, and the French names
    "GI Bill": "G.I. Bill",
    "a US state": "a U.S. state",
    "DFS": "D.F.S.",
    "LVMH": "L.V.M.H.",
    "Mr Inside": "Mister Inside",
    "Mr Outside": "Mister Outside",
    "Villefranche": "Veel-fransh",
    "Moët": "Mo-ett",
    # video 7: the chain's real name, read as words
    "Only $1.00": "Only One Dollar",
    # video 8: GROO-en, not "Grün"; ee-DYE-nuh; and all-caps names read as letters
    "Gruen": "Groo-en",
    "Grünbaum": "Groon-bowm",
    "Edina": "Ee-dye-nuh",
    "LIFE magazine": "Life magazine",
    "JCPenney": "J.C. Penney",
    # video 10: all caps reads as letters (whole phrases, so "Times" and "Time Warner" captions stay as they are)
    "TIME magazine": "Time magazine",
    "as TIME put it": "as Time put it",
    "TIME reported": "Time reported",
    "He told TIME": "He told Time",
    "and TIME ran": "and Time ran",
    "TIME wrote": "Time wrote",
    # video 16: unusual proper nouns and an acronym read as a word
    "Haloid": "Hal-oyd",
    "Battelle": "Buh-tell",
    "xerography": "zuh-rog-ruh-fee",
    "Xerography": "Zuh-rog-ruh-fee",
    "electrophotography": "electro-photography",
    "the NAACP": "the N-double-A-C-P",
    "Bremen": "Bray-men",
    "Mondelez": "Mon-deh-leez",
    # video 11: a digit inside a quote, and two names TTS tends to anglicize
    "at age 35, still": "at age thirty-five, still",
    "Fleischer": "Fly-sher",
    "Denver Gillen": "Denver Gill-en",
    # video 12: KROO-ger, not "Kroy-ger"; the Swedish company name; letters, not a word; "zin"
    "Kreuger": "Kroo-ger",
    "Svenska Tändsticks": "Svenska Tend-sticks",
    "ITT": "I.T.T.",
    "Zyn": "Zin",
    # video 13: the container pioneer's surname is muh-KLAYN (rhymes with "lane"), not "muh-kleen"
    "McLean": "McLane",
    # video 15: the Swiss Goldfish baker's name, and the place-named cookie
    "Kambly": "Kam-blee",
    "Sausalito": "Saw-sah-lee-toh",
    # pacing: video 6's last quote came out rushed (203 wpm); keys are matched within one beat
    "In his words: \"It's a lot more fun to give while you live than give while you're dead.\"":
        "... In his words... \"It's a lot more fun to give while you live... than give while you're dead.\"",
    # pacing: video 8's three summing-up lines came out at 202-219 wpm (s00b3, s04b4, s07b4)
    "And in those same months, the Daytons' company, the family that had paid for his mall, was selling its malls, and putting the money into stores like this one.":
        "And in those same months... the Daytons' company, the family that had paid for his mall... was selling its malls... and putting the money into stores like this one.",
    "That's the mall's business model in one line: the big stores bring the crowds, and the small shops pay the rent.":
        "That's the mall's business model, in one line... the big stores bring the crowds... and the small shops pay the rent.",
    "So the family now had both: the department store at the end of the mall, and the discount store that undercut it.":
        "So the family now had both... the department store at the end of the mall... and the discount store that undercut it.",
    # pacing: the closing line came out rushed
    "If you want the next story, subscribe. I'll see you": "If you want the next story... subscribe. ... I'll see you",
}


def project(name):
    return ROOT / "scripts" / name


def load(name):
    text = (project(name) / "script.md").read_text()
    body = text.split("\n---\n", 1)[1]
    segments = []
    for block in re.split(r"(?m)^## ", body)[1:]:
        title, _, rest = block.partition("\n")
        title = re.sub(r"\s*\(\d+:\d\d–\d+:\d\d\)", "", title).strip()
        beats = []
        for m in re.finditer(r"\[ON SCREEN:(.*?)\]\s*(.*?)(?=\n\[ON SCREEN:|\Z)", rest, re.S):
            narration = " ".join(line.strip() for line in m.group(2).split("\n")
                                 if line.strip() and line.strip() != "---")
            beats.append({"id": f"s{len(segments):02d}b{len(beats)}",
                          "note": " ".join(m.group(1).split()), "text": narration})
        segments.append({"id": f"s{len(segments):02d}", "title": title, "beats": beats})
    return segments


def spoken(text):
    for written, said in PRONUNCIATION.items():
        text = text.replace(written, said)
    return text
