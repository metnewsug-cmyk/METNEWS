"""MET NEWS wire: gathers news from RSS feeds, has a low-cost AI model rewrite
the chosen stories in MET NEWS style, checks every story, and writes a batch
file the site importer picks up.

Credits (src, url) always come from the feed, never from the AI.
Run: python wire/run.py            (needs GEMINI_API_KEY or OPENAI_API_KEY)
     python wire/run.py --dry      (picks stories, no AI calls, no files written)
"""
import argparse, datetime as dt, hashlib, html, json, math, os, re, sys, time, unicodedata
from pathlib import Path

import feedparser, requests

sys.path.insert(0, str(Path(__file__).parent))
from feeds import FEEDS
from checks import check_story, ART, CONTS

ROOT = Path(__file__).resolve().parent.parent
OUT = ROOT / "out"
STATE = OUT / "state.json"
STYLE = (Path(__file__).parent / "style.md").read_text()
UA = {"User-Agent": "Mozilla/5.0 (compatible; MetNewsWire/1.0; +https://github.com)"}

PER_RUN = int(os.getenv("STORIES_PER_RUN", "6"))
AFRICA_MAX = int(os.getenv("AFRICA_MAX_PER_RUN", "2"))
KIND_MAX = {"news": PER_RUN, "sport": 2, "music": 1, "style": 1}
MAX_AGE_H = 36
STOP = set("a an the of to in on for and or but with at by from as is are was were be been it its this that after over into new says say said will would could can may amid than more most up out".split())

now = dt.datetime.now(dt.timezone.utc)


def log(*a):
    print(*a, flush=True)


# ---------- gather ----------
def words(t):
    t = unicodedata.normalize("NFKD", t.lower())
    return [w for w in re.findall(r"[a-z0-9']+", t) if w not in STOP and len(w) > 2]


def _stems(ws):
    # "Serbia"/"Serbian", "kills"/"killed" count as the same word; bare numbers are ignored
    return {w[:5] for w in ws if not w.isdigit()}


def jacc(a, b):
    a, b = _stems(a), _stems(b)
    return len(a & b) / max(1, len(a | b))


def clean(s):
    s = html.unescape(re.sub(r"<[^>]+>", " ", s or ""))
    return re.sub(r"\s+", " ", s).strip()


def gather():
    items = []
    for f in FEEDS:
        try:
            r = requests.get(f["url"], headers=UA, timeout=20)
            r.raise_for_status()
            d = feedparser.parse(r.content)
        except Exception as e:
            log(f"  feed failed: {f['src']} {f['url']} ({e.__class__.__name__})")
            continue
        n = 0
        for e in d.entries[:40]:
            link, title = e.get("link", ""), clean(e.get("title", ""))
            if not link.startswith("http") or len(title) < 12:
                continue
            t = e.get("published_parsed") or e.get("updated_parsed")
            when = dt.datetime(*t[:6], tzinfo=dt.timezone.utc) if t else now
            age = (now - when).total_seconds() / 3600
            if age > MAX_AGE_H or age < -2:
                continue
            if re.search(r"\b(live|quiz|horoscope|recipe|deal|deals|sponsored|podcast|watch:|video:|in pictures|crossword)\b", title.lower()):
                continue
            items.append({**f, "link": link.split("#")[0], "title": title, "summary": clean(e.get("summary", ""))[:1200],
                          "age": max(age, 0), "words": words(title)})
            n += 1
        log(f"  {f['src']:<26} {f['cont']:<8} {f['kind']:<6} {n} items")
    return items


def cluster(items):
    """Group items that cover the same story; more outlets = bigger story."""
    for it in items:
        mates = {x["src"] for x in items if x is not it and jacc(it["words"], x["words"]) >= 0.34}
        it["outlets"] = 1 + len(mates)
        it["score"] = it["w"] * (1 + 0.6 * (it["outlets"] - 1)) * math.exp(-it["age"] / 14)
    return sorted(items, key=lambda x: -x["score"])


# ---------- pick ----------
def load_state():
    if STATE.exists():
        s = json.loads(STATE.read_text())
    else:
        s = {"seen": [], "published": []}
    cut = (now - dt.timedelta(days=7)).timestamp()
    s["seen"] = [x for x in s["seen"] if x["ts"] > cut]
    return s


def is_seen(it, state):
    for x in state["seen"]:
        if x["url"] == it["link"] or jacc(it["words"], x["words"]) >= 0.5:
            return True
    return False


