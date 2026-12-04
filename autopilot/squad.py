"""India senior men's ODI / T20I squad for the Sri Lanka home series (13-27 Dec 2026) -> one breaking Short.

Owner 4 Dec 2026: .github/workflows/autopilot-squad-sl.yml checks every 30 min on 4 Dec IST only.
Two-source rule: the squad list is read from one source (BCCI first, else Cricbuzz) and every name
must also appear in a second, different source (Cricbuzz / ESPNcricinfo / BCCI). Text graphics only
(no photos, no footage). New / dropped = against India's previous squads (data/squad_baseline_sl2026.json,
BCCI + ICC/NDTV/Sportstar checked). Uploaded public right away (total 6/day cap only).

  python -m autopilot.squad check            stdlib: GitHub output found=0/1 (+ /tmp/ap_squad.json)
  python -m autopilot.run squad [--dry-run]  build + upload (voice_switch: SHORTS_TTS)
"""
import html, json, os, re, sys
from . import config as C
from .util import log, jload, jsave, http_get, gh_out, summary

SERIES = "sl2026"
SLOT = "squad-sl"
BASE = os.path.join(C.ROOT, "data", "squad_baseline_sl2026.json")
OUT = "/tmp/ap_squad.json"
BCCI_LIST = "https://www.bcci.tv/international/men/news"
CB_LIST = "https://www.cricbuzz.com/cricket-news/latest-news"
ESPN_RSS = "https://www.espncricinfo.com/rss/content/story/feeds/6.xml"
UA = {"User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/124.0 Safari/537.36"}
BAD = re.compile(r"women|u19|u-19|under-19|india-a\b|india a\b|\ba squad|emerging|ranji|vijay|mushtaq|-a-", re.I)
FMT = {"ODI": r"ODI", "T20I": r"T20I|T20"}
FMT_HI = {"ODI": "वनडे", "T20I": "टी-ट्वेंटी"}


def _get(url):
    return http_get(url, timeout=25, tries=2, headers=UA)


def _text(page):
    t = re.sub(r"<script.*?</script>|<style.*?</style>", " ", page, flags=re.S | re.I)
    t = re.sub(r"<br\s*/?>|</p>|</li>|</div>|</h\d>", "\n", t, flags=re.I)
    t = html.unescape(re.sub(r"<[^>]+>", " ", t))
    return re.sub(r"[ \t\xa0]+", " ", re.sub(r"\n\s*\n+", "\n", t))


def _is_target(s, strict=True):
    """BCCI (strict): 'squad' + 'sri lanka'. News sites: squad-ish word + Sri Lanka/India (the 2-source name check guards)."""
    s = s.lower().replace("-", " ")
    if BAD.search(s.replace(" ", "-")) or BAD.search(s):
        return False
    if strict:
        return "squad" in s and ("sri lanka" in s or bool(re.search(r"\bsl\b", s)))
    return bool(re.search(r"squad|named|picked|select|announc|to lead|captain|recall|call up|retained|axed|dropped|return|comeback|snubbed|left out", s)) and \
        bool(re.search(r"sri lanka|\bsl\b|india", s))


# ------------------------------------------------------------------ parsing
_TAG = re.compile(r"[\[(]([^\])]{1,30})[\])]")


def parse_list(raw):
    """'Shubman Gill [C], Rohit Sharma, Ishan Kishan (wk, vc), ...' -> [{name, c, vc, wk}]"""
    out = []
    raw = re.split(r"\n|\.\s+[A-Z]|Standby|Reserves|\*\s*Subject", raw)[0]
    for part in re.split(r",|\band\b(?=\s+[A-Z])", raw):
        tags = " ".join(_TAG.findall(part)).lower()
        name = re.sub(r"\s+", " ", _TAG.sub("", part)).strip(" .*;:-\u2013")
        name = re.sub(r"^(and|&)\s+", "", name)
        if not name or not re.fullmatch(r"[A-Z][A-Za-z.'\-]*(?: [A-Z][A-Za-z.'\-]*){0,3}", name):
            continue
        t = re.sub(r"vice[\s\-]*captain|vice[\s\-]*capt\.?|v\.c\.", "vc", tags)
        tok = set(re.split(r"[,\s/&]+", t))
        out.append({"name": name.replace("Mohd.", "Mohammed").replace("Mohd ", "Mohammed "),
                    "c": bool(tok & {"c", "capt", "capt.", "captain"}), "vc": "vc" in tok,
                    "wk": "wk" in tok or "keeper" in t})
    return out if 11 <= len(out) <= 20 else []


