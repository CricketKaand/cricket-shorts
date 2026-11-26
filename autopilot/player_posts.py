"""Photos from India senior men players' OWN verified Instagram / X posts
(owner decision 26 Nov 2026, strike risk accepted).

Rules: only handles in data/player_handles.json, only accounts the platform marks
verified, photos only (no videos), skip any post whose caption credits an agency
(Getty/AFP/PTI/Reuters/AP/ANI...) or looks like a brand ad (#ad, paid partnership,
collab, use code...). Max 3 per video, always cut-out/graded/animated by render.py.
No credit line in the description (owner: "credit mat dena").

Cloud runners are often blocked by Instagram/X or asked to log in. We try each
platform at most twice per run; on failure the platform is parked for 3 days in
state/player_posts.json and the caller falls back to Commons. Never fights a login wall.
"""
import hashlib, json, os, re, time, urllib.request
from . import config as C
from .util import log, jload, jsave

HANDLES = os.path.join(C.ROOT, "data", "player_handles.json")
STATE = os.path.join(C.STATE_DIR, "player_posts.json")
CACHE = os.path.join(C.OUT, "photos")
AGENCY = re.compile(r"getty|\bafp\b|\bpti\b|reuters|associated press|\bap photo|\bani\b|ians|sportzpics|"
                    r"bcci/|icc/|photo ?credit|📸 ?@|pc: ?@|pic: ?@", re.I)
AD = re.compile(r"#ad\b|#sponsored|#collab|paid partnership|brand ambassador|use (my )?code|link in bio|"
                r"available now|shop now|#partner|in association with|powered by|#gifted", re.I)
UA = "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/124.0 Safari/537.36"
PARK_S = 3 * 86400


def _get(url, headers=None, timeout=20):
    r = urllib.request.Request(url, headers={"User-Agent": UA, **(headers or {})})
    with urllib.request.urlopen(r, timeout=timeout) as resp:
        return resp.read()


def _parked(st, plat):
    return time.time() < st.get(plat, {}).get("parked_until", 0)


def _park(st, plat, why):
    st[plat] = {"parked_until": time.time() + PARK_S, "why": why[:120], "at": C.now_ist().isoformat(timespec="minutes")}
    jsave(STATE, st); log(f"player_posts: {plat} parked 3 days ({why[:80]})")


def _ig_posts(handle):
    d = json.loads(_get(f"https://i.instagram.com/api/v1/users/web_profile_info/?username={handle}",
                        {"x-ig-app-id": "936619743392459", "Accept": "application/json"}))
    u = d["data"]["user"]
    if not u.get("is_verified"):
        raise ValueError("not verified")
    out = []
    for e in u.get("edge_owner_to_timeline_media", {}).get("edges", []):
        n = e["node"]
        if n.get("is_video") or n.get("__typename") == "GraphVideo":
            continue
        cap = " ".join(x["node"].get("text", "") for x in n.get("edge_media_to_caption", {}).get("edges", []))
        if n.get("is_paid_partnership"):
            continue
        out.append({"url": n.get("display_url"), "caption": cap, "post": f"https://www.instagram.com/p/{n.get('shortcode')}/",
                    "w": n.get("dimensions", {}).get("width", 0), "h": n.get("dimensions", {}).get("height", 0)})
    return out


def _x_posts(handle):
    page = _get(f"https://syndication.twitter.com/srv/timeline-profile/screen-name/{handle}").decode("utf-8", "replace")
    m = re.search(r'<script id="__NEXT_DATA__" type="application/json">(.*?)</script>', page, re.S)
    if not m:
        raise ValueError("no timeline data")
    d = json.loads(m.group(1))
    out = []
    for ent in d.get("props", {}).get("pageProps", {}).get("timeline", {}).get("entries", []):
        t = ent.get("content", {}).get("tweet") or {}
        user = t.get("user", {})
        if user.get("screen_name", "").lower() != handle.lower():
            continue                                   # retweet of someone else
        if not (user.get("verified") or user.get("is_blue_verified")):
            continue
        for med in t.get("extended_entities", {}).get("media", []) or t.get("entities", {}).get("media", []):
            if med.get("type") != "photo":
                continue
            sz = med.get("original_info", {})
            out.append({"url": med["media_url_https"] + "?name=large", "caption": t.get("full_text", t.get("text", "")),
                        "post": f"https://x.com/{handle}/status/{t.get('id_str')}", "w": sz.get("width", 0), "h": sz.get("height", 0)})
    return out


def photos_for(players, n=2):
    """Up to n photo dicts for these player names. Never raises."""
    handles = jload(HANDLES, {})
    st = jload(STATE, {})
    out = []
    for name in players:
        h = handles.get(name) or {}
        for plat, fn in (("instagram", _ig_posts), ("x", _x_posts)):
            if len(out) >= n or not h.get(plat) or _parked(st, plat):
                continue
            posts, err = None, None
            for attempt in range(2):                       # never more than twice
                try:
                    posts = fn(h[plat]); break
                except Exception as e:
                    err = f"{type(e).__name__}: {e}"; time.sleep(2)
            if posts is None:
                _park(st, plat, err or "failed"); continue
            for p in posts:
                if len(out) >= n:
                    break
                if AGENCY.search(p["caption"] or "") or AD.search(p["caption"] or ""):
                    continue
                if p["w"] and p["w"] < 700:
                    continue
                try:
                    os.makedirs(CACHE, exist_ok=True)
                    path = os.path.join(CACHE, "pp_" + hashlib.md5(p["url"].encode()).hexdigest()[:12] + ".jpg")
                    if not os.path.exists(path):
                        with open(path, "wb") as f:
                            f.write(_get(p["url"], timeout=40))
                    from PIL import Image
                    im = Image.open(path).convert("RGB"); w, hh = im.size
                    if w < 700:
                        continue
                    im.save(path, quality=92)
                    out.append({"title": p["post"], "license": "player post", "author": "@" + h[plat], "page": p["post"],
                                "url": p["url"], "w": w, "h": hh, "path": path, "source": "player_posts", "player": name})
                except Exception as e:
                    log("player photo download failed", type(e).__name__)
            if posts is not None:
                break                                      # one platform per player is enough
    return out