def pick(items, state):
    """Balanced picks: the continent with the fewest recent stories goes first."""
    recent = {c: 0 for c in CONTS}
    cut = (now - dt.timedelta(hours=72)).timestamp()
    for x in state["seen"]:
        if x["ts"] > cut and x.get("cont") in recent:
            recent[x["cont"]] += 1
    pool = [it for it in items if not is_seen(it, state)]
    chosen, kinds = [], {k: 0 for k in KIND_MAX}
    queues = {c: [it for it in pool if it["cont"] == c] for c in CONTS}
    for _ in range(PER_RUN * 3):  # extra candidates as back-ups for ones that fail checks
        order = sorted(CONTS, key=lambda c: (recent[c], c == "africa"))
        got = None
        for c in order:
            if c == "africa" and sum(1 for x in chosen if x["cont"] == "africa") >= AFRICA_MAX * 2:
                continue
            q = [it for it in queues[c] if kinds[it["kind"]] < KIND_MAX[it["kind"]] * 2
                 and not any(jacc(it["words"], y["words"]) >= 0.3 for y in chosen)]
            if not q:
                continue
            # prefer a kind this run hasn't had yet, then score
            q.sort(key=lambda it: (kinds[it["kind"]] > 0 and it["kind"] != "news", -it["score"]))
            got = q[0]
            queues[c].remove(got)
            break
        if not got:
            break
        chosen.append(got)
        kinds[got["kind"]] += 1
        recent[got["cont"]] += 1
    return chosen


# ---------- source text ----------
def article_text(it):
    text = ""
    try:
        import trafilatura
        r = requests.get(it["link"], headers=UA, timeout=20)
        if r.ok:
            text = trafilatura.extract(r.text, include_comments=False, include_tables=False) or ""
    except Exception as e:
        log(f"    article fetch failed ({e.__class__.__name__}), using feed summary")
    text = re.sub(r"\s+", " ", text).strip()
    if len(text) < len(it["summary"]):
        text = it["summary"]
    return text[:9000]


# ---------- AI ----------
SCHEMA = {
    "type": "object",
    "properties": {
        "ok": {"type": "boolean"},
        "continent": {"type": "string", "enum": CONTS},
        "cat": {"type": "string", "enum": ["africa", "world", "sports", "music", "fashion", "life"]},
        "sub": {"type": "string", "enum": ["politics", "business", "startups", "tragedy"]},
        "reg": {"type": "string", "enum": ["west", "east", "south", "north", "central", "pan"]},
        "c": {"type": "string"},
        "wt": {"type": "string", "enum": ["conflict", "economy", "tech", "politics", "climate"]},
        "g": {"type": "string", "enum": ["afrobeats", "amapiano", "rnb", "hiphop", "rap", "afrohouse", "east", "gospel", "alte", "global"]},
        "aud": {"type": "array", "items": {"type": "string", "enum": ["young", "grown"]}},
        "tag": {"type": "string"}, "title": {"type": "string"}, "hook": {"type": "string"},
        "body": {"type": "string"}, "label": {"type": "string", "enum": ["Why this matters", "What this means next", "Next up", "Our call", "What to watch"]},
        "take": {"type": "string"}, "stat": {"type": "string"}, "statLabel": {"type": "string"},
        "art": {"type": "string", "enum": ART},
    },
    "required": ["ok", "continent", "cat", "aud", "tag", "title", "hook", "body", "label", "take", "stat", "statLabel", "art"],
}


GEMINI_SCHEMA_OK = True


def ask_gemini(prompt):
    key = os.environ["GEMINI_API_KEY"]
    model = os.getenv("GEMINI_MODEL") or "gemini-3.5-flash-lite"
    url = f"https://generativelanguage.googleapis.com/v1beta/models/{model}:generateContent"
    global GEMINI_SCHEMA_OK
    def call(with_schema):
        sys_text = STYLE if with_schema else STYLE + "\n\nReturn ONE JSON object with exactly these keys and allowed values: " + json.dumps(SCHEMA["properties"])
        cfg = {"temperature": 0.4, "responseMimeType": "application/json"}
        if with_schema:
            cfg["responseSchema"] = SCHEMA
        body = {"systemInstruction": {"parts": [{"text": sys_text}]},
                "contents": [{"role": "user", "parts": [{"text": prompt}]}], "generationConfig": cfg}
        return requests.post(url, headers={"x-goog-api-key": key}, json=body, timeout=90)
    r = call(GEMINI_SCHEMA_OK)
    if r.status_code == 404 and model != "gemini-3.5-flash-lite":
        log(f"    {model} unavailable, switching to gemini-3.5-flash-lite")
        os.environ["GEMINI_MODEL"] = model = "gemini-3.5-flash-lite"
        url = f"https://generativelanguage.googleapis.com/v1beta/models/{model}:generateContent"
        r = call(GEMINI_SCHEMA_OK)
    if r.status_code == 400 and GEMINI_SCHEMA_OK:
        log(f"    gemini 400 with schema: {r.text[:300]}")
        GEMINI_SCHEMA_OK = False
        r = call(False)
    if not r.ok:
        log(f"    gemini said: {r.text[:300]}")
    r.raise_for_status()
    txt = r.json()["candidates"][0]["content"]["parts"][0]["text"].strip()
    txt = re.sub(r"^```(?:json)?\s*|\s*```$", "", txt)
    return json.loads(txt)


