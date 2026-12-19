"""Views feedback loop (owner 19 Dec 2026: "taki views bhi aay").

Reads view counts of every autopilot upload (YouTube Data API videos.list, ~1 quota unit per 50 videos),
and learns which players, formats, title styles and looks (palette/font) do better than the channel average.
Writes autopilot/state/perf.json; factspec.rank() and gfx.pick_look() / factfinder titles read it.
Nothing on YouTube is changed. Score = log(views) adjusted for age; lift = mean(group) - mean(all), shrunk
toward 0 for small groups so one lucky video does not take over.

Run: python -m autopilot.perf
"""
import datetime as dt, json, math, os, re
from . import config as C
from .util import log, jload, jsave

PERF = os.path.join(C.STATE_DIR, "perf.json")
MIN_AGE_H = 36            # a video needs this long before its views count
SHRINK = 3                # lift * n / (n + SHRINK)


def title_style(t):
    t = (t or "").strip()
    if re.match(r"^(Aaj ke din: )?\d", t):
        return "number-first"
    if "?" in t:
        return "question"
    return "name-first"


def _when(s):
    if not s:
        return None
    try:
        return dt.datetime.fromisoformat(s)
    except Exception:
        pass
    m = re.match(r"\w{3} (\d{4}-\d{2}-\d{2}) (\d{1,2}):(\d{2}) (AM|PM)", s)
    if not m:
        return None
    h = int(m.group(2)) % 12 + (12 if m.group(4) == "PM" else 0)
    return dt.datetime.fromisoformat(f"{m.group(1)}T{h:02d}:{m.group(3)}:00+05:30")


def entries():
    from . import factspec as F
    fx = {f["id"]: f for f in F.facts()}
    out = {}
    for u in jload(os.path.join(C.STATE_DIR, "uploads.json"), []):
        if u.get("video_id"):
            out[u["video_id"]] = dict(fact=u.get("id"), slot=u.get("slot", ""), title=u.get("title", ""),
                                      when=u.get("publish_at") or u.get("uploaded_at"), style=u.get("style") or {})
    for d, s in jload(F.MORNING_Q, {}).get("slots", {}).items():
        if s.get("video_id"):
            out.setdefault(s["video_id"], dict(fact=s.get("fact_id"), slot="morning", title=s.get("title", ""),
                                               when=s.get("publish_at") or s.get("uploaded_at"), style={}))
    for vid, e in out.items():
        f = fx.get(e["fact"]) or fx.get(str(e["fact"]).replace("fact-", ""))
        e["players"] = (f or {}).get("players", [])
        e["format"] = (f or {}).get("format", "")
        e["long"] = str(e["slot"]).startswith("long")
        e["auto"] = bool((f or {}).get("auto"))
    return out


def main():
    from .yt import Channel
    es = entries()
    if not es:
        log("perf: no uploads"); return 0
    ch = Channel.open()
    try:                                       # which permissions the upload token has (for the comment feature)
        from .yt import _req
        sc = json.loads(_req("https://oauth2.googleapis.com/tokeninfo?access_token=" + ch.tok)[2]).get("scope", "")
        log("token scopes:", " ".join(x.rsplit("/", 1)[-1] for x in sc.split()))
    except Exception as e:
        log("tokeninfo:", e)
    ids = list(es)
    stats = {}
    for i in range(0, len(ids), 50):
        r = ch.api("videos?part=statistics,snippet&id=" + ",".join(ids[i:i + 50]))
        for it in r.get("items", []):
            st = it.get("statistics", {})
            stats[it["id"]] = dict(views=int(st.get("viewCount", 0)), likes=int(st.get("likeCount", 0)),
                                   comments=int(st.get("commentCount", 0)),
                                   published=it["snippet"].get("publishedAt"))
    now = dt.datetime.now(dt.timezone.utc)
    rows = []
    for vid, e in es.items():
        s = stats.get(vid)
        if not s or not s.get("published"):
            continue
        pub = dt.datetime.fromisoformat(s["published"].replace("Z", "+00:00"))
        age_h = (now - pub).total_seconds() / 3600
        if age_h < MIN_AGE_H:
            continue
        # views grow roughly with log(age) for Shorts: compare at equal age
        score = math.log1p(s["views"]) - 0.35 * math.log(max(age_h, MIN_AGE_H) / MIN_AGE_H)
        rows.append(dict(vid=vid, score=score, views=s["views"], likes=s["likes"], **e))
    if len(rows) < 6:
        log(f"perf: only {len(rows)} videos old enough, skip"); return 0
    out = {"updated": now.isoformat(timespec="minutes"), "videos": len(rows)}
    for kind, sub in (("shorts", [r for r in rows if not r["long"]]), ("long", [r for r in rows if r["long"]])):
        if len(sub) < 4:
            continue
        mean = sum(r["score"] for r in sub) / len(sub)
        groups = {"players": {}, "format": {}, "title_style": {}, "palette": {}, "font": {}}
        for r in sub:
            keys = {"players": r["players"], "format": [r["format"]] if r["format"] else [],
                    "title_style": [title_style(r["title"])],
                    "palette": [r["style"].get("palette")] if r["style"].get("palette") else [],
                    "font": [r["style"].get("font")] if r["style"].get("font") else []}
            for g, ks in keys.items():
                for k in ks:
                    groups[g].setdefault(k, []).append(r["score"])
        res = {"mean_log_views": round(mean, 3), "n": len(sub),
               "median_views": sorted(r["views"] for r in sub)[len(sub) // 2]}
        for g, d in groups.items():
            res[g] = {k: {"n": len(v), "lift": round((sum(v) / len(v) - mean) * len(v) / (len(v) + SHRINK), 3)}
                      for k, v in d.items()}
        top = sorted(sub, key=lambda r: -r["score"])[:5]
        res["top"] = [{"vid": r["vid"], "views": r["views"], "title": r["title"]} for r in top]
        out[kind] = res
    jsave(PERF, out)
    sh = out.get("shorts", {})
    best = sorted(sh.get("players", {}).items(), key=lambda kv: -kv[1]["lift"])[:3]
    log("perf: saved", PERF, "| best players:", best)
    return 0


def lift(group, key, kind="shorts"):
    """Lift for one key (0 when unknown). Used by rank / looks / titles."""
    try:
        return float(jload(PERF, {}).get(kind, {}).get(group, {}).get(key, {}).get("lift", 0.0))
    except Exception:
        return 0.0


if __name__ == "__main__":
    import sys
    sys.exit(main())
