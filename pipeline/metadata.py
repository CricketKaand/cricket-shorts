"""Title / description / tags / hashtags / pinned comment for each Short.

Goals: specific (player, number, teams, event), curiosity in the first 40 characters, Hinglish like a real
cricket page, and never the same wording twice in a row. Nothing in the copy may sound machine-made:
no "AI", "auto", "generated", no boilerplate signature, no robotic symbol patterns.
"""
import random, re

TEAM = {"india": "IND", "ind": "IND", "pakistan": "PAK", "pak": "PAK", "australia": "AUS", "aus": "AUS",
        "england": "ENG", "eng": "ENG", "south africa": "SA", "sa": "SA", "new zealand": "NZ", "nz": "NZ",
        "sri lanka": "SL", "sl": "SL", "bangladesh": "BAN", "ban": "BAN", "afghanistan": "AFG", "afg": "AFG",
        "west indies": "WI", "wi": "WI", "zimbabwe": "ZIM", "zim": "ZIM", "ireland": "IRE", "ire": "IRE",
        "uae": "UAE", "nepal": "NEP", "netherlands": "NED", "scotland": "SCO", "usa": "USA",
        "england lions": "ENG Lions", "west indies a": "WI A", "india a": "IND A"}
EVENT_WORDS = r"(world cup|asia cup|champions trophy|ipl|bbl|psl|sa20|ilt20|cpl|wpl|t20i|odi|test|one day|" \
              r"sheffield shield|ranji|u19|trophy|series|league|final|semi-final)"
LANGS = r"\b(hindi|english|kannada|tamil|telugu|bengali|marathi|malayalam)\b"
NOISE = r"(highlights?|full match|sony sports( network)?|sonyliv|jiohotstar|star sports|cricket\.com\.au|" \
        r"dp world|presented by|powered by|#\w+)"


def parse_source_title(t):
    """'Lakshya's Match-Winning 93 | IND vs AFG | Hindi | Highlights | DP World Men's U19 Asia Cup 2026'
    -> player, score, teams, event. Every field optional."""
    out = {}
    if not t: return out
    t = re.sub(r"\\u0026|&amp;", "&", t)
    parts = [p.strip() for p in t.split("|")]
    parts = [p for p in parts if p and not re.fullmatch(LANGS + r"|" + NOISE, p, re.I)]
    blob = " | ".join(parts)
    vs = re.search(r"\b([A-Z][A-Za-z .\-]{1,22}?)\s+(?:vs?\.?|v)\s+([A-Z][A-Za-z .\-]{1,22}?)(?=\s*(?:\||,|\s-|\d|$))", blob)
    if vs:
        a, b = (TEAM.get(x.strip().lower(), x.strip()) for x in vs.groups())
        out["teams"] = [a, b]; out["vs"] = f"{a} vs {b}"
    ev = next((re.sub(NOISE, "", p, flags=re.I).strip(" -") for p in parts if re.search(EVENT_WORDS, p, re.I)
               and not (vs and vs.group(0) in p) and not re.search(r"['’]s\b|!|\*|\(\d", re.sub(r"(Men|Women)['’]s", "", p))), "")
    if ev:
        ev = re.sub(r"[:|\-–]?\s*(Match\s+)?Highlights?\b", "", ev, flags=re.I)
        ev = re.sub(r"[:\-–]?\s*Match\s*$", "", ev.strip(), flags=re.I)
        ev = re.sub(r"\s{2,}", " ", re.sub(r"(Men|Women)[’']?s\s+", "", ev)).strip(" ,:|-")
        if len(ev) > 40: ev = ev[:40].rsplit(" ", 1)[0].rstrip(" ,:|-")
        out["event"] = ev
    head = parts[0] if parts else ""
    sc = re.search(r"\b(\d{2,3})(?!\d)\*?(?!\s*(?:fours|sixes|six|wickets|balls|overs|runs off|m\b|metres|meter))"
                   r"(?:\s*(?:off|\()\s*(\d{1,3}))?", head, re.I)
    if sc: out["score"] = sc.group(1) + (f" ({sc.group(2)})" if sc.group(2) else "")
    multi = re.search(r"&|\band\b|\\u0026|,", head) or re.search(r"\b(centuries|fifties|wickets for)\b", head, re.I)
    name = []
    for w in re.findall(r"[A-Za-z][A-Za-z'’.-]*", head)[:4]:
        base = re.sub(r"['’]s$", "", w)
        if base.lower() in STOP or not re.fullmatch(r"[A-Z][a-z]+(?:[A-Z][a-z]+)?", base): break
        name.append(base)
        if w != base: break                       # "Lakshya's" ends the name
    while name and name[0].lower() in ADJ: name.pop(0)
    if not name and not multi:      # "Maiden ODI Fifer! Vaishnavi Sharma's brilliant 5/39" -> possessive name
        pm = re.search(r"(?<![-\w])((?:[A-Z][a-z]+ ){0,2}[A-Z][a-z]+)['’]s\b", blob)
        if pm: name = [w for w in pm.group(1).split() if w.lower() not in ADJ and w.lower() not in STOP]
    if name and not multi and len(name) <= 3:
        out["player"] = " ".join(name)
    return out


