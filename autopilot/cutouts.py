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


def get(player):
    """{path, credit} for a player whose cut-out exists, else None."""
    if not enabled() or not player:
        return None
    e = jload(INDEX, {}).get(player)
    if not e or e.get("status") != "ok":
        return None
    path = os.path.join(DIR, e["file"])
    if not os.path.exists(path):
        return None
    return {"path": path, "credit": f"Photo (cut-out): {e['author']} / {e['license']} via Wikimedia Commons ({e['page']})"}


def for_spec(spec):
    """Cut-out for a Short's main player (facts with exactly one India player listed first)."""
    pl = spec.get("players") or []
    return get(pl[0]) if pl else None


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


def build(max_new=25):
    from . import photos as P
    from PIL import Image
    os.makedirs(DIR, exist_ok=True)
    idx = jload(INDEX, {})
    done = 0
    for p in _players():
        if done >= max_new:
            break
        if p in idx and idx[p].get("status") in ("ok", "none"):
            continue
        sur = p.split()[-1]
        ph = P.search(f"{p} cricket", need_words=[sur.lower()]) or P.search(p, need_words=[sur.lower()])
        done += 1
        if not ph:
            idx[p] = {"status": "none"}; log("no free photo:", p); continue
        cut = P.cutout(ph)
        if cut is None:
            idx[p] = {"status": "none", "page": ph.get("page")}; log("cutout failed:", p); continue
        bb = cut.split()[3].getbbox()
        if bb:
            cut = cut.crop(bb)
        if cut.height < 420:
            idx[p] = {"status": "none", "page": ph.get("page")}; log("cutout too small:", p); continue
        cut.thumbnail((900, 1150))
        fn = slug(p) + ".png"
        cut.save(os.path.join(DIR, fn), optimize=True)
        idx[p] = {"status": "ok", "file": fn, "author": ph.get("author", "?"), "license": ph.get("license", "?"),
                  "page": ph.get("page", ""), "title": ph.get("title", "")}
        log("cutout ok:", p, ph.get("license"))
    jsave(INDEX, idx)
    ok = sum(1 for v in idx.values() if v.get("status") == "ok")
    log(f"cutouts: {ok} players ready, {len(idx)} checked")
    return ok


if __name__ == "__main__":
    a = sys.argv[1:]
    if a and a[0] == "build":
        n = int(a[a.index("--max") + 1]) if "--max" in a else 25
        build(n)
