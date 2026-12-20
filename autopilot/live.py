"""Current-match Shorts (owner 20 Dec 2026: "current match par bhi focus karna").

Two kinds, for every India senior men's match in data/fixtures.json (Cricbuzz):
  preview  : before the match. ODI/T20I ~8 h before start (same day); Test/early starts the evening before
             (18:00 IST). Venue, time, series so far, last match's India hero, "kaun jeetega?".
             Second source: the series page on Wikipedia must show the same date + city.
  innings  : limited-overs innings break: first-innings score + target. Second source: Cricinfo / Google News
             RSS item after the start that shows the same score.
Result / stumps recaps stay in match.py (autopilot-match).

  python -m autopilot.live check            stdlib: GitHub output need=0/1 (+ /tmp/ap_live.json)
  python -m autopilot.run live [--dry-run]  build + upload what check found
State: autopilot/state/live.json  {match_id: {preview: {...}, innings: {...}}}
"""
import datetime as dt
import json, os, re, sys, urllib.parse
from . import config as C
from . import names as N
from .util import log, jload, jsave, http_get, gh_out, summary

STATE = os.path.join(C.STATE_DIR, "live.json")
OUT = "/tmp/ap_live.json"
UTC = dt.timezone.utc
UA = {"User-Agent": "Mozilla/5.0 (CricketKaand bot; cricketkaand@proton.me)"}
WIKI_API = "https://en.wikipedia.org/w/api.php"
WIKI_RAW = "https://en.wikipedia.org/w/index.php?title={t}&action=raw"
MONTHS = ["January", "February", "March", "April", "May", "June", "July", "August", "September", "October",
          "November", "December"]


def _st(m):
    return dt.datetime.fromtimestamp(m["start"] / 1000, UTC)


def done(mid, kind):
    return bool(jload(STATE, {}).get(str(mid), {}).get(kind))


def mark(m, kind, vid, extra=None):
    s = jload(STATE, {})
    e = s.setdefault(str(m["id"]), {"desc": m["desc"]})
    e[kind] = dict({"video_id": vid, "at": C.now_ist().isoformat(timespec="minutes")}, **(extra or {}))
    jsave(STATE, s)


def hi_desc(desc):
    for a, b in (("1st", "पहला"), ("2nd", "दूसरा"), ("3rd", "तीसरा"), ("4th", "चौथा"), ("5th", "पाँचवाँ"),
                 ("Test", "टेस्ट"), ("ODI", "वनडे"), ("T20I", "टी-ट्वेंटी")):
        desc = desc.replace(a, b)
    return desc


def same_series(x, m):
    """Cricbuzz names the same tour differently at times ('India v Sri Lanka'): same opponent within 25 days."""
    return opp_of(x) == opp_of(m) and abs(x["start"] - m["start"]) <= 25 * 86400e3


CITY_HI = {"Rajkot": "राजकोट", "Cuttack": "कटक", "Pune": "पुणे", "Kolkata": "कोलकाता", "Hyderabad": "हैदराबाद",
           "Mumbai": "मुंबई", "Nagpur": "नागपुर", "Chennai": "चेन्नई", "Guwahati": "गुवाहाटी", "Ranchi": "रांची",
           "Ahmedabad": "अहमदाबाद", "Bengaluru": "बेंगलुरु", "Delhi": "दिल्ली", "Visakhapatnam": "विशाखापत्तनम",
           "Lucknow": "लखनऊ", "Indore": "इंदौर", "Dharamsala": "धर्मशाला", "Mohali": "मोहाली", "Jaipur": "जयपुर",
           "Thiruvananthapuram": "तिरुवनंतपुरम", "Raipur": "रायपुर", "Kanpur": "कानपुर", "Johannesburg": "जोहान्सबर्ग",
           "Cape Town": "केप टाउन", "Centurion": "सेंचुरियन", "Bloemfontein": "ब्लूमफ़ोंटेन", "Victoria Falls": "विक्टोरिया फ़ॉल्स"}


def city_hi(c):
    return CITY_HI.get(c) or N.person(c)