ADJ = set("""maiden dependable powerhouse brilliant destructive magnificent record fiery sensational superb dominant
clinical explosive majestic special stunning classy fearless solid gritty""".split())


STOP = set("""a an the on in at of to for vs v and with against after before from by into over his her their
slams smashes smashed hits hit scores scored takes took grabs bags claims picks breaks smash slam blasts blitz destroys
match winning match-winning brilliant stunning classy huge massive monster big incredible unbelievable crazy epic best top
skipper captain opener openers keeper bowler batter batters batsman fielder umpire who what when why how this that these
those so close almost nearly just only full first last final day innings century centuries hundred fifty wickets wicket
six sixes four fours catch catches run runs over overs ball balls india pakistan australia england watch see
asian cricket council sony star sports willow throwback full match highlights super""".split())

TITLES = {   # honest, simple Hinglish (user rule 2026-11-16): say what happened, never more
    "six": ["{p} ka shandaar six | {v}", "{p} ka bada six 🏏", "{p} ne lagaya six | {v}", "Shandaar six | {v}", "Kya six hai | {v}"],
    "four": ["{p} ka khoobsurat chauka", "{p} ki badhiya timing | {v}", "Shandaar chauka | {v}"],
    "wicket": ["Zaroori wicket | {v}", "Badhiya ball, wicket mila | {v}", "{p} ka wicket wala pal | {v}", "Wicket! | {v}"],
    "catch": ["Shandaar catch | {v}", "Badhiya catch pakda | {v}", "{p} ka shandaar catch"],
    "milestone": ["{p} ke {s} | {v}", "{p} ki {s} wali pari | {v}", "{p} ne banaye {s}"],
    "finish": ["Match ka aakhri pal | {v}", "Jeet wala pal | {v}"],
    "funny": ["Maidan ka mazedaar pal | {v}"],
    "shot": ["{p} ka shandaar shot", "{p} ki class | {v}", "Shandaar shot | {v}"],
}
HOOK_LINES = {
    "six": ["Pura shot dekho", "Timing aur power dono"], "four": ["Timing dekhne layak hai"],
    "wicket": ["Ball pe nazar rakho"], "catch": ["Fielding dekhne layak hai"], "milestone": ["Pari ka khaas pal"],
    "finish": ["Match ka aakhri hissa"], "funny": ["Maidan ka ek halka pal"], "shot": ["Shot dekhne layak hai"],
}
QUESTIONS = ["1 se 10 me kitne number doge? 👇", "Isse better kabhi dekha hai? 👇", "Ye tumhara favourite player hai? 👇",
             "Is match ka best moment kaunsa tha? 👇", "Kiska video next chahiye? 👇", "Sach batao, pehli baar me samjhe? 👇"]
