"""Auto fact-finder (owner 19 Dec 2026): keeps the fact bank full on GitHub Actions, no Hark needed.

Source 1: Wikipedia "List of international cricket centuries / five-wicket hauls by <player>" (row: runs or
figures, opponent, venue, date, result).  Source 2: the Wikipedia tour / tournament page of that match, whose
scorecard must show "<Surname> <runs> (<balls>)" or "<Surname> <wkts>/<runs>" plus the opponent and the year.
Only facts that match on BOTH pages are written (data/facts_auto.json). Never repeats (ids + same match skipped).
India senior men's team only (the players below). Narration is templated Hindi; numbers come from the tables.

Run: python -m autopilot.factfinder [--target 30] [--max-add 12] [--max-try 60] [--dry]
"""
import argparse, datetime as dt, hashlib, html, json, os, re, sys, time, urllib.parse
from . import config as C
from . import names
from .util import log, jload, jsave, http_get

AUTO = os.path.join(C.ROOT, "data", "facts_auto.json")
TRIED = os.path.join(C.STATE_DIR, "factfinder_tried.json")
WIKI = "https://en.wikipedia.org/wiki/"
UA = {"User-Agent": "Mozilla/5.0 (CricketKaand fact bot; cricketkaand@proton.me)"}

BATTERS = ["Sachin Tendulkar", "Virat Kohli", "Rohit Sharma", "Rahul Dravid", "Sunil Gavaskar", "Virender Sehwag",
           "Sourav Ganguly", "Shikhar Dhawan", "Shubman Gill", "VVS Laxman", "Cheteshwar Pujara", "Mohammad Azharuddin",
           "Yashasvi Jaiswal", "KL Rahul", "Rishabh Pant", "Gautam Gambhir", "Yuvraj Singh", "MS Dhoni",
           "Ajinkya Rahane", "Shreyas Iyer", "Suryakumar Yadav", "Dilip Vengsarkar", "Gundappa Viswanath"]
BOWLERS = ["Anil Kumble", "Ravichandran Ashwin", "Harbhajan Singh", "Kapil Dev", "Jasprit Bumrah", "Ravindra Jadeja",
           "Zaheer Khan", "Mohammed Shami", "Javagal Srinath", "Ishant Sharma", "Bhagwath Chandrasekhar",
           "Erapalli Prasanna", "Bishan Singh Bedi", "Mohammed Siraj", "Kuldeep Yadav", "Pragyan Ojha", "Umesh Yadav",
           "Bhuvneshwar Kumar", "Axar Patel", "Venkatesh Prasad", "Ajit Agarkar"]
EXTRA_HI = {"Virender Sehwag": "वीरेंद्र सहवाग", "Shikhar Dhawan": "शिखर धवन", "Mohammad Azharuddin": "मोहम्मद अज़हरुद्दीन",
            "Javagal Srinath": "जवागल श्रीनाथ", "Ishant Sharma": "इशांत शर्मा", "Bhagwath Chandrasekhar": "भगवत चंद्रशेखर",
            "Erapalli Prasanna": "इरापल्ली प्रसन्ना", "Bishan Singh Bedi": "बिशन सिंह बेदी", "Pragyan Ojha": "प्रज्ञान ओझा",
            "Umesh Yadav": "उमेश यादव", "Bhuvneshwar Kumar": "भुवनेश्वर कुमार", "Venkatesh Prasad": "वेंकटेश प्रसाद",
            "Ajit Agarkar": "अजीत अगरकर", "Dilip Vengsarkar": "दिलीप वेंगसरकर", "Gundappa Viswanath": "गुंडप्पा विश्वनाथ",
            "Yuvraj Singh": "युवराज सिंह", "Deepak Chahar": "दीपक चाहर", "Yuzvendra Chahal": "युज़वेंद्र चहल",
            "Abhishek Sharma": "अभिषेक शर्मा", "Tilak Varma": "तिलक वर्मा", "Sanju Samson": "संजू सैमसन",
            "Ruturaj Gaikwad": "ऋतुराज गायकवाड़", "Hardik Pandya": "हार्दिक पांड्या", "Arshdeep Singh": "अर्शदीप सिंह",
            "Varun Chakravarthy": "वरुण चक्रवर्ती", "Rinku Singh": "रिंकू सिंह", "Ishan Kishan": "ईशान किशन",
            "Shivam Dube": "शिवम दुबे", "Washington Sundar": "वॉशिंगटन सुंदर", "Ravi Bishnoi": "रवि बिश्नोई",
            "Harshal Patel": "हर्षल पटेल", "Dinesh Karthik": "दिनेश कार्तिक", "Mukesh Kumar": "मुकेश कुमार",
            "Avesh Khan": "आवेश ख़ान", "Deepak Hooda": "दीपक हुड्डा", "Venkatesh Iyer": "वेंकटेश अय्यर",
            "Nitish Kumar Reddy": "नीतीश कुमार रेड्डी", "Harshit Rana": "हर्षित राणा", "Prasidh Krishna": "प्रसिद्ध कृष्णा",
            "Umran Malik": "उमरान मलिक"}