def opp_of(m):
    return m["team2"] if m["team1"] == "India" else m["team1"]


# ------------------------------------------------------------------ preview timing
def preview_time(m):
    """When the preview should go out (IST)."""
    st = _st(m).astimezone(C.IST)
    pref = st - dt.timedelta(hours=8)
    if pref.hour < 8 or pref.date() != st.date():
        prev = st.date() - dt.timedelta(days=1)
        pref = dt.datetime(prev.year, prev.month, prev.day, 18, 0, tzinfo=C.IST)
    return pref


def preview_due(now=None):
    now = now or dt.datetime.now(UTC)
    for m in jload(C.FIXTURES, {"matches": []}).get("matches", []):
        if m.get("state") not in (None, "Upcoming", "Preview"):
            continue
        if done(m["id"], "preview"):
            continue
        st = _st(m)
        if preview_time(m) <= now <= st - dt.timedelta(minutes=45):
            return m
    return None


# ------------------------------------------------------------------ second sources
def wiki_series_page(m):
    """Raw wikitext of the series page on Wikipedia, or (None, None)."""
    opp = opp_of(m)
    year = _st(m).astimezone(C.IST).year
    qs = [m.get("series", ""), f"{opp} cricket team in India {year}", f"Indian cricket team in {opp} {year}",
          f"{opp} India cricket series {year}"]
    seen = set()
    for q in qs:
        if not q:
            continue
        try:
            u = WIKI_API + "?" + urllib.parse.urlencode({"action": "query", "list": "search", "srsearch": q,
                                                        "format": "json", "srlimit": 4})
            hits = json.loads(http_get(u, timeout=20, tries=2, headers=UA))["query"]["search"]
        except Exception as e:
            log("wiki search failed", type(e).__name__); continue
        for h in hits:
            t = h["title"]
            if t in seen or "cricket" not in t.lower():
                continue
            seen.add(t)
            try:
                raw = http_get(WIKI_RAW.format(t=urllib.parse.quote(t.replace(" ", "_"))), timeout=20, tries=2, headers=UA)
            except Exception:
                continue
            if opp.lower() in raw.lower() and "india" in raw.lower():
                d = _st(m).astimezone(C.IST)
                if f"{d.day} {MONTHS[d.month - 1]} {d.year}" in raw and m.get("city", "").lower() in raw.lower():
                    return "https://en.wikipedia.org/wiki/" + urllib.parse.quote(t.replace(" ", "_")), raw
    return None, None


def rss_confirm(m, ok):
    from . import match as M
    q = f'"{m["team1"]}" "{m["team2"]}" {m["desc"]}'
    for f in M.CI_RSS + [M.GNEWS.format(q=urllib.parse.quote(q))]:
        for it in M._rss_items(f):
            if not M._after(it, m["start"] + 3 * 3600e3):        # item must be after the start
                continue
            if ok(it["title"] + " " + it["desc"]):
                log("second source:", it["title"][:90])
                return it["link"]
    return None


# ------------------------------------------------------------------ preview spec
def _series_so_far(m, raw):
    """Completed matches of the same series before this one, each result double-checked
    (our recap of it went out on 2 sources, or the Wikipedia series page shows the same result)."""
    recaps = jload(C.RECAPS, {})
    out = []
    for x in jload(C.FIXTURES, {"matches": []})["matches"]:
        if not same_series(x, m) or x["start"] >= m["start"] or x.get("state") != "Complete":
            continue
        st = x.get("status", "")
        mm = re.search(r"(.+?) won by (\d+) (runs?|wkts?|wickets?)", st)
        if not mm:
            continue
        ok = str(x["id"]) in recaps or (raw and re.search(
            rf"{re.escape(mm.group(1))}\]*\s*won by\s*{mm.group(2)}\s*(run|wicket|wkt)", raw, re.I))
        if ok:
            out.append({"m": x, "winner": mm.group(1).strip(), "margin": mm.group(2),
                        "unit": "run" if mm.group(3).startswith("run") else "wkt"})
    return out


