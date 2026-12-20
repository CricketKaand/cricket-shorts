"""Player cut-out library (owner 19 Dec 2026: "khiladi ka cutout photos bhi use kiya karo").

Only Wikimedia Commons photos with a free licence (photos.licence_ok: CC BY / CC BY-SA / CC0 / PD), never
agency, broadcast or news-site photos (channel has a copyright strike till 2027-02-15). The background is
removed once with rembg (u2net_human_seg) and the PNG is kept in data/cutouts/ with author + licence, so
renders need no rembg and no network. Every video that shows a cut-out credits it in the description.

Build / top up the library:  python -m autopilot.cutouts build [--max 25]
Kill switch: config CUTOUTS = False  (or env AP_CUTOUTS=off).
"""
import json, os, re, sys
from . import config as C
from .util import log, jload, jsave

DIR = os.path.join(C.ROOT, "data", "cutouts")
INDEX = os.path.join(DIR, "index.json")


def enabled():
    return getattr(C, "CUTOUTS", True) and os.environ.get("AP_CUTOUTS", "").lower() != "off"


def slug(name):
    return re.sub(r"[^a-z0-9]+", "-", name.lower()).strip("-")


HIST = os.path.join(C.STATE_DIR, "cutout_history.json")      # file -> last IST date used (photo rotation)
MAX_VARIANTS = 5                                               # owner 20 Dec 2026: "ek hi photo bar bar mat use karna"


def variants(e):
    """All cut-outs of one index entry: the first one (old schema) + e['more']."""
    out = []
    if e.get("status") == "ok" and e.get("file"):
        out.append({k: e.get(k) for k in ("file", "author", "license", "page", "title")})
    out += [v for v in e.get("more", []) if v.get("file")]
    return [v for v in out if os.path.exists(os.path.join(DIR, v["file"]))]


def get(player, mark=False):
    """{path, credit} for a player's least recently used cut-out, else None. mark=True records the use."""
    if not enabled() or not player:
        return None
    vs = variants(jload(INDEX, {}).get(player) or {})
    if not vs:
        return None
    hist = jload(HIST, {})
    v = min(vs, key=lambda x: (hist.get(x["file"], ""), vs.index(x)))      # never used first, then oldest
    if mark:
        hist[v["file"]] = C.now_ist().isoformat(timespec="minutes"); jsave(HIST, hist)
    return {"path": os.path.join(DIR, v["file"]), "file": v["file"],
            "credit": f"Photo (cut-out): {v['author']} / {v['license']} via Wikimedia Commons ({v['page']})"}


def for_spec(spec):
    """Cut-out for a Short's main player (facts with exactly one India player listed first)."""
    pl = spec.get("players") or []
    if not pl:
        return None
    if "_cutout" not in spec:                 # one pick per video (render + thumb + credit agree), rotation recorded
        spec["_cutout"] = get(pl[0], mark=os.environ.get("AP_DRY_RUN") != "1")
    return spec["_cutout"]


def credit_lines(spec):
    c = for_spec(spec)
    return [c["credit"]] if c else []


def _players():
    from . import factspec as F
    seen = []
    for f in F.facts():
        for p in f.get("players", [])[:1]:
            if p not in seen:
                seen.append(p)
    try:
        from . import names
        for p in names.PEOPLE:
            if p not in seen and any(ch.isascii() for ch in p):
                seen.append(p)
    except Exception:
        pass
    return seen


def _candidates(p, limit=MAX_VARIANTS + 3):
    """Free-licence Commons photos of one player from several searches (title must name the player)."""
    from . import photos as P
    import re as _re
    sur = p.split()[-1].lower(); first = p.split()[0].lower()
    seen, out = set(), []
    for q in (f"{p} cricket", p, f"{p} batting", f"{p} bowling", f"{p} India", f"{sur} cricketer"):
        try:
            d = P._api({"action": "query", "list": "search", "srsearch": f"{q} filetype:bitmap", "srnamespace": 6, "srlimit": 20})
        except Exception as e:
            log("commons search failed:", type(e).__name__); continue
        for hit in d.get("query", {}).get("search", []):
            t = hit["title"]; tl = t.lower()
            if t in seen or sur not in tl or not (first in tl or "cricket" in tl):
                continue
            seen.add(t)
            if _re.search(r"logo|signature|autograph|map|flag|crest|\.svg|statue|poster|stamp|jersey|kit|museum|wax|\bwith\b|consulate|president|award|trophy", tl):
                continue
            ph = P.fetch(t)
            if ph and ph.get("w", 0) >= 500 and ph.get("h", 0) >= 0.55 * ph.get("w", 1):
                out.append(ph)
            if len(out) >= limit:
                return out
    return out


def _make(ph, fn):
    from . import photos as P
    cut = P.cutout(ph)
    if cut is None:
        return None
    bb = cut.split()[3].getbbox()
    if bb:
        cut = cut.crop(bb)
    if cut.height < 420:
        return None
    cut.thumbnail((900, 1150))
    cut.save(os.path.join(DIR, fn), optimize=True)
    return {"file": fn, "author": ph.get("author", "?"), "license": ph.get("license", "?"),
            "page": ph.get("page", ""), "title": ph.get("title", "")}


def build(max_new=25):
    """Top up every player to MAX_VARIANTS different cut-outs (players with none are retried weekly)."""
    import datetime as _dt
    os.makedirs(DIR, exist_ok=True)
    idx = jload(INDEX, {})
    done = 0
    today = _dt.date.today().isoformat()
    for p in _players():
        if done >= max_new:
            break
        e = idx.get(p) or {}
        have = variants(e)
        if len(have) >= MAX_VARIANTS:
            continue
        if e.get("checked") and (_dt.date.fromisoformat(today) - _dt.date.fromisoformat(e["checked"])).days < 7:
            continue
        done += 1
        used_titles = {v.get("title") for v in have}
        for ph in _candidates(p):
            if len(have) >= MAX_VARIANTS:
                break
            if ph.get("title") in used_titles:
                continue
            v = _make(ph, f"{slug(p)}-{len(have) + 1}.png" if have else slug(p) + ".png")
            if not v:
                continue
            used_titles.add(v["title"]); have.append(v)
            log("cutout ok:", p, len(have), v["license"])
        if have:
            e = dict(have[0], status="ok", more=have[1:])
        else:
            e = {"status": "none"}
        e["checked"] = today
        idx[p] = e
        jsave(INDEX, idx)
    ok = sum(1 for v in idx.values() if v.get("status") == "ok")
    nv = sum(len(variants(v)) for v in idx.values())
    log(f"cutouts: {ok} players ready, {nv} cut-outs total, {len(idx)} checked")
    return ok


if __name__ == "__main__":
    a = sys.argv[1:]
    if a and a[0] == "build":
        n = int(a[a.index("--max") + 1]) if "--max" in a else 25
        build(n)