SURNAME = {"Kapil Dev": "Kapil", "Harbhajan Singh": "Harbhajan", "Rohit Sharma": "Rohit", "Ishant Sharma": "Ishant",
           "Yuvraj Singh": "Yuvraj", "Kuldeep Yadav": "Kuldeep", "Umesh Yadav": "Umesh", "Suryakumar Yadav": "Surya",
           "Bhuvneshwar Kumar": "Bhuvneshwar", "Zaheer Khan": "Zaheer", "Axar Patel": "Axar", "VVS Laxman": "Laxman", "MS Dhoni": "Dhoni", "KL Rahul": "Rahul", "Bishan Singh Bedi": "Bedi",
           "Ravichandran Ashwin": "Ashwin", "Bhagwath Chandrasekhar": "Chandrasekhar", "Erapalli Prasanna": "Prasanna",
           "Abhishek Sharma": "Abhishek", "Arshdeep Singh": "Arshdeep", "Rinku Singh": "Rinku", "Avesh Khan": "Avesh",
           "Mukesh Kumar": "Mukesh", "Harshal Patel": "Harshal", "Nitish Kumar Reddy": "Nitish", "Tilak Varma": "Tilak"}
DEM = {"Australia": "Australian", "England": "English", "South Africa": "South African", "New Zealand": "New Zealand",
       "Pakistan": "Pakistani", "Sri Lanka": "Sri Lankan", "West Indies": "West Indian", "Bangladesh": "Bangladeshi",
       "Zimbabwe": "Zimbabwean", "Afghanistan": "Afghan", "Ireland": "Irish", "Kenya": "Kenyan", "Netherlands": "Dutch"}
MON_HI = ["जनवरी", "फ़रवरी", "मार्च", "अप्रैल", "मई", "जून", "जुलाई", "अगस्त", "सितंबर", "अक्टूबर", "नवंबर", "दिसंबर"]
FMT_HI = {"TEST": "टेस्ट", "ODI": "वनडे", "T20I": "टी-ट्वेंटी"}


# ------------------------------------------------------------------ fetching
def page(title):
    return http_get(WIKI + urllib.parse.quote(title.replace(" ", "_")), timeout=30, tries=2, headers=UA)


def try_page(title):
    try:
        return page(title)
    except Exception:
        return None


def search(q, n=4):
    u = "https://en.wikipedia.org/w/index.php?ns0=1&fulltext=1&search=" + urllib.parse.quote(q)
    try:
        t = http_get(u, timeout=30, tries=2, headers=UA)
    except Exception:
        return []
    out = re.findall(r'class="mw-search-result-heading"><a href="/wiki/([^"]+)"', t)
    return [urllib.parse.unquote(html.unescape(x)).replace("_", " ") for x in out][:n]


