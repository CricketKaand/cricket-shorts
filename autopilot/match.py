"""India senior men's matches: fixtures, result / stumps detection, second-source check,
and the recap spec (stdlib only, so the cheap polling step needs no installs).

Primary source: Cricbuzz (team page schedule/results + live-cricket-scorecard/<id>,
data embedded in the Next.js page as matchHeader / scoreCard JSON).
Second source (required before any upload): a Google News RSS headline or a Cricinfo
RSS item that states the same result (winner + margin, or 'draw'), or for stumps the
same day number + score.
"""
import datetime as dt
import html, json, re, urllib.parse
from . import config as C
from . import names as N
from .util import log, http_get, jload, jsave

DEC = json.JSONDecoder()
SCHEDULE = C.CRICBUZZ + "/cricket-team/india/2/schedule"
RESULTS = C.CRICBUZZ + "/cricket-team/india/2/results"
SCORECARD = C.CRICBUZZ + "/live-cricket-scorecard/{id}"
CI_RSS = ["https://www.espncricinfo.com/rss/content/story/feeds/0.xml",
          "https://www.espncricinfo.com/rss/content/story/feeds/6.xml"]
GNEWS = "https://news.google.com/rss/search?q={q}&hl=en-IN&gl=IN&ceid=IN:en"


# ------------------------------------------------------------------ parsing helpers
def _page(url):
    return http_get(url, timeout=30).replace('\\"', '"')


def _objects(text, key):
    """All JSON objects that start with {"<key>": in a page."""
    out = []
    for m in re.finditer(r'\{"%s":' % re.escape(key), text):
        try:
            o, _ = DEC.raw_decode(text, m.start()); out.append(o[key])
        except ValueError:
            continue
    return out


def _value(text, key):
    i = text.find(f'"{key}":')
    if i < 0:
        return None
    try:
        return DEC.raw_decode(text, i + len(key) + 3)[0]
    except ValueError:
        return None


def in_scope(series, desc, fmt, t1, t2, match_type="International"):
    blob = f"{series} {desc}".lower()
    if 2 not in (t1, t2) or fmt not in C.FORMATS:
        return False
    if match_type and match_type.lower() not in ("international", ""):
        return False
    return not any(w in blob for w in C.SCOPE_BLOCK_WORDS)


# ------------------------------------------------------------------ fixtures
def refresh_fixtures():
    """Rebuild data/fixtures.json from the Cricbuzz India schedule + results pages."""
    old = jload(C.FIXTURES, {"matches": []})
    found = {}
    for url in (SCHEDULE, RESULTS):
        try:
            txt = _page(url)
        except Exception as e:
            log("fixtures fetch failed", url, type(e).__name__); continue
        for mi in _objects(txt, "matchInfo"):
            try:
                t1, t2 = mi["team1"]["teamId"], mi["team2"]["teamId"]
                if not in_scope(mi.get("seriesName", ""), mi.get("matchDesc", ""), mi.get("matchFormat", ""), t1, t2,
                                mi.get("matchType", "International")):
                    continue
                found[mi["matchId"]] = {
                    "id": mi["matchId"], "desc": mi["matchDesc"], "format": mi["matchFormat"],
                    "series": mi["seriesName"], "start": int(mi["startDate"]), "end": int(mi.get("endDate") or mi["startDate"]),
                    "team1": mi["team1"]["teamName"], "team2": mi["team2"]["teamName"],
                    "venue": (mi.get("venueInfo") or {}).get("ground", ""), "city": (mi.get("venueInfo") or {}).get("city", ""),
                    "state": mi.get("state", ""), "status": mi.get("status", "")}
            except (KeyError, TypeError, ValueError):
                continue
    if not found:
        log("fixtures: nothing parsed, keeping old file"); return old
    now_ms = dt.datetime.now(dt.timezone.utc).timestamp() * 1000
    keep = {m["id"]: m for m in old.get("matches", []) if m["start"] > now_ms - 10 * 86400e3}
    keep.update(found)
    data = {"updated": C.now_ist().isoformat(timespec="minutes"), "source": SCHEDULE,
            "matches": sorted(keep.values(), key=lambda m: m["start"])}
    jsave(C.FIXTURES, data)
    log("fixtures:", len(data["matches"]))
    return data


def fixtures():
    return jload(C.FIXTURES, {"matches": []}).get("matches", [])