def squads_from(text):
    """All India ODI/T20I squad lists in an article text: {"ODI": [...], "T20I": [...]}"""
    res = {}
    for fmt, pat in FMT.items():
        for m in re.finditer(rf"(?:India(?:'|’)?s?\s+)?(?:{pat})\s+squad[^:\n]{{0,80}}:\s*\n?\s*([^\n]{{60,700}})", text, re.I):
            ctx = text[max(0, m.start() - 80):m.start()].lower() + m.group(0)[:90].lower()
            if BAD.search(ctx) or "sri lanka's" in ctx or "sri lanka squad" in ctx:
                continue
            lst = parse_list(m.group(1))
            if lst and fmt not in res:
                res[fmt] = lst
    return res


# ------------------------------------------------------------------ sources
def bcci_articles():
    page = _get(BCCI_LIST)
    slugs = list(dict.fromkeys(re.findall(r'href="(?:https://www\.bcci\.tv)?(/news/article/[a-z0-9\-]+)"', page)))
    return ["https://www.bcci.tv" + s for s in slugs if _is_target(s)][:3]


def cricbuzz_articles():
    page = _get(CB_LIST)
    links = list(dict.fromkeys(re.findall(r'href="(/cricket-news/\d+/[a-z0-9\-]+)"', page)))
    return ["https://www.cricbuzz.com" + s for s in links if _is_target(s, strict=False)][:6]


def espn_articles():
    x = _get(ESPN_RSS)
    out = []
    for it in re.findall(r"<item>(.*?)</item>", x, re.S):
        t = html.unescape(re.sub(r"<!\[CDATA\[|\]\]>", "", (re.findall(r"<title>(.*?)</title>", it, re.S) or [""])[0]))
        link = (re.findall(r"<link>(.*?)</link>", it, re.S) or [""])[0].strip()
        if _is_target(t, strict=False) and link:
            out.append(link)
    return out[:3]


def _gather():
    srcs = []
    for name, fn in (("BCCI", bcci_articles), ("Cricbuzz", cricbuzz_articles), ("ESPNcricinfo", espn_articles)):
        try:
            for url in fn():
                try:
                    t = _text(_get(url))
                except Exception as e:
                    log("squad: fetch failed", url, type(e).__name__); continue
                if "sri lanka" not in t.lower():
                    continue
                srcs.append({"src": name, "url": url, "text": t, "squads": squads_from(t)})
        except Exception as e:
            log("squad: source failed", name, type(e).__name__, str(e)[:120])
    return srcs


def _norm(n):
    n = n.lower().replace("mohd.", "mohammed").replace("mohd ", "mohammed ").replace(".", "")
    return re.sub(r"[^a-z ]", "", n).strip()


def _same(a, b):
    import difflib
    a, b = _norm(a), _norm(b)
    return a == b or difflib.SequenceMatcher(None, a, b).ratio() >= 0.86


def _in(n, names):
    return any(_same(n, m) for m in names)


def _surname(n):
    return n.split()[-1].lower().strip(".")