def text(t):
    t = re.sub(r"<script.*?</script>|<style.*?</style>", " ", t, flags=re.S)
    return re.sub(r"\s+", " ", html.unescape(re.sub(r"<[^>]+>", " ", t)))


def cells(row):
    out = []
    for c in re.findall(r"<t[hd][^>]*>(.*?)</t[hd]>", row, re.S):
        c = re.sub(r"<sup.*?</sup>", "", c, flags=re.S)
        c = html.unescape(re.sub(r"<[^>]+>", " ", c)).split(">")[-1]
        out.append(re.sub(r"\s+([,.;:])", r"\1", re.sub(r"\s+", " ", c)).strip())
    return out


def fmt_of(heading):
    h = heading.lower()
    if "twenty20" in h or "t20" in h:
        return "T20I"
    if "one day" in h or "odi" in h:
        return "ODI"
    if "test" in h:
        return "TEST"
    return None


def tables(t):
    """(format, header, rows) for each wikitable, format from the nearest heading before it."""
    out = []
    for m in re.finditer(r'<table class="wikitable.*?</table>', t, re.S):
        before = t[:m.start()]
        heads = re.findall(r"<h[234][^>]*>(.*?)</h[234]>", before, re.S)
        cap = re.search(r"<caption>(.*?)</caption>", m.group(0), re.S)
        fmt = fmt_of(text(cap.group(1))) if cap else None
        if not fmt:
            for h in reversed(heads):
                fmt = fmt_of(text(h))
                if fmt:
                    break
        rows = [cells(r) for r in re.findall(r"<tr.*?</tr>", m.group(0), re.S)]
        if len(rows) < 2:
            continue
        out.append((fmt, [h.lower() for h in rows[0]], rows[1:]))
    return out


def col(header, *keys):
    for k in keys:
        for i, h in enumerate(header):
            if h.strip(". ") == k or h.startswith(k):
                return i
    return None


def pdate(s):
    s = re.sub(r"[^\w\s]", " ", s).strip()
    s = re.sub(r"\s+", " ", s)
    for f in ("%d %B %Y", "%B %d %Y", "%d %b %Y"):
        try:
            return dt.datetime.strptime(s, f).date()
        except ValueError:
            pass
    m = re.search(r"(\d{1,2}) (\w+) (\d{4})", s)
    if m:
        try:
            return dt.datetime.strptime(" ".join(m.groups()), "%d %B %Y").date()
        except ValueError:
            return None
    return None


# ------------------------------------------------------------------ candidates (source 1)
def candidates(player, kind):
    title = (f"List of international cricket centuries by {player}" if kind == "bat"
             else f"List of international cricket five-wicket hauls by {player}")
    t = try_page(title)
    if not t:
        return title, []
    out = []
    for fmt, hd, rows in tables(t):
        if not fmt:
            continue
        iN, iD, iA, iV, iR = col(hd, "no"), col(hd, "date"), col(hd, "against", "opponent"), col(hd, "venue", "ground"), col(hd, "result")
        iH = col(hd, "h/a")
        if kind == "bat":
            iX = col(hd, "runs", "score")
            iB = None
        else:
            iX, iB, iO, iE = col(hd, "wkts", "wickets"), col(hd, "runs"), col(hd, "overs"), col(hd, "econ")
        if None in (iD, iA, iX) or (kind == "bowl" and iB is None):
            continue
        for r in rows:
            if len(r) < len(hd) - 1:
                continue
            try:
                d = pdate(r[iD])
                if not d:
                    continue
                c = dict(player=player, kind=kind, fmt=fmt, date=d, opp=r[iA].strip(), venue=r[iV] if iV is not None else "",
                         no=r[iN] if iN is not None else "", result=(r[iR] if iR is not None and iR < len(r) else "").strip(),
                         ha=(r[iH] if iH is not None and iH < len(r) else "").strip(), src1=WIKI + title.replace(" ", "_"))
                if kind == "bat":
                    m = re.match(r"(\d+)\s*(\*?)", r[iX])
                    c.update(runs=int(m.group(1)), notout=bool(m.group(2)))
                else:
                    c.update(wkts=int(re.match(r"\d+", r[iX]).group(0)), conc=int(re.match(r"\d+", r[iB]).group(0)),
                             overs=r[iO] if iO is not None else "", econ=r[iE] if iE is not None else "")
                out.append(c)
            except Exception:
                continue
    return title, out