def windows(m):
    """[(from_utc, to_utc)] polling windows for one match, from config.WINDOWS + stumps checks."""
    st = dt.datetime.fromtimestamp(m["start"] / 1000, dt.timezone.utc)
    out = [(st + dt.timedelta(hours=a), st + dt.timedelta(hours=b)) for a, b in C.WINDOWS.get(m["format"], [])]
    if m["format"] == "TEST":            # stumps on days 1-2 (days 3-5 are inside the result windows)
        for d in (0, 1):
            out.append((st + dt.timedelta(hours=24 * d + 7.0), st + dt.timedelta(hours=24 * d + 8.6)))
    return out


def active_matches(now=None, slack_h=None):
    """Matches that started and may need a recap (not yet older than RECAP_MAX_AGE_H after end)."""
    now = now or dt.datetime.now(dt.timezone.utc)
    slack = dt.timedelta(hours=slack_h if slack_h is not None else C.RECAP_MAX_AGE_H)
    out = []
    for m in fixtures():
        st = dt.datetime.fromtimestamp(m["start"] / 1000, dt.timezone.utc)
        en = dt.datetime.fromtimestamp(max(m["end"], m["start"]) / 1000, dt.timezone.utc)
        if m["format"] != "TEST":
            en = st + dt.timedelta(hours=12)
        if st <= now <= en + slack:
            out.append(m)
    return out


# ------------------------------------------------------------------ scorecard
def scorecard(match_id):
    txt = _page(SCORECARD.format(id=match_id))
    hdr = _value(txt, "matchHeader") or {}
    sc = _value(txt, "scoreCard") or []
    return {"header": hdr, "innings": sc, "url": SCORECARD.format(id=match_id)}


def _innings_rows(card):
    rows = []
    for inn in card["innings"]:
        s = inn.get("scoreDetails", {}); team = inn.get("batTeamDetails", {}).get("batTeamName", "")
        w = s.get("wickets", 0)
        score = f"{s.get('runs', 0)}" + ("" if w >= 10 else f"/{w}") + ("d" if s.get("isDeclared") else "")
        rows.append({"team": team, "runs": s.get("runs", 0), "wkts": w, "overs": s.get("overs", 0), "score": score,
                     "declared": bool(s.get("isDeclared")), "n": inn.get("inningsId")})
    return rows


def _best(card, india=True):
    """(top batter dict, best bowler dict) for India (or the opponent)."""
    bat, bowl = None, None
    for inn in card["innings"]:
        bt = inn.get("batTeamDetails", {}); bw = inn.get("bowlTeamDetails", {})
        if (bt.get("batTeamId") == C.INDIA_TEAM_ID) == india:
            for b in (bt.get("batsmenData") or {}).values():
                if bat is None or b.get("runs", 0) > bat.get("runs", 0):
                    bat = b
        if (bw.get("bowlTeamId") == C.INDIA_TEAM_ID) == india:
            for b in (bw.get("bowlersData") or {}).values():
                key = (b.get("wickets", 0), -b.get("runs", 0))
                if bowl is None or key > (bowl.get("wickets", 0), -bowl.get("runs", 0)):
                    bowl = b
    return bat, bowl


def detect(m, card, done):
    """What recap (if any) this match needs now: ('result', None) / ('stumps', day) / (None, why)."""
    h = card["header"]; state = (h.get("state") or "").lower(); status = h.get("status") or ""
    key = str(m["id"])
    if h.get("complete") or state == "complete":
        res = h.get("result") or {}
        if res.get("resultType") not in ("win", "draw", "tie"):
            return None, f"complete without a result ({res.get('resultType')})"
        if done.get(key, {}).get("result"):
            return None, "result recap already done"
        return "result", None
    if m["format"] == "TEST" and state == "stumps":
        mday = re.search(r"Day\s*(\d)", status, re.I)
        day = int(mday.group(1)) if mday else None
        if not day:
            st = dt.datetime.fromtimestamp(m["start"] / 1000, dt.timezone.utc)
            day = (dt.datetime.now(dt.timezone.utc) - st).days + 1
        if day >= 5:
            return None, "day 5 stumps = result soon"
        if str(day) in done.get(key, {}).get("stumps", {}):
            return None, f"stumps day {day} already done"
        return "stumps", day
    return None, f"state={h.get('state')} status={status[:60]}"


# ------------------------------------------------------------------ second source
def _rss_items(url):
    try:
        x = http_get(url, timeout=25)
    except Exception as e:
        log("rss failed", url[:60], type(e).__name__); return []
    out = []
    for it in re.findall(r"<item>(.*?)</item>", x, re.S):
        g = lambda tag: html.unescape(re.sub(r"<!\[CDATA\[|\]\]>", "", (re.search(rf"<{tag}[^>]*>(.*?)</{tag}>", it, re.S) or [None, ""])[1])).strip()
        out.append({"title": g("title"), "link": g("link"), "desc": re.sub(r"<[^>]+>", " ", g("description")), "date": g("pubDate")})
    return out