FOLLOW = ["Roz ke best cricket moments ke liye follow karo 🏏", "Aise hi moments ke liye channel follow kar lo 🔥",
          "Har match ke top moments yahin milenge 🏏", "Cricket ke deewane ho toh follow kar lo ❤️", ""]
BASE = {"six": ["six", "sixes", "big six"], "four": ["boundary", "cover drive"], "wicket": ["wicket", "bowled", "clean bowled"],
        "catch": ["catch", "best catch", "flying catch"], "milestone": ["century", "best innings", "record"],
        "finish": ["last over", "thriller", "last ball finish"], "funny": ["funny cricket", "cricket comedy"],
        "shot": ["batting", "best shots"]}
HT = {"six": "#six", "four": "#boundary", "wicket": "#wicket", "catch": "#catch", "milestone": "#century",
      "finish": "#lastover", "funny": "#funnycricket", "shot": "#batting"}
BANNED = re.compile(r"\b(ai|a\.i\.|artificial|generated|automat\w*|bot|algorithm|template|subscribe now)\b", re.I)


def tagify(s):
    s = re.sub(r"[^A-Za-z0-9]", "", s or "")
    return "#" + s if s and not s.isdigit() else ""


def _clean(s):
    s = BANNED.sub("", s)
    s = s.replace("—", "-").replace("–", "-")
    s = re.sub(r"\s*\|\s*(\||$)", r"\1", s)        # drop empty "| " fragments
    s = re.sub(r"\s{2,}", " ", s).strip(" |-")
    return s


def make(moment, trends=None, rnd=None):
    rnd = rnd or random.Random()
    ctx = dict(parse_source_title(moment.get("title_hint", "")))
    for k in ("player", "score"):
        if moment.get(k): ctx[k] = moment[k]
    if moment.get("teams"): ctx["teams"] = moment["teams"]; ctx.setdefault("vs", " vs ".join(moment["teams"][:2]))
    typ = moment.get("type", "shot")
    if typ == "milestone" and not ctx.get("score"): typ = "shot"
    p = ctx.get("player") or ""
    v = ctx.get("vs") or (moment.get("match") or "").strip()
    pool = [t for t in TITLES.get(typ, TITLES["shot"]) if (p or "{p}" not in t) and (v or "{v}" not in t)]
    pool = pool or ["Match ka ek khaas pal 🏏", "Ye pal dekho 🏏"]
    title = _clean(rnd.choice(pool).format(p=p, v=v, s=ctx.get("score", "")))
    if ctx.get("event") and len(title) + len(ctx["event"]) < 70 and rnd.random() < 0.5:
        title = f"{title} | {ctx['event']}"
    title = title[:90]

    # hashtags: 3-5, specific first
    tags = ["#cricket", "#shorts"]                 # first 3 show above the title on YouTube
    if p: tags.append(tagify(p))
    if ctx.get("teams"): tags.append(tagify("vs".join(ctx["teams"][:2]).replace(" ", "")) if len(ctx["teams"]) > 1 else "")
    if ctx.get("event"): tags.append(tagify(re.sub(r"\d{4}(-\d{2,4})?|U\d\d", "", ctx["event"])))
    tags.append(HT.get(typ, "#cricket"))
    hay = " ".join([p, v, ctx.get("event", ""), moment.get("match", "")]).lower()
    for t in (trends or [])[:10]:      # a trend tag only when it really belongs to this clip
        tg = tagify(t)
        if tg and t.lower() in hay and tg.lower() not in [x.lower() for x in tags]: tags.append(tg); break
    tags = [t for t in dict.fromkeys(tags) if t and len(t) > 2][:5]

    # YouTube keywords (<= 450 chars): specific -> broad, Hinglish + English search phrases
    kw = []
    if p: kw += [p, f"{p} {BASE.get(typ, ['batting'])[0]}", f"{p} batting" if typ not in ("wicket", "catch") else f"{p} cricket"]
    if v: kw += [v, f"{v} highlights", f"{v} {ctx.get('event', '')}".strip()]
    if ctx.get("event"): kw += [ctx["event"], f"{ctx['event']} highlights"]
    if "IND" in (ctx.get("teams") or []): kw += ["team india", "indian cricket"]
    kw += BASE.get(typ, []) + ["cricket shorts", "cricket highlights", "cricket video", "cricket reels",
                               "cricket status", "cricket shorts hindi", "cricket hindi", "cricket kaand"]
    kw = [k.strip() for k in dict.fromkeys(kw) if k and k.strip()]
    out, n = [], 0
    for k in kw:
        if n + len(k) + 1 > 450: break
        out.append(k); n += len(k) + 1

    hook = rnd.choice(HOOK_LINES.get(typ, HOOK_LINES["shot"]))
    q = rnd.choice(QUESTIONS)
    if moment.get("evergreen"):            # older match: frame it as a throwback, never as today's news
        hook = rnd.choice(["Ye moment aaj bhi goosebumps deta hai", "Purani yaadein taaza ho gayi", "Ye match bhool sakte ho kya?"])
        q = rnd.choice(["Ye match yaad hai? 👇", "Tab kahan the tum? 👇", "Isse better moment batao 👇"])
        if rnd.random() < 0.5 and len(title) < 70: title = rnd.choice(["Yaad hai? ", "Throwback: "]) + title
    context = " · ".join(x for x in [v, ctx.get("event", "")] if x)
    who = f"{p}{' - ' + ctx['score'] if ctx.get('score') and typ == 'milestone' else ''}"
    lines = [f"{hook} {('| ' + who) if who else ''}".strip(), context, "", q, rnd.choice(FOLLOW), "", " ".join(tags)]
    desc = "\n".join(_clean(x) if x else "" for x in lines)
    desc = re.sub(r"\n{3,}", "\n\n", desc).strip()
    caption = f"{title}\n\n{hook}. {q}\n\n{' '.join(tags)}"
    return dict(title=title, description=desc, tags=out, hashtags=tags, comment=q, caption=caption,
                ctx=ctx)