def interest(c):
    won = c["result"].lower().startswith("won")
    if c["kind"] == "bat":
        base = {"TEST": 150, "ODI": 125, "T20I": 100}[c["fmt"]]
        if c["runs"] < base:
            return None
        return c["runs"] - base + (25 if won else 0) + (10 if c["notout"] else 0)
    if c["wkts"] < 6 and not (c["wkts"] >= 5 and won and c["fmt"] != "TEST"):
        return None
    return (c["wkts"] - 5) * 30 - c["conc"] / 4 + (25 if won else 0) + 20


def cid(c):
    sur = surname(c["player"]).lower()
    v = f"{c['runs']}" if c["kind"] == "bat" else f"{c['wkts']}w{c['conc']}"
    return f"auto-{sur}-{c['fmt'].lower()}-{v}-{c['date'].strftime('%Y%m%d')}"


def surname(p):
    return SURNAME.get(p, p.split()[-1])


# ------------------------------------------------------------------ verification (source 2)
def tour_titles(c):
    y, m, opp = c["date"].year, c["date"].month, c["opp"]
    seasons = [f"{y - 1}–{y % 100:02d}", str(y), f"{y}–{(y + 1) % 100:02d}"] if m <= 5 else \
              [str(y), f"{y}–{(y + 1) % 100:02d}", f"{y - 1}–{y % 100:02d}"]
    away = [f"Indian cricket team in {opp} in {s}" for s in seasons]
    home = [f"{DEM[opp]} cricket team in India in {s}" for s in seasons] if opp in DEM else []
    return (home + away) if c["ha"].lower().startswith("home") else (away + home)


def match_on(tx, c):
    sur = re.escape(surname(c["player"]))
    if c["kind"] == "bat":
        m = re.search(sur + r"[^0-9()]{0,40}?\b" + str(c["runs"]) + r"\s*\*?\s*\((\d{1,3})\)", tx)
        if m and int(m.group(1)) >= 30:
            return {"balls": int(m.group(1))}
        return None
    m = re.search(sur + r"[^0-9()]{0,40}?\b" + f"{c['wkts']}/{c['conc']}" + r"\b", tx)
    return {} if m else None


def verify(c):
    """Returns (title, extra) of the second page that shows this exact innings / spell, or None."""
    yr = str(c["date"].year)
    tried = set()
    titles = tour_titles(c)
    for q in (f"{c['player']} {c.get('runs', c.get('wkts'))} {c['opp']} {c['date'].strftime('%B %Y')} {c['fmt']}",):
        titles += [t for t in search(q) if not t.startswith(("List of", "Career of")) and t != c["player"]]
    for t in titles:
        if t in tried:
            continue
        tried.add(t)
        raw = try_page(t)
        if not raw:
            continue
        tx = text(raw)
        if c["opp"] not in tx or yr not in tx:
            continue
        ex = match_on(tx, c)
        if ex is not None:
            return t, ex
        time.sleep(0.5)
    return None


# ------------------------------------------------------------------ fact text
def H(kicker, big, sub, say, cap, stamp=None):
    d = {"type": "hook", "kicker": kicker, "big": big, "sub": sub, "say": say, "cap": cap, "caption": "hook"}
    if stamp:
        d["stamp"] = stamp
    return d


def S(kicker, big, unit, sub, say, cap=None):
    d = {"type": "stat", "kicker": kicker, "big": big, "unit": unit, "sub": sub, "say": say}
    if cap:
        d.update(cap=cap, caption="stat")
    return d