def build_preview(m, src2, raw):
    from . import match as M
    opp = opp_of(m); so, sopp = "IND", N.short(opp).upper()
    st = _st(m).astimezone(C.IST); today = C.now_ist().date()
    day_hi = "आज" if st.date() == today else "कल"
    day_ro = "aaj" if st.date() == today else "kal"
    part = "सुबह" if st.hour < 12 else ("दोपहर" if st.hour < 16 else "शाम")
    h12 = st.hour % 12 or 12
    t_hi = (f"साढ़े {h12} बजे" if st.minute == 30 else f"{h12} बजे")
    t_big = f"{h12}{':30' if st.minute == 30 else ''} {'AM' if st.hour < 12 else 'PM'}"
    city = m.get("city", ""); c_hi = city_hi(city)
    pre = f"{so} vs {sopp} • {m['desc']}".upper()
    scenes = [{"type": "hook", "kicker": pre, "big": t_big, "sub": f"{day_ro.upper()} • {city.upper()}",
               "say": f"{N.team('India')} बनाम {N.team(opp)}, {hi_desc(m['desc'])} {day_hi} {part} {t_hi}, {c_hi} में!",
               "cap": f"*{day_ro.capitalize()} {t_big}*", "caption": "hook"}]
    hist = _series_so_far(m, raw)
    same = [h for h in hist if h["m"]["format"] == m["format"]]
    other = [h for h in hist if h["m"]["format"] != m["format"]]
    say_hist, rows = [], []
    if other:
        f2 = other[0]["m"]["format"]; f2n = {"ODI": "ODI", "TEST": "TEST", "T20": "T20I"}.get(f2, f2)
        iw = sum(1 for h in other if h["winner"] == "India"); ow = sum(1 for h in other if h["winner"] != "India")
        rows.append([f"{f2n} SERIES", f"IND {iw}-{ow}"])
        if iw == ow:
            say_hist.append(f"{hi_desc(f2n)} सीरीज़ {iw}-{ow} से बराबर रही.")
        else:
            say_hist.append(f"{hi_desc(f2n)} सीरीज़ {'भारत ने' if iw > ow else N.team(opp) + ' ने'} {max(iw, ow)}-{min(iw, ow)} से जीती.")
    for h in same[-3:]:
        w = "IND" if h["winner"] == "India" else sopp
        rows.append([h["m"]["desc"], f"{w} {h['margin']} {h['unit'].upper()}"])
    if same:
        iw = sum(1 for h in same if h["winner"] == "India"); ow = len(same) - iw
        say_hist.append(f"इस सीरीज़ में अभी स्कोर: भारत {iw}, {N.team(opp)} {ow}.")
    elif not other:
        say_hist.append("सीरीज़ का पहला मुकाबला.")
    if rows:
        scenes.append({"type": "rows", "title": "SERIES AB TAK", "rows": rows, "hl": -1, "say": " ".join(say_hist)})
    players, sources = [], [M.SCHEDULE, src2]
    if hist:
        last = hist[-1]["m"]
        try:
            card = M.scorecard(last["id"])
            bat, bowl = M._best(card, True)
            if bat and bat.get("runs", 0) >= 30:
                players.append(bat["batName"])
                scenes.append({"type": "stat", "kicker": f"PICHHLE MATCH KA HERO", "big": str(bat["runs"]), "unit": "RUN",
                               "sub": f"{bat['batName']} • {bat.get('balls', 0)} gend",
                               "say": f"पिछले मैच में {N.person(bat['batName'])} ने {bat['runs']} रन ठोके, {bat.get('balls', 0)} गेंदों में.",
                               "cap": f"*{bat['runs']}* run", "caption": "stat", "player": bat["batName"]})
            elif bowl and bowl.get("wickets", 0) >= 3:
                players.append(bowl["bowlName"])
                scenes.append({"type": "stat", "kicker": "PICHHLE MATCH KA HERO", "big": f"{bowl['wickets']}/{bowl['runs']}",
                               "unit": "WICKET", "sub": bowl["bowlName"],
                               "say": f"पिछले मैच में {N.person(bowl['bowlName'])} ने {bowl['wickets']} विकेट लिए.",
                               "player": bowl["bowlName"]})
            sources.append(card["url"])
        except Exception as e:
            log("preview hero skipped", type(e).__name__)
    nxt = [x for x in jload(C.FIXTURES, {"matches": []})["matches"]
           if same_series(x, m) and x["start"] > m["start"] and x["format"] == m["format"]][:2]
    if nxt:
        body = [f"{_st(x).astimezone(C.IST).strftime('%d %b').upper()} • {x.get('city', '').upper()}" for x in nxt]
        scenes.append({"type": "text", "head": "AAGE KE MATCH", "body": body,
                       "say": "इसके बाद " + " और ".join(city_hi(x.get("city", "")) for x in nxt) + " में मुकाबले."})
    scenes.append({"type": "cta", "question": "KAUN JEETEGA?", "options": ["INDIA", sopp],
                   "say": f"आज कौन जीतेगा? भारत या {N.team(opp)}? कमेंट में बताओ!" if day_ro == "aaj"
                   else f"कौन जीतेगा? भारत या {N.team(opp)}? कमेंट में बताओ!", "cap": "*Comment* karo", "caption": "punchline"})
    from . import hindi
    for s in scenes:
        s["say"] = hindi.speak(s["say"])
    title = f"{so} vs {N.short(opp)} {m['desc']} {day_ro} {city} mein! Preview"
    summary_txt = (f"{m['team1']} vs {m['team2']}, {m['desc']} ({m.get('series', '')}): {st.strftime('%d %b %Y, %I:%M %p')} IST, "
                   f"{m.get('venue', '')}, {city}. " + " ".join(f"{h['m']['desc']}: {h['m'].get('status', '')}." for h in hist))
    return {"id": f"preview-{m['id']}", "kind": "preview", "title": title, "summary": summary_txt,
            "tags": ["India vs " + opp, f"IND vs {N.short(opp)}", m["desc"], m.get("series", ""), city, "match preview",
                     "Team India", "cricket news hindi", f"भारत बनाम {N.team(opp)}"] + players,
            "hashtags": ["#" + re.sub(r"\W", "", f"INDvs{N.short(opp)}"), "#MatchPreview"],
            "badge": "PREVIEW", "sources": sources, "players": players,
            "thumb": {"top": pre[:28], "big": t_big[:8], "bottom": f"{day_ro.upper()} {city.upper()}"[:22]},
            "scenes": scenes, "photos": [],
            "match": {"id": m["id"], "team1": m["team1"], "team2": m["team2"], "desc": m["desc"], "year": st.year},
            "voice_speed": 1.08}