# ---------------------------------------------------------------- on-video text (original analysis layer)
# Words that make copy read machine-written. Never on screen, never in titles.
AI_WORDS = re.compile(r"\b(unleash\w*|delv\w*|testament|elevat\w*|showcas\w*|embark\w*|journey|tapestry|realm|"
                      r"seamless\w*|game[- ]?changer|mind[- ]?blowing|breathtaking|insane|ultimate|epic)\b", re.I)
TYPE_HI = {"six": "SIX", "four": "FOUR", "wicket": "WICKET", "catch": "CATCH", "milestone": "MILESTONE",
           "finish": "FINISH", "funny": "FUNNY MOMENT", "shot": "SHOT"}
WHAT = {   # "kya hua": what you are looking at, never a claim we cannot see
    "six": ["Ek swing, aur ball seedha crowd me", "Bowler ka plan, batter ka jawab", "Timing itni clean ki power ki zaroorat nahi"],
    "four": ["Gap dhoondha, fielder dekhta reh gaya", "Timing se nikla, power se nahi", "Field set thi, phir bhi boundary"],
    "wicket": ["Bowler ka plan kaam kar gaya", "Batter ke paas is ball ka jawab nahi tha", "Ek ball, aur batter wapas pavilion"],
    "catch": ["Mauka aadha second ka tha, pakad liya", "Haath se nikalti, par nahi nikli", "Fielding se bhi match jeete jaate hain"],
    "milestone": ["Pressure me bhi run aate rahe", "Har over me scoreboard chalta raha", "Patience aur shots, dono ek saath"],
    "finish": ["Aakhri overs, sab kuch daav pe", "Dhadkan tez, match aakhri tak", "Yahi over decide karta hai sab"],
    "funny": ["Cricket me kuch bhi ho sakta hai", "Ye scene script me nahi tha", "Players bhi hans pade honge"],
    "shot": ["Ye shot practice se aata hai", "Class dikhti hai, sikhayi nahi jaati", "Footwork dekho, sab wahi se"],
}
WHY = {    # fallback "kyun khaas" when the title gives nothing specific
    "six": "Aise shot se momentum palat jaata hai", "four": "Boundary se pressure bowler pe shift",
    "wicket": "Wicket se match ka mood badalta hai", "catch": "Ek catch, aur ek bada batter bahar",
    "milestone": "Aisi innings team ko jeet ki taraf le jaati hai", "finish": "Close finish hi cricket ki jaan hai",
    "funny": "Cricket sirf runs aur wickets nahi hai", "shot": "Aise shots baar baar dekhne layak hote hain",
}
WHY_KW = [   # (title pattern, line) - only things the official title itself says
    (r"match[- ]winning|seals? the deal|wins? it|won it|clinch", "Isi pe match ka faisla hua"),
    (r"maiden (odi |t20i |test |international )?(fifer|five)", "Career ka pehla 5 wicket haul"),
    (r"maiden (odi |t20i |test |international )?(hundred|century|ton)", "Career ki pehli century"),
    (r"maiden", "Career me pehli baar"),
    (r"fifer|five[- ]?for|5/\d", "5 wicket haul, bowler ka din"),
    (r"hat[- ]?trick", "Hat-trick ka mauka bana"),
    (r"\brecord\b", "Record book me naam likh gaya"),
    (r"hundred|century|\bton\b", "Century wali innings ka hissa"),
    (r"fifty|half[- ]century", "Fifty wali innings ka hissa"),
    (r"semi[- ]?final", "Semi-final ka pressure, phir bhi ye"),
    (r"\bfinal\b", "Final ka pressure, phir bhi ye"),
    (r"last over|final over|super over", "Aakhri over ka pressure"),
    (r"partnership|stand\b", "Partnership ne match sambhala"),
    (r"debut", "Debut match me ye kaam"),
]