def T(head, body, say):
    return {"type": "text", "head": head, "body": body, "say": say}


def CTA(q, opts, say):
    return {"type": "cta", "question": q, "options": opts, "say": say, "cap": "*Comment* karo", "caption": "punchline"}


def hi_name(p):
    return EXTRA_HI.get(p) or names.person(p)


def result_scene(c):
    r = c["result"].lower()
    if r.startswith("won"):
        return T("NATIJA", ["INDIA JEETA"], "और भारत ने मैच जीत लिया."), "India jeeta"
    if r.startswith("lost"):
        return T("NATIJA", ["PAR INDIA HAARA"], "पर ये मैच भारत हार गया."), "India haara"
    if r.startswith("draw"):
        return T("NATIJA", ["MATCH DRAW"], "मैच ड्रॉ रहा."), "match draw"
    if r.startswith("tie"):
        return T("NATIJA", ["MATCH TIE"], "मैच टाई रहा."), "match tie"
    return None, ""


def build(c, src2, ex):
    p, sur, fmt = c["player"], surname(c["player"]), c["fmt"]
    d, y = c["date"], c["date"].year
    opp, opp_hi, name_hi, fmt_hi = c["opp"], names.team(c["opp"]), hi_name(p), FMT_HI[fmt]
    opp_s = names.short(opp)
    city = c["venue"].split(",")[-1].strip() if c["venue"] else ""
    date_up = f"{d.day} {d.strftime('%b').upper()} {y}"
    date_say = f"{d.day} {MON_HI[d.month - 1]} {y}."
    venue_up = (c["venue"] or city).upper()[:34]
    vs = f"{fmt}: INDIA vs {opp.upper()}"
    res_scene, res_txt = result_scene(c)
    seed = int(hashlib.md5(cid(c).encode()).hexdigest(), 16)
    fmt_word = "Test" if fmt == "TEST" else fmt
    if c["kind"] == "bat":
        R = f"{c['runs']}{'*' if c['notout'] else ''}"
        balls = ex["balls"]
        titles = [f"{sur} ke {R} run, {opp} ke khilaaf {y}",
                  f"{balls} gend, {R} run: {sur} vs {opp} {y}",
                  f"{sur} ki {R} wali pari: {fmt_word} {y}, {opp_s}"]
        no = re.sub(r"\D", "", c["no"])
        scenes = [H(f"{opp.upper()} KE KHILAAF", R, f"{p.upper()} • {y}",
                    f"{opp_hi} के ख़िलाफ़ {balls} गेंदों में {c['runs']} रन. {name_hi}.", f"*{R}* run", fmt_word.upper()),
                  T(date_up, [venue_up, vs], f"{date_say} {fmt_hi} मैच, सामने {opp_hi}."),
                  S(p.upper(), R, "NOT OUT" if c["notout"] else "RUN", f"{balls} gend",
                    f"{name_hi} ने {balls} गेंदों में {'नाबाद ' if c['notout'] else ''}{c['runs']} रन बनाए.", f"*{balls}* gend")]
        if no:
            scenes.append(S(f"{fmt_word.upper()} CENTURY", f"#{no}", "", f"{sur} ka career",
                            f"{fmt_hi} करियर में ये उनका शतक नंबर {no} था."))
        elif c.get("sr") and c["sr"] >= 150:        # TigZig innings: the strike rate is the story
            sr = f"{c['sr']:.0f}"
            scenes.append(S("STRIKE RATE", sr, "", f"{balls} gend, {R} run",
                            f"स्ट्राइक रेट {sr}. यानी हर सौ गेंद पर {sr} रन की रफ़्तार."))
        summary = f"{d.day} {d.strftime('%b')} {y}, {c['venue'] or city}. {p} ne {opp} ke khilaaf {fmt_word} mein {balls} gend par {R} banaye."
        thumb = (sur.upper(), R, f"vs {opp_s.upper()} {y}")
        badge = f"{R} RUN"
        cta = CTA(f"{sur.upper()} KI BEST PARI?", ["YE WALI", "AUR KOI"], f"{name_hi} की सबसे बेस्ट पारी कौन सी? कमेंट करो.")
        kind_tag = "century" if c["runs"] >= 100 else "fifty"
        tags = [p, f"{p} {c['runs']}", f"{p} {kind_tag}", f"India vs {opp} {y}", f"{fmt_word} {kind_tag}", name_hi]
        verify = {"both": [str(c["runs"]), sur], "tour": [str(balls)]}
    else:
        fig = f"{c['wkts']}/{c['conc']}"
        titles = [f"{sur} ke {fig}: {opp} ke khilaaf {fmt_word} {y}",
                  f"{c['wkts']} wicket, {c['conc']} run: {sur} vs {opp} {y}",
                  f"{sur} ka {fig} wala spell, {opp_s} {y}"]
        no = re.sub(r"\D", "", c["no"])
        ov = c.get("overs", "").strip()
        scenes = [H(f"{opp.upper()} KE KHILAAF", fig, f"{p.upper()} • {y}",
                    f"{c['wkts']} विकेट, सिर्फ़ {c['conc']} रन देकर. {name_hi}.", f"*{c['wkts']}* wicket", fmt_word.upper()),
                  T(date_up, [venue_up, vs], f"{date_say} {fmt_hi} मैच, सामने {opp_hi}."),
                  S(p.upper(), str(c["wkts"]), "WICKET", f"{ov} over, {c['conc']} run" if ov else f"{c['conc']} run",
                    f"{name_hi} ने {ov + ' ओवर में ' if ov else ''}{c['conc']} रन देकर {c['wkts']} विकेट लिए.", f"*{c['wkts']}* wicket")]
        if no:
            scenes.append(S(f"{fmt_word.upper()} 5-FOR", f"#{no}", "", f"{sur} ka career",
                            f"{fmt_hi} में ये उनका पांच विकेट हॉल नंबर {no} था."))
        summary = f"{d.day} {d.strftime('%b')} {y}, {c['venue'] or city}. {p} ne {opp} ke khilaaf {fmt_word} mein {c['conc']} run dekar {c['wkts']} wicket liye."
        thumb = (sur.upper(), fig, f"vs {opp_s.upper()} {y}")
        badge = f"{c['wkts']} WICKET"
        cta = CTA("BEST SPELL?", [sur.upper(), "AUR KOI"], f"{name_hi} का सबसे बेस्ट स्पेल कौन सा? कमेंट करो.")
        wt = "five wickets" if c["wkts"] >= 5 else f"{c['wkts']} wickets"
        tags = [p, f"{p} {fig}", f"{p} {wt}", f"India vs {opp} {y}", f"{fmt_word} {wt}", name_hi]
        verify = {"both": [fig, sur]}
    if res_scene:
        scenes.append(res_scene)
        summary += f" Natija: {res_txt}."
    scenes.append(cta)
    try:                                       # views feedback: prefer the title style that gets more views
        from . import perf
        best = sorted(titles, key=lambda t: -perf.lift("title_style", perf.title_style(t)))
        if perf.lift("title_style", perf.title_style(best[0])) > 0.05:
            titles = best
            seed = 0
    except Exception:
        pass
    title = next((t for t in titles[seed % len(titles):] + titles if len(t) <= C.TITLE_MAX), None)
    if not title:
        return None
    return dict(id=cid(c), topic=f"{p} {thumb[1]} vs {opp} {y}", date=d.isoformat(), format=fmt, players=[p],
                keywords=[opp, sur], title=title, summary=summary,
                sources=[c["src1"], WIKI + src2.replace(" ", "_")], verify=verify, tags=tags,
                hashtags=["#" + re.sub(r"\W", "", p), "#TeamIndia"], badge=badge,
                thumb=dict(zip(("top", "big", "bottom"), thumb)), scenes=scenes,
                group=f"{d.isoformat()}-{opp}", auto=True)