# ------------------------------------------------------------------ innings break
MAXOV = {"T20": 20, "ODI": 50}


def innings_due(now=None):
    """(match, card) at a limited-overs innings break, else None."""
    from . import match as M
    now = now or dt.datetime.now(UTC)
    for m in jload(C.FIXTURES, {"matches": []}).get("matches", []):
        if m["format"] not in MAXOV or done(m["id"], "innings"):
            continue
        st = _st(m)
        if not (st + dt.timedelta(hours=1) <= now <= st + dt.timedelta(hours=5 if m["format"] == "T20" else 9)):
            continue
        try:
            card = M.scorecard(m["id"])
        except Exception as e:
            log("scorecard failed", m["id"], type(e).__name__); continue
        rows = M._innings_rows(card)
        state = str(card["header"].get("state", "")).lower()
        if card["header"].get("complete") or "complete" in state or not rows:
            continue
        r1 = rows[0]
        first_done = r1["wkts"] >= 10 or float(r1["overs"] or 0) >= MAXOV[m["format"]] or "innings break" in state
        early_second = len(rows) == 1 or (len(rows) == 2 and float(rows[1]["overs"] or 0) <= 3)
        if first_done and early_second and len(rows) <= 2:
            return m, card
    return None


def score_pats(r):
    w = r["wkts"]
    if w >= 10:
        return [rf"\b{r['runs']}\s*all\s*out", rf"all\s*out\s*(for\s*)?{r['runs']}\b", rf"\b{r['runs']}/10\b"]
    return [rf"\b{r['runs']}\s*/\s*{w}\b", rf"\b{r['runs']}\s*-\s*{w}\b", rf"\b{r['runs']}\s*for\s*{w}\b",
            rf"target\s*(of\s*)?{r['runs'] + 1}\b"]