def _ov(s):
    s = AI_WORDS.sub("", BANNED.sub("", s or ""))
    s = re.sub(r"[^\x00-\x7F]+", "", s)          # on-video fonts have no emoji
    return re.sub(r"\s{2,}", " ", s).strip(" ,.-|")


def overlay(moment, rnd=None):
    """Hinglish text for the intro card, the two analysis panels, the stats card and the outro.
    Built only from the official title + moment data; facts are never invented."""
    rnd = rnd or random.Random()
    hint = re.sub(r"\\u0026|&amp;", "&", moment.get("title_hint") or "")
    ctx = parse_source_title(hint)
    for k in ("player", "score"):
        if moment.get(k): ctx[k] = moment[k]
    if moment.get("teams"): ctx["teams"] = moment["teams"]; ctx.setdefault("vs", " vs ".join(moment["teams"][:2]))
    typ = moment.get("type", "shot")
    p = (ctx.get("player") or "").strip()
    v = (ctx.get("vs") or moment.get("match") or "").strip()
    ev = ctx.get("event", "")
    if not ev and ctx.get("vs"):                  # "IND vs WI 2026, 5th T20I: Match Highlights" -> "5th T20I 2026"
        m = re.search(re.escape(ctx["vs"].split(" vs ")[-1]) + r"\s*(.*)$", hint)
        rest = m.group(1) if m else ""
        rest = re.sub(r"[:|\-]?\s*(match\s+)?highlights?.*$", "", rest, flags=re.I).strip(" ,:|-")
        yr = re.search(r"\b(20\d\d)\b", rest)
        rest = re.sub(r"\b20\d\d\b", "", rest).strip(" ,:|-")
        ev = (rest + (" " + yr.group(1) if yr else "")).strip()[:32]
    if ev and v and ev.lower() in v.lower(): ev = ""
    runs = balls = sr = None
    sm = re.search(r"\b(\d{2,3})(\*?)\s*\(\s*(\d{1,3})\s*\)", hint) or re.search(r"\b(\d{2,3})(\*?)\s*off\s*(\d{1,3})", hint, re.I)
    if sm:
        runs, star, balls = int(sm.group(1)), sm.group(2), int(sm.group(3))
        if 0 < balls <= 400 and runs <= 400: sr = round(runs * 100 / balls)
        score = f"{runs}{star} ({balls})"
    else:
        star = "*" if re.search(r"\b\d{2,3}\*", hint) else ""
        score = (ctx.get("score") or "").split(" (")[0]
        score = f"{score}{star}" if score else ""
    fm = re.search(r"(?<![\d/])(\d{1,2})/(\d{1,3})(?![\d/])", hint)
    figs = f"{fm.group(1)}/{fm.group(2)}" if fm and int(fm.group(1)) <= 10 else ""
    if figs: score = ""                            # a bowling title's numbers are figures, not a score

    P = p.upper()
    if P and score: main = f"{P}  {score}"
    elif P and figs: main = f"{P}  {figs}"
    elif P: main = P
    elif v: main = v.upper()
    else: main = ""
    from .templates import HOOKS
    hook = _ov(rnd.choice(HOOKS.get(typ, HOOKS["shot"]))).upper()
    kicker = " | ".join(x for x in [v.upper(), ev.upper()] if x) if main != v.upper() else ev.upper()

    what_fact = bool((sr and balls) or figs)
    if sr and balls: what = f"{balls} ball me {runs} run, strike rate {sr}"
    elif figs: what = f"{fm.group(1)} wicket, sirf {fm.group(2)} run dekar"
    else: what = rnd.choice(WHAT.get(typ, WHAT["shot"]))
    if moment.get("evergreen"): why = rnd.choice(["Ye moment aaj bhi yaad hai", "Purana match, par moment yaad rehta hai"])
    else: why = next((ln for rx, ln in WHY_KW if re.search(rx, hint, re.I)), WHY.get(typ, WHY["shot"]))
    why_fact = bool(not moment.get("evergreen") and any(re.search(rx, hint, re.I) for rx, _ in WHY_KW))
    if why == WHY.get(typ) and sr and sr >= 150: why = "Itni tez batting se match ka rukh badalta hai"

    part = re.search(r"partnership|\bstand\b", hint, re.I)
    rows = [("MATCH", v.upper()), ("EVENT", ev.upper()), ("PLAYER", P), ("PARTNERSHIP" if part else "SCORE", score), ("FIGURES", figs),
            ("STRIKE RATE", str(sr) if sr else "")]
    rows = [(a, _ov(b)) for a, b in rows if b][:4]
    if len(rows) < 3: rows.append(("MOMENT", TYPE_HI.get(typ, "MOMENT")))
    q = _ov(rnd.choice(["1 se 10 me kitne number?", "Isse better dekha hai?", "Kiska video next chahiye?",
                        "Is match ka best moment kaunsa?", "Comment me batao"]))
    nfacts = sum(1 for a, _ in rows if a in ("SCORE", "PARTNERSHIP", "FIGURES", "STRIKE RATE")) + (1 if why_fact else 0)
    return dict(kicker=_ov(kicker), main=_ov(main), hook=hook, what=_ov(what), why=_ov(why), rows=rows,
                what_fact=what_fact, why_fact=why_fact, nfacts=nfacts,
                question=q, brand="CRICKET KAAND", handle="@CricKaand")


if __name__ == "__main__":
    r = random.Random(3)
    for t, typ in [("Lakshya's Match-Winning 93 | IND vs AFG | Hindi | Highlights | DP World Men’s U19 Asia Cup 2026", "milestone"),
                   ("McKinney Smashes 145 Off 65 \\u0026 Carty Hits 75 | Highlights | West Indies A v England Lions 2nd One Day", "six"),
                   ("Richardson SO CLOSE to a hat-trick after huge appeal | Sheffield Shield 2026-27", "wicket"),
                   ("", "catch")]:
        m = make({"type": typ, "title_hint": t}, ["Asia Cup"], r)
        print(m["ctx"]); print("TITLE:", m["title"]); print(m["description"]); print("TAGS:", m["tags"]); print("---")