# ------------------------------------------------------------------ main
def bank():
    from . import factspec as F
    return F.facts(), F.used_ids()


def main(argv=None):
    ap = argparse.ArgumentParser()
    ap.add_argument("--target", type=int, default=30, help="keep at least this many unused facts")
    ap.add_argument("--max-add", type=int, default=12)
    ap.add_argument("--max-try", type=int, default=60)
    ap.add_argument("--dry", action="store_true")
    a = ap.parse_args(argv)
    facts, used = bank()
    unused = [f for f in facts if f["id"] not in used]
    need = min(a.max_add, a.target - len(unused))
    log(f"factfinder: {len(facts)} facts, {len(unused)} unused, target {a.target}, need {need}")
    if need <= 0 and not a.dry:
        return 0
    need = max(need, 3) if a.dry else need
    tried = jload(TRIED, {})
    have_ids = {f["id"] for f in facts}
    have_match = {(f.get("date"), p) for f in facts for p in f.get("players", [])}
    pool = []
    for p in BATTERS + BOWLERS:
        kind = "bat" if p in BATTERS else "bowl"
        _, cs = candidates(p, kind)
        for c in cs:
            s = interest(c)
            if s is None or cid(c) in have_ids or cid(c) in tried or (c["date"].isoformat(), p) in have_match:
                continue
            pool.append((s, c))
        time.sleep(0.3)
    try:                                        # TigZig ball-by-ball (owner 24 Dec 2026): T20I blitzes + 4-fors
        from . import tigzig
        for c in tigzig.candidates():
            s = tigzig.interest(c)
            if s is None or cid(c) in have_ids or cid(c) in tried or (c["date"].isoformat(), c["player"]) in have_match:
                continue
            pool.append((s, c))
    except Exception as e:
        log("tigzig skipped:", type(e).__name__)
    # best first, but spread across players: at most 2 per player per run
    pool.sort(key=lambda x: -x[0])
    log(f"factfinder: {len(pool)} fresh candidates")
    auto = jload(AUTO, {"facts": []})
    added, per, n_try = [], {}, 0
    for s, c in pool:
        if len(added) >= need or n_try >= a.max_try:
            break
        if per.get(c["player"], 0) >= 2:
            continue
        n_try += 1
        v = verify(c)
        if v and c.get("tig") and c["kind"] == "bat" and v[1].get("balls") != c["balls"]:
            v = None                            # TigZig and Wikipedia disagree on balls -> not used
        if not v:
            tried[cid(c)] = "nomatch"
            log("  x", cid(c))
            continue
        f = build(c, *v)
        if not f:
            tried[cid(c)] = "notitle"; continue
        tried[cid(c)] = "ok"
        added.append(f); per[c["player"]] = per.get(c["player"], 0) + 1
        log("  +", f["id"], "|", f["title"], "|", f["sources"][1])
    if a.dry:
        print(json.dumps(added[:2], ensure_ascii=False, indent=1))
        return 0
    if added:
        auto["facts"] += added
        auto["updated"] = dt.date.today().isoformat()
        auto["note"] = "Auto fact-finder: every number matched on the list page AND the match/tour page (sources)."
        jsave(AUTO, auto)
    jsave(TRIED, tried)
    log(f"factfinder: added {len(added)} (tried {n_try})")
    try:
        from . import tg
        if added:
            tg.send(f"Fact-finder: {len(added)} naye verified facts add hue. Unused ab ~{len(unused) + len(added)}.")
        elif len(unused) < 8:
            tg.alert("factfinder-empty-" + dt.date.today().isoformat(), "Fact-finder ko aaj koi naya verified fact nahi mila, bank kam hai.")
    except Exception as e:
        log("tg:", e)
    return 0


if __name__ == "__main__":
    sys.exit(main())