def find():
    """-> dict(squads={fmt: [players]}, sources=[url1, url2], primary, confirm) or None."""
    srcs = _gather()
    log("squad: candidate articles", [(s["src"], s["url"][-70:], list(s["squads"])) for s in srcs])
    for prim in sorted([s for s in srcs if s["squads"]], key=lambda s: s["src"] != "BCCI"):
        for sec in [s for s in srcs if s["src"] != prim["src"]]:
            low = sec["text"].lower()
            ok = {f: l for f, l in prim["squads"].items() if all(_surname(p["name"]) in low for p in l)}
            if ok:
                return {"squads": ok, "sources": [prim["url"], sec["url"]], "primary": prim["src"], "confirm": sec["src"]}
    return None


def already_done():
    from . import publish as P
    today = C.now_ist().date().isoformat()
    st = jload(os.path.join(C.STATE_DIR, "squad.json"), {})
    if st.get(SERIES, {}).get("video_id"):
        return True
    return any(u.get("slot") == SLOT and u.get("video_id") and u.get("uploaded_at", "")[:10] == today for u in P.log_uploads())


# ------------------------------------------------------------------ spec
def _hi(n):
    from . import names
    return names.person(n)


def _short(n):
    return n.split()[-1] if len(n) > 14 else n


def build_spec(found):
    base = jload(BASE, {})
    sq = found["squads"]; fmts = [f for f in ("ODI", "T20I") if f in sq]
    scenes = [{"type": "hook", "kicker": "IND vs SL • 13-27 DEC", "big": "SQUAD", "sub": " + ".join(fmts) + " • TEAM INDIA",
               "stamp": "OFFICIAL", "caption": "hook", "cap": "*Squad* aa gaya",
               "say": "श्रीलंका सीरीज़ के लिए टीम इंडिया का ऐलान हो गया! " + " और ".join(FMT_HI[f] for f in fmts) + " स्क्वॉड, एक नज़र में."}]
    title_bits, summ, tags, new_all = [], [], ["India squad", "India vs Sri Lanka", "IND vs SL", "Team India squad", "India squad announced"], []
    for f in fmts:
        lst = sq[f]
        cap = next((p["name"] for p in lst if p["c"]), None)
        vc = next((p["name"] for p in lst if p["vc"]), None)
        prev = base.get(f, {})
        prev_all = [n for k in ("main", "also") for n in prev.get(k, [])]
        prev_main = prev.get("main", [])
        cur = [p["name"] for p in lst]
        new = [n for n in cur if prev_all and not _in(n, prev_all)]
        dropped = [n for n in prev_main if not _in(n, cur)]
        new_all += new
        labels = [p["name"] + (" (C)" if p["c"] else " (VC)" if p["vc"] else "") + (" NEW" if p["name"] in new else "") for p in lst]
        if cap:
            body = [f"CAPTAIN: {cap}"] + ([f"VICE: {vc}"] if vc else []) + [f"{len(lst)} KHILADI"]
            say = f"{FMT_HI[f]} में कप्तान {_hi(cap)}" + (f", उप-कप्तान {_hi(vc)}" if vc else "") + f". कुल {len(lst)} खिलाड़ी."
            scenes.append({"type": "text", "head": f"{f} TEAM", "body": body, "say": say, "caption": "stat", "cap": f"*{f}* captain {_short(cap)}"})
        scenes.append({"type": "names", "head": f"{f} SQUAD", "names": labels,
                       "hl": [i for i, p in enumerate(lst) if p["c"] or p["vc"] or p["name"] in new],
                       "say": f"ये रहा पूरा {FMT_HI[f]} स्क्वॉड, स्क्रीन पर." + (" नाम देखो, किसकी जगह पक्की हुई." if not new else "")})
        if prev_main:
            def two(lbl, ns):
                ns = [n if n.split()[-1].lower() in ("yadav", "sharma", "singh", "kumar", "patel", "reddy", "iyer") else n.split()[-1]
                      for n in ns[:4]]
                if not ns:
                    return [f"{lbl}: KOI NAHI"]
                return [f"{lbl}: {', '.join(ns[:2])}"] + ([f"+ {', '.join(ns[2:4])}"] if ns[2:] else [])
            body = two("IN", new) + two("OUT", dropped)
            say = (f"{FMT_HI[f]} में नए नाम: " + ", ".join(_hi(n) for n in new[:4]) + ". " if new else f"{FMT_HI[f]} में कोई नया नाम नहीं. ") + \
                  ("बाहर हुए: " + ", ".join(_hi(n) for n in dropped[:4]) + "." if dropped else "पिछली टीम से कोई बाहर नहीं.")
            scenes.append({"type": "text", "head": "IN / OUT", "body": body, "say": say})
        title_bits.append(f"{f}: {cap.split()[-1]} (C)" if cap else f)
        summ.append(f"{f} squad: " + ", ".join(labels) + "." + (f" Naye: {', '.join(new)}." if new else "") + (f" Bahar: {', '.join(dropped)}." if dropped else ""))
        tags += [f"India {f} squad", f"India {f} squad vs Sri Lanka"] + ([cap] if cap else [])
    scenes.append({"type": "cta", "question": "SAHI TEAM CHUNI?", "options": ["HAAN", "NAHI"], "caption": "punchline", "cap": "*Comment* karo",
                   "say": "क्या सेलेक्टर्स ने सही टीम चुनी? कमेंट में बताओ."})
    title = "IND vs SL squad aa gaya! " + ", ".join(title_bits)
    if len(title) > C.TITLE_MAX:
        title = "IND vs SL: Team India squad aa gaya! " + " + ".join(fmts)
    today = C.now_ist().date()
    return {"id": f"squad-sl-{today.isoformat()}", "kind": "news", "title": title, "summary":
            "BCCI ne India vs Sri Lanka (13-27 Dec 2026) ke liye squad announce kiya. " + " ".join(summ),
            "sources": found["sources"], "tags": list(dict.fromkeys(tags)), "hashtags": ["#INDvSL", "#TeamIndia"],
            "badge": "SQUAD NEWS", "thumb": {"top": "IND vs SL", "big": "SQUAD", "bottom": " + ".join(fmts)},
            "scenes": scenes, "photos": [], "new": new_all}


