"""data/facts.json -> render specs, plus topic picking for the facts and morning slots.

A fact entry (all text written by hand, every number checked in 2 sources):
  id, topic, date (YYYY-MM-DD of the moment), players[], format, title (<=60, Roman Hinglish),
  summary (2-3 lines, Roman Hinglish), sources[2+], tags[], hashtags[], badge, thumb{top,big,bottom},
  scenes[{type, say (Devanagari, digits allowed), cap?, caption?, ...render fields}], commons[] (optional
  exact Commons file titles), verify{url: [strings that must appear on that page]}
Numbers in `say` are spelled out by hindi.speak() before TTS.
"""
import datetime as dt
import os, random, re
from . import config as C
from . import hindi
from .util import log, jload, http_get

PHOTO_TYPES = ("stat", "text", "versus", "hook")
MORNING_Q = os.path.join(C.ROOT, "data", "morning_queue.json")


def facts():
    base = jload(C.FACTS, {"facts": []}).get("facts", [])
    ids = {f["id"] for f in base}
    auto = jload(os.path.join(C.ROOT, "data", "facts_auto.json"), {"facts": []}).get("facts", [])   # factfinder.py
    return base + [f for f in auto if f["id"] not in ids]


def used_ids():
    used = set(jload(C.USED, {}).keys())
    q = jload(MORNING_Q, {}).get("slots", {})
    used |= {v.get("fact_id") for v in q.values() if v.get("fact_id")}
    return used


def last_used():
    """fact id -> last date (ISO) it went out, from used.json + the morning queue."""
    out = {}
    for k, v in jload(C.USED, {}).items():
        out[k] = max(out.get(k, ""), v.get("date", ""))
    for d, v in jload(MORNING_Q, {}).get("slots", {}).items():
        if v.get("fact_id"):
            out[v["fact_id"]] = max(out.get(v["fact_id"], ""), d)
    return out


def rotation_exclude(for_date=None, min_left=4, gaps=(30, 21, 14, 10, 7, 5, 3)):
    """Bank never runs out (owner 4 Dec 2026): unused facts first; once those are gone, facts not used in the
    last N days, N shrinking from 30 to 3 until >= min_left facts are free (least recently used ends up first
    because older ones are always free at the bigger gaps)."""
    if getattr(C, "NO_REUSE", False):          # owner 4 Dec 2026: never repeat a fact
        return used_ids()
    for_date = for_date or C.now_ist().date()
    lu = last_used(); ids = [f["id"] for f in facts()]
    if sum(1 for i in ids if i not in lu) >= min_left:
        return used_ids()
    for g in gaps:
        cut = (for_date - dt.timedelta(days=g)).isoformat()
        ex = {i for i, d in lu.items() if d > cut}
        if len([i for i in ids if i not in ex]) >= min_left:
            return ex
    order = sorted(ids, key=lambda i: lu.get(i, ""))
    return set(order[min_left:])


def to_spec(f, anniversary=False):
    spec = {k: v for k, v in f.items() if k not in ("verify",)}
    spec["kind"] = "fact"; spec["fact_id"] = f["id"]
    spec["scenes"] = [dict(s) for s in f["scenes"]]
    for s in spec["scenes"]:
        s["say"] = hindi.speak(s["say"])
    # captions only at hook / key stat / punchline
    kinds = [s.get("caption") for s in spec["scenes"]]
    if "hook" not in kinds and spec["scenes"][0].get("cap"):
        spec["scenes"][0]["caption"] = "hook"
    # photos on up to 3 non-hook scenes (hook keeps the payoff readable on frame 0)
    if not any("photo" in s for s in spec["scenes"]):
        idx = [i for i, s in enumerate(spec["scenes"]) if s.get("type") in PHOTO_TYPES[:3] and i > 0][:C.MAX_PHOTOS]
        for j, i in enumerate(idx):
            spec["scenes"][i]["photo"] = j
    if anniversary:
        y = f["date"][:4]
        spec["badge"] = f"AAJ KE DIN • {y}"
        t = f"Aaj ke din: {f['title']}"
        if len(t) <= C.TITLE_MAX:
            spec["title"] = t
        spec["summary"] = f"Aaj ke din, {y}: " + spec["summary"]
        spec["hashtags"] = list(dict.fromkeys(spec.get("hashtags", []) + ["#AajKeDin"]))
    spec["photos"] = []
    return spec


# ------------------------------------------------------------------ trending signals
NEWS_FEEDS = ["https://news.google.com/rss/search?q=India+cricket+team&hl=en-IN&gl=IN&ceid=IN:en",
              "https://news.google.com/rss/search?q=Team+India+record&hl=en-IN&gl=IN&ceid=IN:en",
              "https://www.espncricinfo.com/rss/content/story/feeds/6.xml"]


def news_text():
    blob = []
    for u in NEWS_FEEDS:
        try:
            x = http_get(u, timeout=20, tries=2)
            blob += re.findall(r"<title>(.*?)</title>", x)[:60]
        except Exception as e:
            log("news feed failed", u[:50], type(e).__name__)
    return " ".join(blob).lower()


def current_squad():
    """Names that appeared in the latest India scorecard we know of (current-series relevance)."""
    from . import match as M
    names = set()
    past = [m for m in M.fixtures() if m["start"] < dt.datetime.now(dt.timezone.utc).timestamp() * 1000]
    for m in past[-1:]:
        try:
            card = M.scorecard(m["id"])
            for inn in card["innings"]:
                bt = inn.get("batTeamDetails", {})
                if bt.get("batTeamId") == C.INDIA_TEAM_ID:
                    names |= {b["batName"] for b in (bt.get("batsmenData") or {}).values()}
                bw = inn.get("bowlTeamDetails", {})
                if bw.get("bowlTeamId") == C.INDIA_TEAM_ID:
                    names |= {b["bowlName"] for b in (bw.get("bowlersData") or {}).values()}
        except Exception as e:
            log("squad read failed", type(e).__name__)
    return names


def _perf_bonus(f):
    """Up to about +-30: players / format / title style that got more views than the channel average."""
    try:
        from . import perf
        pl = [perf.lift("players", p) for p in f.get("players", [])]
        b = (max(pl) if pl else 0) * 25 + perf.lift("format", f.get("format", "")) * 10 \
            + perf.lift("title_style", perf.title_style(f.get("title"))) * 8
        return max(-30.0, min(30.0, b))
    except Exception:
        return 0.0


def rank(for_date, exclude=(), news=None, squad=None, seed=None):
    """Facts ordered best-first for a publish date: anniversary > in the news > current squad > rest."""
    news = news if news is not None else ""
    squad = squad or set()
    md = for_date.strftime("%m-%d")
    rng = random.Random(seed or for_date.isoformat())
    groups_used = {f.get("group") for f in facts() if f["id"] in exclude and f.get("group")}
    scored = []
    for f in facts():
        if f["id"] in exclude:
            continue
        s = rng.random()
        if f.get("group") and f["group"] in groups_used:
            s -= 50                       # same match/event as a fact already used
        ann = f.get("date", "")[5:10] == md
        if ann:
            s += 100
        for p in f.get("players", []):
            last = p.split()[-1].lower()
            if p.lower() in news or (len(last) > 4 and last in news):
                s += 30
            if p in squad:
                s += 15
        for kw in f.get("keywords", []):
            if kw.lower() in news:
                s += 10
        s += _perf_bonus(f)                    # views feedback (perf.py, owner 19 Dec 2026)
        scored.append((s, ann, f))
    scored.sort(key=lambda x: -x[0])
    return [(f, ann) for s, ann, f in scored]