def build_innings(m, card, src2):
    from . import match as M
    rows = M._innings_rows(card)
    r1 = rows[0]
    opp = opp_of(m); sopp = N.short(opp).upper()
    tgt = card["header"].get("revisedTarget") or {}
    target = (tgt.get("revisedTarget") if isinstance(tgt, dict) else None) or r1["runs"] + 1
    inn = card["innings"][0]
    bt = inn.get("batTeamDetails", {}); bw = inn.get("bowlTeamDetails", {})
    bat_team = bt.get("batTeamName", r1["team"])
    india_bat = bt.get("batTeamId") == C.INDIA_TEAM_ID
    chase = opp if india_bat else "India"
    top = max((bt.get("batsmenData") or {}).values(), key=lambda b: b.get("runs", 0), default=None)
    bb = max((bw.get("bowlersData") or {}).values(), key=lambda b: (b.get("wickets", 0), -b.get("runs", 0)), default=None)
    pre = f"IND vs {sopp} • {m['desc']}".upper()
    sc_hi = f"{r1['runs']} रन" + (" पर ऑल आउट" if r1["wkts"] >= 10 else f", {r1['wkts']} विकेट पर")
    scenes = [{"type": "hook", "kicker": pre + " • INNINGS BREAK", "big": r1["score"], "sub": f"TARGET {target}",
               "say": f"{N.team(bat_team)} ने बनाए {sc_hi}! {N.team(chase)} को चाहिए {target} रन.",
               "cap": f"Target *{target}*", "caption": "hook"}]
    players = []
    if top and top.get("runs", 0) >= 20:
        if india_bat:
            players.append(top["batName"])
        scenes.append({"type": "stat", "kicker": top["batName"].upper(), "big": str(top["runs"]), "unit": "RUN",
                       "sub": f"{top.get('balls', 0)} gend • {top.get('fours', 0)} chauke • {top.get('sixes', 0)} chhakke",
                       "say": f"सबसे ज़्यादा रन {N.person(top['batName'])}: {top['runs']} रन, {top.get('balls', 0)} गेंदों में.",
                       "cap": f"*{top['runs']}* run", "caption": "stat", "player": top["batName"]})
    if bb and bb.get("wickets", 0) >= 2:
        if not india_bat:
            players.append(bb["bowlName"])
        scenes.append({"type": "stat", "kicker": bb["bowlName"].upper(), "big": f"{bb['wickets']}/{bb['runs']}",
                       "unit": "WICKET", "sub": f"{bb.get('overs', 0)} over",
                       "say": f"गेंदबाज़ी में {N.person(bb['bowlName'])}: {bb['wickets']} विकेट, {bb['runs']} रन देकर.",
                       "player": bb["bowlName"]})
    ov = MAXOV[m["format"]]
    rr = round(target / ov, 2)
    scenes.append({"type": "text", "head": "CHASE", "body": [f"{target} RUN • {ov} OVER", f"RRR {rr}"],
                   "say": f"{ov} ओवर में {target} रन, यानी हर ओवर करीब {round(rr)} रन."})
    scenes.append({"type": "cta", "question": "CHASE HOGA?", "options": ["HAAN", "NAHI"],
                   "say": f"क्या {N.team(chase)} ये चेज़ कर पाएगा? कमेंट में बताओ!", "cap": "*Comment* karo", "caption": "punchline"})
    from . import hindi
    for s in scenes:
        s["say"] = hindi.speak(s["say"])
    title = f"{N.short(bat_team)} {r1['score']}! {N.short(chase)} ko {target} chahiye | {m['desc']}"
    smry = (f"{m['team1']} vs {m['team2']}, {m['desc']}, innings break: {bat_team} {r1['score']} ({r1['overs']} ov). "
            f"Target {target}." + (f" Top score: {top['batName']} {top['runs']} ({top.get('balls', 0)})." if top else "")
            + (f" Best bowling: {bb['bowlName']} {bb['wickets']}/{bb['runs']}." if bb else ""))
    return {"id": f"innings-{m['id']}", "kind": "innings", "title": title, "summary": smry,
            "tags": [f"India vs {opp}", f"IND vs {N.short(opp)}", m["desc"], m.get("series", ""), "live score",
                     "innings break", "Team India", "cricket news hindi"] + players,
            "hashtags": ["#" + re.sub(r"\W", "", f"INDvs{N.short(opp)}"), "#LiveCricket"],
            "badge": "LIVE", "sources": [card["url"], src2], "players": players,
            "thumb": {"top": pre[:28], "big": r1["score"][:8], "bottom": f"TARGET {target}"[:22]},
            "scenes": scenes, "photos": [],
            "match": {"id": m["id"], "team1": m["team1"], "team2": m["team2"], "desc": m["desc"],
                      "year": _st(m).astimezone(C.IST).year},
            "voice_speed": 1.12}