def _after(item, start_ms):
    try:
        from email.utils import parsedate_to_datetime
        return parsedate_to_datetime(item["date"]).timestamp() * 1000 >= start_ms - 3 * 3600e3
    except Exception:
        return True


def confirm(m, card, kind, day=None):
    """Return a second-source URL that agrees with Cricbuzz, or None."""
    h = card["header"]; res = h.get("result") or {}
    t1, t2 = m["team1"], m["team2"]
    if kind == "result":
        if res.get("resultType") == "win":
            margin = str(res.get("winningMargin", ""))
            unit = "innings" if res.get("winByInnings") else ("run" if res.get("winByRuns") else "wick|wkt")
            winner = res.get("winningTeam", "")
            loser = t2 if winner == t1 else t1
            def ok(text):
                tl = text.lower()
                return (winner.lower() in tl and re.search(rf"\b{margin}\s*-?\s*({unit})", tl)) or \
                       (re.search(rf"\b{margin}\s*-?\s*({unit})", tl) and loser.lower() in tl and re.search(r"beat|won|win|thrash|clinch|seal", tl))
        else:
            def ok(text):
                tl = text.lower()
                return (t1.lower() in tl or N.short(t1).lower() in tl) and re.search(r"\bdraw|drawn|\btie\b|tied", tl)
        q = f'"{t1}" "{t2}" {m["desc"]} result'
    else:
        inns = _innings_rows(card)
        last = inns[-1] if inns else None
        if not last:
            return None
        nums = {str(last["runs"]), f"{last['runs']}/{last['wkts']}", f"{last['runs']}-{last['wkts']}"}
        def ok(text):
            tl = text.lower()
            return (f"day {day}" in tl or "stumps" in tl) and any(re.search(rf"(?<!\d){re.escape(n)}(?!\d)", tl) for n in nums)
        q = f'"{t1}" "{t2}" {m["desc"]} day {day}'
    feeds = CI_RSS + [GNEWS.format(q=urllib.parse.quote(q))]
    for f in feeds:
        for it in _rss_items(f):
            if not _after(it, m["start"]):
                continue
            if ok(it["title"] + " " + it["desc"]):
                log("second source:", it["title"][:90])
                return it["link"]
    log("no second source yet for", m["id"], kind)
    return None


# ------------------------------------------------------------------ recap spec
def _hi_status(status, teams):
    m = re.search(r"([A-Za-z ]+?)\s+(lead|trail)\s+by\s+(\d+)\s+runs?", status or "", re.I)
    if not m:
        return None
    t = m.group(1).strip()
    full = next((x for x in teams if x.lower() == t.lower() or N.short(x).lower() == t.lower()), t)
    return f"{N.team(full)} {m.group(3)} रन से {'आगे' if m.group(2).lower() == 'lead' else 'पीछे'} है."


def _sn(name):
    """Short display name: surname (Roman) for captions/options."""
    if not name:
        return ""
    parts = name.split()
    if len(parts) > 1 and parts[-1] in ("Singh", "Patel", "Sharma", "Yadav", "Kumar", "Khan", "Reddy", "Varma", "Krishna"):
        return parts[0]
    return parts[-1]