# ------------------------------------------------------------------ modes
def check():
    found = None if already_done() else find()
    if found:
        json.dump(found, open(OUT, "w"), ensure_ascii=False)
        summary(f"squad found: {', '.join(found['squads'])} via {found['primary']} + {found['confirm']}: {found['sources']}")
    log("squad check:", "FOUND" if found else ("already uploaded" if already_done() else "not announced yet"))
    gh_out("found", "1" if found else "0")
    return found


def run():
    """Build + upload (called from autopilot.run squad)."""
    from . import make, publish as P
    from .run import _patch_render, dry
    fx = os.environ.get("AP_SQUAD_FIXTURE")
    found = jload(fx, None) if (fx and dry()) else (jload(OUT, None) or find())      # fixture: dry-run tests only
    if not found:
        log("squad: not announced (2-source) yet"); return None
    if already_done() and not dry():
        log("squad: already uploaded today"); return None
    spec = build_spec(found)
    _patch_render()
    built = make.build(spec)
    log("squad built", built["mp4"], built["duration"], "s voice", built["voice"], "|", built["meta"]["title"])
    summary(f"- squad Short {built['duration']} s, voice {built['voice']}: **{built['meta']['title']}**")
    P.check_content(spec, built, SLOT)
    if dry():
        log("dry-run squad built"); return None
    vid, entry = P.upload(spec, built, SLOT, kind_cap=False)     # public now; total 6/day cap still applies
    st = jload(os.path.join(C.STATE_DIR, "squad.json"), {})
    st[SERIES] = {"video_id": vid, "date": C.now_ist().isoformat(timespec="minutes"), "sources": found["sources"]}
    jsave(os.path.join(C.STATE_DIR, "squad.json"), st)
    gh_out("video_id", vid)
    return vid


if __name__ == "__main__":
    if sys.argv[1:2] == ["check"]:
        check()
    else:
        print(__doc__)