def ask_openai_compat(prompt):
    """Any OpenAI-compatible API: Groq, OpenRouter, DeepSeek, Mistral, OpenAI."""
    base = os.getenv("OPENAI_BASE_URL", "https://api.groq.com/openai/v1").rstrip("/")
    model = os.getenv("OPENAI_MODEL", "llama-3.3-70b-versatile")
    sys_msg = STYLE + "\n\nReturn ONE JSON object with exactly these keys: " + json.dumps(SCHEMA["properties"])
    r = requests.post(f"{base}/chat/completions", headers={"Authorization": f"Bearer {os.environ['OPENAI_API_KEY']}"}, timeout=90,
                      json={"model": model, "temperature": 0.4, "response_format": {"type": "json_object"},
                            "messages": [{"role": "system", "content": sys_msg}, {"role": "user", "content": prompt}]})
    r.raise_for_status()
    return json.loads(r.json()["choices"][0]["message"]["content"])


def providers():
    p = []
    if os.getenv("GEMINI_API_KEY"):
        p.append(("gemini", ask_gemini))
    if os.getenv("OPENAI_API_KEY"):
        p.append(("openai-compatible", ask_openai_compat))
    if os.getenv("LLM_PROVIDER") == "openai":
        p.reverse()
    return p


def ask(prompt):
    last = None
    for name, fn in providers():
        for attempt in range(2):
            try:
                return fn(prompt)
            except requests.HTTPError as e:
                last = e
                code = e.response.status_code if e.response is not None else 0
                log(f"    {name} HTTP {code}")
                if code == 429:
                    time.sleep(20)
                    continue
                break
            except Exception as e:
                last = e
                log(f"    {name} error {e.__class__.__name__}: {str(e)[:120]}")
                break
    raise RuntimeError(f"all AI providers failed: {last}")


def write_story(it, text):
    prompt = (f"SOURCE OUTLET: {it['src']}\nFEED SECTION: {it['cont']} / {it['kind']}\n"
              f"HEADLINE: {it['title']}\n\nARTICLE TEXT:\n{text}")
    problems = []
    for attempt in range(2):
        p = prompt if not problems else prompt + "\n\nYOUR LAST DRAFT WAS REJECTED. Fix these and try again:\n- " + "\n- ".join(problems)
        d = ask(p)
        if not d.get("ok", False):
            return None, ["model declined: not enough for a story"]
        story, problems = check_story(d, text + " " + it["title"], it)
        if not problems:
            return story, []
        log(f"    draft {attempt + 1} rejected: {'; '.join(problems)[:240]}")
        time.sleep(3)
    return None, problems