def recap_spec(m, card, kind, day, src2):
    h = card["header"]; res = h.get("result") or {}
    t1, t2 = m["team1"], m["team2"]
    opp = t2 if t1 == "India" else t1
    inns = _innings_rows(card)
    bat, bowl = _best(card, True)
    obat, obowl = _best(card, False)
    desc = m["desc"]; sdesc = desc.replace(" Test", " Test").replace("T20I", "T20I")
    pre = f"{N.short(t1)} vs {N.short(t2)} • {sdesc}".upper()
    hi_desc = desc.replace("1st", "पहला").replace("2nd", "दूसरा").replace("3rd", "तीसरा").replace("4th", "चौथा") \
                  .replace("5th", "पाँचवाँ").replace("Test", "टेस्ट").replace("ODI", "वनडे").replace("T20I", "टी-ट्वेंटी")
    scenes, tags = [], [t1, t2, f"{N.short(t1)} vs {N.short(t2)}", f"India vs {opp}", m["series"], desc,
                        f"भारत बनाम {N.team(opp)}", "Team India", "cricket news hindi"]
    if kind == "result":
        if res.get("resultType") == "win":
            mg = res.get("winningMargin")
            if res.get("winByInnings"):
                big, unit_hi, unit_r = f"INN+{mg}", f"एक पारी और {mg} रन", f"pari aur {mg} run"
            elif res.get("winByRuns"):
                big, unit_hi, unit_r = f"{mg} RUN", f"{mg} रन", f"{mg} run"
            else:
                big, unit_hi, unit_r = f"{mg} WKT", f"{mg} विकेट", f"{mg} wicket"
            india_won = res.get("winningTeam") == "India"
            if india_won:
                say0 = f"भारत ने {N.team(opp)} को {unit_hi} से हरा दिया!"
                sub, stamp = "INDIA JEET GAYA", "WIN"
                title = f"India ne {N.short(opp)} ko {unit_r} se haraya! {desc}"
            else:
                say0 = f"{N.team(opp)} ने भारत को {unit_hi} से हरा दिया."
                sub, stamp = f"{N.short(opp).upper()} JEETA", "LOSS"
                title = f"{N.short(opp)} ne India ko {unit_r} se haraya | {desc}"
        else:
            big = "DRAW" if res.get("resultType") == "draw" else "TIE"
            say0 = f"{hi_desc} {'ड्रॉ' if big == 'DRAW' else 'टाई'} पर ख़त्म."
            sub, stamp = "MATCH " + big, None
            title = f"{desc} {big.lower()}! " + (f"{_sn(bat['batName'])} ke {bat['runs']} run" if bat else "")
        hook = {"type": "hook", "kicker": pre, "big": big, "sub": sub, "say": say0, "cap": f"*{big}*", "caption": "hook"}
        if stamp:
            hook["stamp"] = stamp
        badge = "RESULT"
    else:
        last = inns[-1]
        big = last["score"]
        say0 = f"{hi_desc}, दिन {day} का खेल ख़त्म. {N.team(last['team'])} {last['runs']} रन" + \
               (f", {last['wkts']} विकेट पर." if last["wkts"] < 10 else " पर ऑल आउट.")
        hook = {"type": "hook", "kicker": f"{pre} • DAY {day}", "big": big, "sub": f"{N.short(last['team']).upper()} • STUMPS",
                "say": say0, "cap": f"Day {day}: *{big}*", "caption": "hook"}
        title = f"Day {day} stumps: {N.short(last['team'])} {big} | {N.short(t1)} vs {N.short(t2)} {desc}"
        badge = f"DAY {day}"
    scenes.append(hook)
    if inns:
        rows = [[f"{N.short(r['team'])} inn {i + 1 if len(inns) > 2 else ''}".strip(), r["score"]] for i, r in enumerate(inns[-4:])]
        say = " ".join(f"{N.team(r['team'])} {r['runs']}" + (f" पर {r['wkts']}" if r["wkts"] < 10 else " ऑल आउट") + "."
                       for r in inns[-2:])
        scenes.append({"type": "rows", "title": "SCORECARD", "rows": rows, "hl": -1, "say": say})
    if bat:
        scenes.append({"type": "stat", "kicker": bat["batName"].upper(), "big": str(bat["runs"]), "unit": "RUN",
                       "sub": f"{bat.get('balls', 0)} gend • {bat.get('fours', 0)} chauke • {bat.get('sixes', 0)} chhakke",
                       "say": f"भारत के लिए सबसे ज़्यादा रन, {N.person(bat['batName'])}: {bat['runs']} रन, {bat.get('balls', 0)} गेंदों में.",
                       "cap": f"*{bat['runs']}* run", "caption": "stat", "player": bat["batName"]})
    if bowl and bowl.get("wickets", 0) > 0:
        scenes.append({"type": "stat", "kicker": bowl["bowlName"].upper(), "big": f"{bowl['wickets']}/{bowl['runs']}",
                       "unit": "WICKET", "sub": f"{bowl.get('overs', 0)} over",
                       "say": f"गेंदबाज़ी में {N.person(bowl['bowlName'])}: {bowl['wickets']} विकेट, सिर्फ़ {bowl['runs']} रन देकर.",
                       "player": bowl["bowlName"]})
    pom = (h.get("playersOfTheMatch") or [{}])[0].get("name") if kind == "result" else None
    if pom:
        scenes.append({"type": "text", "head": "PLAYER OF THE MATCH", "body": [pom.upper()],
                       "say": f"प्लेयर ऑफ़ द मैच, {N.person(pom)}."})
    elif kind == "stumps" and _hi_status(h.get("status"), (t1, t2)):
        scenes.append({"type": "text", "head": f"DAY {day + 1} KAL", "body": [h.get("status", "")[:40]],
                       "say": _hi_status(h.get("status"), (t1, t2)) + f" कल दिन {day + 1}."})
    elif obat:
        scenes.append({"type": "versus", "left": [_sn(bat["batName"]).upper() if bat else "INDIA", str(bat["runs"]) if bat else "-"],
                       "right": [_sn(obat["batName"]).upper(), str(obat["runs"])], "note": f"{N.short(opp)} top scorer",
                       "say": f"{N.team(opp)} की तरफ़ से {N.person(obat['batName'])} ने {obat['runs']} रन बनाए."})
    opts = [o for o in (_sn(bat["batName"]) if bat else None, _sn(bowl["bowlName"]) if bowl else None) if o]
    scenes.append({"type": "cta", "question": "ASLI HERO KAUN?", "options": opts or ["COMMENT"],
                   "say": "आपके हिसाब से असली हीरो कौन? कमेंट में बताओ.", "cap": "*Comment* karo", "caption": "punchline"})
    players = [p for p in ([bat["batName"]] if bat else []) + ([bowl["bowlName"]] if bowl else []) if p]
    for p in players:
        tags += [p, N.person(p)]
    hashtags = ["#" + re.sub(r"[^A-Za-z0-9]", "", f"{N.short(t1)}vs{N.short(t2)}"), "#" + re.sub(r"\W", "", players[0]) if players else "#Cricket"]
    summary = h.get("status", "") + ". " + ", ".join(f"{r['team']} {r['score']}" for r in inns) + "."
    if bat:
        summary += f" India top scorer: {bat['batName']} {bat['runs']} ({bat.get('balls', 0)})."
    if bowl:
        summary += f" Best bowling: {bowl['bowlName']} {bowl['wickets']}/{bowl['runs']}."
    rid = f"recap-{m['id']}-" + ("result" if kind == "result" else f"d{day}")
    return {"id": rid, "kind": kind, "title": title, "summary": summary, "tags": tags, "hashtags": hashtags,
            "badge": badge, "sources": [card["url"], src2], "players": players,
            "thumb": {"top": pre[:28], "big": hook["big"][:8], "bottom": (f"{_sn(bat['batName'])} {bat['runs']}" if bat else desc)[:22]},
            "scenes": scenes, "photos": [],
            "match": {"id": m["id"], "team1": t1, "team2": t2, "desc": desc, "year": h.get("year") or dt.date.today().year},
            "voice_speed": 1.1}