# ------------------------------------------------------------------ modes
def find():
    """{'kind', 'match', 'spec'} for what is due now, else None (stdlib only)."""
    from . import match as M
    force = os.environ.get("AP_LIVE_FORCE", "")                # dry-run tests only: preview:<match id>
    if force.startswith("preview:") and os.environ.get("AP_DRY_RUN") == "1":
        m = next(x for x in jload(C.FIXTURES, {"matches": []})["matches"] if str(x["id"]) == force.split(":")[1])
        src2, raw = wiki_series_page(m)
        return {"kind": "preview", "match": m, "spec": build_preview(m, src2 or M.SCHEDULE, raw)}
    hit = innings_due()
    if hit:
        m, card = hit
        r1 = M._innings_rows(card)[0]
        pats = score_pats(r1)
        src2 = rss_confirm(m, lambda t: any(re.search(p, t, re.I) for p in pats))
        if src2:
            return {"kind": "innings", "match": m, "spec": build_innings(m, card, src2)}
        log("innings break: no second source yet", m["id"])
    m = preview_due()
    if m:
        src2, raw = wiki_series_page(m)
        if src2:
            return {"kind": "preview", "match": m, "spec": build_preview(m, src2, raw)}
        log("preview: series page does not confirm date+city yet", m["id"])
    return None


def check():
    try:
        from .run import fixtures_fresh
        fixtures_fresh(12)
    except Exception as e:
        log("fixtures refresh failed", type(e).__name__)
    found = find()
    if found:
        json.dump(found, open(OUT, "w"), ensure_ascii=False)
        summary(f"live: {found['kind']} for {found['match']['id']}: **{found['spec']['title']}**")
    gh_out("need", "1" if found else "0")
    log("live check:", found["kind"] if found else "nothing due")
    return found


def run():
    """Build + upload (called from autopilot.run live)."""
    from . import publish as P
    from .run import build, dry
    found = jload(OUT, None) or find()
    if not found:
        log("live: nothing due"); return None
    m, kind, spec = found["match"], found["kind"], found["spec"]
    if done(m["id"], kind) and not dry():
        log("live: already done", kind, m["id"]); return None
    built = build(spec)
    P.check_content(spec, built, "live-" + kind)
    if dry():
        log("dry-run live built:", built["meta"]["title"]); return None
    reserve = 2 if kind == "preview" else 1                       # keep room for innings break / result
    vid, entry = P.upload(spec, built, "live-" + kind, reserve=reserve)
    mark(m, kind, vid, {"title": built["meta"]["title"]})
    gh_out("video_id", vid)
    return vid


if __name__ == "__main__":
    if sys.argv[1:2] == ["check"]:
        check()
    else:
        print(__doc__)