# ---------- main ----------
def slug(t):
    t = unicodedata.normalize("NFKD", t).encode("ascii", "ignore").decode().lower()
    return "-".join(re.findall(r"[a-z0-9]+", t)[:7])[:60]


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--dry", action="store_true")
    a = ap.parse_args()
    if not a.dry and not providers():
        sys.exit("Set GEMINI_API_KEY (or OPENAI_API_KEY) first.")
    log("Gathering feeds…")
    items = cluster(gather())
    state = load_state()
    picks = pick(items, state)
    log(f"\n{len(items)} items, {len(picks)} candidates")
    for it in picks:
        log(f"  [{it['cont']}/{it['kind']}] {it['score']:.2f} {it['src']}: {it['title']}")
    if a.dry:
        return
    stories, per_cont, kinds = [], {}, {}
    base_ts = int(now.timestamp() * 1000)
    for it in picks:
        if len(stories) >= PER_RUN:
            break
        if it["cont"] == "africa" and per_cont.get("africa", 0) >= AFRICA_MAX:
            continue
        if kinds.get(it["kind"], 0) >= KIND_MAX[it["kind"]]:
            continue
        log(f"\n→ {it['src']}: {it['title']}")
        text = article_text(it)
        if len(text) < 280:
            log("    skipped: source text too thin")
            continue
        try:
            story, problems = write_story(it, text)
        except RuntimeError as e:
            log(f"    {e}")
            break
        if not story:
            log(f"    dropped: {'; '.join(problems)[:200]}")
            continue
        tw = words(story["title"])
        if any(jacc(tw, words(x["title"])) >= 0.5 for x in stories) or any(jacc(tw, x.get("tw", [])) >= 0.5 for x in state["seen"]):
            log("    dropped: same story as one already filed")
            state["seen"].append({"url": it["link"], "words": it["words"], "ts": now.timestamp(), "cont": "", "tw": []})
            continue
        sid = f"{slug(story['title'])}-{now:%Y-%m-%d}"
        if sid in {s['id'] for s in stories} or sid in state.get("published", []):
            sid += "-" + hashlib.sha1(it["link"].encode()).hexdigest()[:5]
        story.update({"id": sid, "src": it["src"], "url": it["link"], "via": "wire"})
        stories.append(story)
        per_cont[story["cont"]] = per_cont.get(story["cont"], 0) + 1
        kinds[it["kind"]] = kinds.get(it["kind"], 0) + 1
        state["seen"].append({"url": it["link"], "words": it["words"], "ts": now.timestamp(), "cont": story["cont"], "tw": tw})
        log(f"    ✓ {story['cat']}/{story['cont']} art={story['art']} stat={story['stat']}")
        time.sleep(float(os.getenv("AI_PAUSE_SECONDS", "4")))
    # the biggest story (most outlets) gets the newest timestamp so it leads
    for i, s in enumerate(sorted(stories, key=lambda s: -next(x["score"] for x in picks if x["link"] == s["url"]))):
        s["ts"] = base_ts - i * 60_000
    for s in stories:
        s.pop("cont", None)
    state["published"] = (state.get("published", []) + [s["id"] for s in stories])[-2000:]
    OUT.mkdir(exist_ok=True)
    (OUT / "batches").mkdir(exist_ok=True)
    if stories:
        name = f"{now:%Y%m%dT%H%M%S}"
        (OUT / "batches" / f"{name}.json").write_text(json.dumps(stories, ensure_ascii=False, indent=1))
        log(f"\nWrote out/batches/{name}.json with {len(stories)} stories")
    else:
        log("\nNo stories passed the checks this run.")
    push_supabase(stories)
    STATE.write_text(json.dumps(state, ensure_ascii=False))
    # keep 7 days of batches
    for f in (OUT / "batches").glob("*.json"):
        if f.stem < f"{now - dt.timedelta(days=7):%Y%m%dT%H%M}":
            f.unlink()


# ---------- publish straight to the website's database (Supabase) ----------
def push_supabase(stories):
    url, key = os.getenv("SUPABASE_URL", "").rstrip("/"), os.getenv("SUPABASE_SERVICE_KEY", "")
    if not url or not key:
        return
    h = {"apikey": key, "Content-Type": "application/json", "Prefer": "resolution=merge-duplicates,return=minimal"}
    if not key.startswith("sb_"):  # legacy service_role JWT; new sb_secret_ keys go in apikey only
        h["Authorization"] = f"Bearer {key}"
    rows = [{"path": f"stories/{s['id']}", "col": "stories", "doc_id": s["id"], "data": {k: v for k, v in s.items() if k != "id"}} for s in stories]
    rows.append({"path": "wire/status", "col": "wire", "doc_id": "status",
                 "data": {"lastRun": int(now.timestamp() * 1000), "lastCount": len(stories), "note": f"{len(stories)} stories from the wire"}})
    r = requests.post(f"{url}/rest/v1/docs?on_conflict=path", headers=h, json=rows, timeout=30)
    if not r.ok:
        log(f"Supabase write failed: HTTP {r.status_code} {r.text[:200]}")
        sys.exit(1)
    log(f"Published {len(stories)} stories to the website")
    # keep the newest 200 stories
    r = requests.get(f"{url}/rest/v1/docs", headers=h, params={"select": "ts", "col": "eq.stories", "order": "ts.desc", "offset": "199", "limit": "1"}, timeout=30)
    if r.ok and r.json():
        cut = r.json()[0]["ts"]
        requests.delete(f"{url}/rest/v1/docs", headers=h, params={"col": "eq.stories", "ts": f"lt.{cut}"}, timeout=30)


if __name__ == "__main__":
    main()