# ------------------------------------------------------------------ top level
def find_recap(now=None, slack_h=None):
    """First match needing a recap that is double-sourced: returns (spec, match, kind, day) or None."""
    done = jload(C.RECAPS, {})
    for m in active_matches(now, slack_h):
        try:
            card = scorecard(m["id"])
        except Exception as e:
            log("scorecard failed", m["id"], type(e).__name__); continue
        h = card["header"]
        if h and not in_scope(h.get("seriesName", m["series"]), h.get("matchDescription", m["desc"]), h.get("matchFormat", m["format"]),
                              (h.get("team1") or {}).get("id"), (h.get("team2") or {}).get("id"), h.get("matchType", "International")):
            log("out of scope", m["id"]); continue
        kind, day = detect(m, card, done)
        log("match", m["id"], m["desc"], "->", kind, day)
        if not kind:
            continue
        src2 = confirm(m, card, kind, day)
        if not src2:
            continue
        return recap_spec(m, card, kind, day, src2), m, kind, day
    return None


def mark_done(m, kind, day, video_id):
    done = jload(C.RECAPS, {})
    e = done.setdefault(str(m["id"]), {"desc": m["desc"]})
    stamp = {"video_id": video_id, "at": C.now_ist().isoformat(timespec="minutes")}
    if kind == "result":
        e["result"] = stamp
    else:
        e.setdefault("stumps", {})[str(day)] = stamp
    jsave(C.RECAPS, done)


def match_today_or_tomorrow():
    """True if an India match is in progress or starts within ~30h (morning job keeps a recap slot free)."""
    now = dt.datetime.now(dt.timezone.utc)
    for m in fixtures():
        st = dt.datetime.fromtimestamp(m["start"] / 1000, dt.timezone.utc)
        en = dt.datetime.fromtimestamp(max(m["end"], m["start"]) / 1000, dt.timezone.utc)
        if st - dt.timedelta(hours=30) <= now <= en + dt.timedelta(hours=12):
            return True
    return False
