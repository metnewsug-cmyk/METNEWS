"""Checks every AI draft before it can reach the site.
A draft fails if it: breaks the schema, invents numbers, copies the source,
quotes too much, or mislabels the continent/section."""
import re

CONTS = ["africa", "americas", "europe", "mideast", "asia", "global"]
ART = ["ball", "trophy", "mic", "vinyl", "speaker", "pump", "chart", "money", "ballot", "capitol", "africa", "dress", "sneaker", "phone", "bulb", "hoop", "car", "watch", "stadium", "health", "dove", "candle", "calendar", "ship", "mask", "rocket", "chip", "chess", "helmet", "thermo", "globe", "headphones", "guitar", "drum", "piano", "cassette", "decks", "spotlight", "ticket", "medal", "boot", "whistle", "racket", "glove", "flagchk", "jersey", "coins", "bank", "calculator", "piggy", "briefcase", "barrel", "factory", "bag", "card", "gavel", "scales", "podium", "megaphone", "newspaper", "document", "passport", "flagpole", "crown", "shield", "laptop", "robot", "satellite", "tower", "battery", "camera", "turbine", "solar", "umbrella", "flame", "tree", "mountain", "suncloud", "microscope", "atom", "leaf", "plane", "train", "mappin", "suitcase", "compass", "book", "cup", "clapper", "popcorn", "palette", "pot", "pill", "stethoscope", "heart", "handbag", "sunglasses", "hanger", "hat", "flower", "anchor", "crate", "planet"]
LIMITS = {"tag": 30, "title": 120, "hook": 220, "body": 900, "take": 450, "stat": 10, "statLabel": 90, "c": 60}
LABELS = ["Why this matters", "What this means next", "Next up", "Our call", "What to watch"]
WORDNUM = {"one": "1", "two": "2", "three": "3", "four": "4", "five": "5", "six": "6", "seven": "7", "eight": "8", "nine": "9", "ten": "10"}


def _norm_nums(text):
    """All numbers in a text, normalised: '1,727' -> '1727', '4.2%' -> '4.2'."""
    return {n.replace(",", "") for n in re.findall(r"\d[\d,]*(?:\.\d+)?", text)}


def _tokens(text):
    return re.findall(r"[a-z0-9']+", text.lower())


def _copied_run(draft, source, n=8):
    """Longest-run check: does the draft share n+ consecutive words with the source?"""
    s = _tokens(source)
    grams = {tuple(s[i:i + n]) for i in range(len(s) - n + 1)}
    d = _tokens(draft)
    for i in range(len(d) - n + 1):
        if tuple(d[i:i + n]) in grams:
            return " ".join(d[i:i + n])
    return None


def check_story(d, source, it):
    p = []
    s = {}
    for k in ["tag", "title", "hook", "body", "take", "stat", "statLabel"]:
        v = re.sub(r"\s+", " ", str(d.get(k, "")).strip())
        if not v:
            p.append(f"'{k}' is empty")
        if len(v) > LIMITS[k]:
            p.append(f"'{k}' is {len(v)} characters, max {LIMITS[k]}")
        s[k] = v
    if d.get("label") not in LABELS:
        p.append("label is not one of the allowed labels")
    s["label"] = d.get("label")
    art = d.get("art")
    s["art"] = art if art in ART else "globe"
    aud = [a for a in d.get("aud", []) if a in ("young", "grown")]
    s["aud"] = aud or ["young", "grown"]

    cont, cat = d.get("continent"), d.get("cat")
    if cont not in CONTS:
        p.append("continent missing")
    if cat not in ("africa", "world", "sports", "music", "fashion", "life"):
        p.append("cat missing")
    if cat == "africa" and cont != "africa":
        p.append("cat 'africa' is only for stories in Africa")
    if cat == "world" and cont == "africa":
        p.append("news from Africa uses cat 'africa', not 'world'")
    s["cat"], s["cont"] = cat, cont
    if cont == "africa":
        if d.get("reg") not in ("west", "east", "south", "north", "central", "pan"):
            p.append("African story needs reg")
        s["reg"] = d.get("reg")
        if d.get("c"):
            s["c"] = d["c"][:LIMITS["c"]]
        if cat == "africa":
            s["sub"] = d.get("sub") if d.get("sub") in ("politics", "business", "startups", "tragedy") else "politics"
    else:
        s["wr"] = cont
    if cat == "world":
        if d.get("wt") not in ("conflict", "economy", "tech", "politics", "climate"):
            p.append("world story needs wt")
        s["wt"] = d.get("wt")
    if cat == "music":
        s["g"] = d.get("g") or "global"

    # 1. no invented numbers
    src_nums = _norm_nums(source.replace(" ", ""))
    allowed_extra = {"1", "2", "3", "4", "5", "6", "7", "8", "9", "10"}
    draft = " ".join(s.get(k, "") for k in ["title", "hook", "body", "take", "stat", "statLabel"])
    bad = sorted(n for n in _norm_nums(draft) if n not in src_nums and n not in allowed_extra)
    if bad:
        p.append(f"these numbers are not in the source: {', '.join(bad[:6])}")

    # 2. no copying
    for k in ["title", "hook", "body", "take"]:
        run = _copied_run(s.get(k, ""), source)
        if run:
            p.append(f"'{k}' copies the source word for word ('{run}'); rewrite it in your own words")
            break

    # 3. quotes: max one, under 15 words, and it must really be in the source
    quotes = re.findall(r"[\"“”]([^\"“”]{3,})[\"“”]", s.get("body", "") + " " + s.get("take", "") + " " + s.get("hook", ""))
    if len(quotes) > 1:
        p.append("more than one direct quote")
    for q in quotes:
        if len(q.split()) >= 15:
            p.append("a quote is 15+ words")
        if q.lower().strip(" .,") not in source.lower():
            p.append("a quote does not appear in the source")

    # 4. no shouting or hype
    if "!" in s.get("title", "") + s.get("hook", ""):
        p.append("no exclamation marks")
    return s, p
