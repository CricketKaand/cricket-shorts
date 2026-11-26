"""Freely licensed photos from Wikimedia Commons ONLY (CC0 / PD / CC BY / CC BY-SA).

Never: Getty, BCCI, ICC, news sites, Google Images, screenshots, broadcast frames,
AI images of real players. Each photo carries author + licence for the description credit.

fetch(file_title)  -> verified photo dict (re-checks licence live) or None
search(query)      -> best free photo for a player/venue name, or None
cutout(photo)      -> RGBA subject cut-out via rembg (optional dependency), or None
"""
import hashlib, html, json, os, re, urllib.parse, urllib.request
from . import config as C
from .util import log, http_get

API = "https://commons.wikimedia.org/w/api.php"
CACHE = os.path.join(C.OUT, "photos")
UA_HDR = {"User-Agent": "CricketKaandShorts/1.0 (https://github.com/CricketKaand; cricketkaand@proton.me)"}
ALLOWED = re.compile(r"^(cc0|public domain|pd\b|pd-|cc by(-sa)? \d(\.\d)?( [a-z]{2,})?$|cc by(-sa)?$)", re.I)
BLOCK_SOURCES = re.compile(r"getty|bcci|icc-cricket|espn|cricinfo|cricbuzz|reuters|afp|associated press|"
                           r"pti|ani\b|timesofindia|hindustantimes|ndtv|screenshot|screen ?grab|youtube|"
                           r"hotstar|star sports|sony|jiocinema|broadcast|\bai[- ]generated", re.I)


def _strip(s):
    return html.unescape(re.sub(r"<[^>]+>", "", s or "")).strip()


def licence_ok(meta):
    lic = _strip(meta.get("LicenseShortName", {}).get("value", ""))
    if not ALLOWED.match(lic):
        return False, lic
    blob = " ".join(_strip(meta.get(k, {}).get("value", "")) for k in ("Credit", "Artist", "ImageDescription"))
    if BLOCK_SOURCES.search(blob):
        return False, lic + " (blocked source words)"
    return True, lic


def _api(params):
    params = {**params, "format": "json", "formatversion": "2"}
    return json.loads(http_get(API + "?" + urllib.parse.urlencode(params), headers=UA_HDR))


def info(file_title, width=1600):
    """Live licence check + thumb url for one Commons file."""
    if not file_title.startswith("File:"):
        file_title = "File:" + file_title
    d = _api({"action": "query", "titles": file_title, "prop": "imageinfo",
              "iiprop": "url|extmetadata|size|mime", "iiurlwidth": width})
    pages = d.get("query", {}).get("pages", [])
    if not pages or "imageinfo" not in pages[0]:
        return None
    ii = pages[0]["imageinfo"][0]; meta = ii.get("extmetadata", {})
    ok, lic = licence_ok(meta)
    if not ok or not ii.get("mime", "").startswith("image/") or ii.get("mime") == "image/svg+xml":
        log("photo rejected:", file_title, lic); return None
    author = _strip(meta.get("Artist", {}).get("value", "")) or "Unknown author"
    author = re.sub(r"\s+", " ", author)[:80]
    return {"title": file_title, "license": lic, "author": author,
            "page": ii.get("descriptionurl"), "url": ii.get("thumburl") or ii.get("url"),
            "w": ii.get("thumbwidth") or ii.get("width"), "h": ii.get("thumbheight") or ii.get("height")}


def download(p):
    os.makedirs(CACHE, exist_ok=True)
    path = os.path.join(CACHE, hashlib.md5(p["title"].encode()).hexdigest()[:12] + ".jpg")
    if not os.path.exists(path):
        r = urllib.request.Request(p["url"], headers=UA_HDR)
        with urllib.request.urlopen(r, timeout=60) as resp, open(path, "wb") as f:
            f.write(resp.read())
    p["path"] = path
    return p


def fetch(file_title):
    try:
        p = info(file_title)
        return download(p) if p else None
    except Exception as e:
        log("photo fetch failed:", file_title, type(e).__name__, e); return None


def search(query, need_words=None, limit=15):
    """Search Commons files for `query`; first result that passes licence check and whose
    title contains all need_words (default: every word of the query, lowercase)."""
    need = [w.lower() for w in (need_words or query.split())]
    try:
        d = _api({"action": "query", "list": "search", "srsearch": f"{query} filetype:bitmap",
                  "srnamespace": 6, "srlimit": limit})
    except Exception as e:
        log("commons search failed:", e); return None
    for hit in d.get("query", {}).get("search", []):
        t = hit["title"]; tl = t.lower()
        if not all(w in tl for w in need):
            continue
        if re.search(r"logo|signature|autograph|map|flag|crest|\.svg", tl):
            continue
        p = fetch(t)
        if p and p.get("w", 0) >= 500 and p.get("h", 0) >= 0.55 * p.get("w", 1):
            return p
    return None


def credit(p):
    return f"Photo: {p['author']} / {p['license']} via Wikimedia Commons ({p['page']})"


_REMBG = None
def cutout(p):
    """Subject cut-out (RGBA) using rembg if installed; None on any failure."""
    global _REMBG
    try:
        from PIL import Image
        out = p["path"].replace(".jpg", "_cut.png")
        if os.path.exists(out):
            return Image.open(out).convert("RGBA")
        from rembg import remove, new_session
        if _REMBG is None:
            _REMBG = new_session(os.environ.get("AP_REMBG_MODEL", "u2net_human_seg"))
        im = Image.open(p["path"]).convert("RGB")
        im.thumbnail((1200, 1200))
        cut = remove(im, session=_REMBG)
        a = cut.split()[3]
        cov = sum(a.histogram()[128:]) / (a.width * a.height)
        if not 0.04 < cov < 0.85:          # empty or full mask = useless cut-out
            log("cutout coverage bad", round(cov, 2)); return None
        cut.save(out); return cut
    except Exception as e:
        log("cutout unavailable:", type(e).__name__, str(e)[:100]); return None


# ==========================================================================
# BCCI official match galleries (owner decision 26 Nov 2026, accepted risk).
# Only bcci.tv's own /photos galleries for India senior MEN matches. Never agency
# photos (Getty/AFP/AP/PTI/Reuters) or news sites. Max 3 photos per video, always
# cut out / cropped / graded and combined with graphics (never full-screen untouched).
# If a copyright problem shows up, guard.py flips photos_source to "commons".
# ==========================================================================
BCCI = "https://www.bcci.tv"


def photos_source():
    """Runtime value wins (state/runtime.json, set by the copyright guard), else config."""
    from .util import jload
    rt = jload(C.RUNTIME, {})
    return rt.get("photos_source") or C.PHOTOS_SOURCE


def _slugify(s):
    return re.sub(r"[^a-z0-9]+", "-", s.lower()).strip("-")


def bcci_gallery_urls(team1, team2, match_desc, year):
    """Find the bcci.tv gallery for one match, e.g. new-zealand-vs-india-2026-5th-odi."""
    want = [f"{_slugify(team1)}-vs-{_slugify(team2)}-{year}-{_slugify(match_desc)}",
            f"{_slugify(team2)}-vs-{_slugify(team1)}-{year}-{_slugify(match_desc)}"]
    try:
        listing = http_get(BCCI + "/photos")
    except Exception as e:
        log("bcci listing failed:", e); return None, []
    slugs = re.findall(r'href="/photos/([a-z0-9-]+)"', listing)
    slug = next((s for s in slugs if s in want), None)
    if not slug:
        return None, []
    if "women" in slug or re.search(r"-a-vs-|-vs-.*-a-|u19|under-19", slug):
        return None, []                       # scope: senior men only
    page = http_get(f"{BCCI}/photos/{slug}").replace('\\"', '"')
    imgs = list(dict.fromkeys(re.findall(r'(/cms/photos/galleries/[^"\s?&]+\.(?:webp|jpg|jpeg|png))', page)))
    return f"{BCCI}/photos/{slug}", [BCCI + i for i in imgs]


def bcci_match_photos(team1, team2, match_desc, year, n=3):
    """Up to n landscape/portrait action photos from the match gallery (skips tiny/odd ones)."""
    from PIL import Image
    gallery, urls = bcci_gallery_urls(team1, team2, match_desc, year)
    out = []
    if not gallery:
        return out
    os.makedirs(CACHE, exist_ok=True)
    # spread picks across the gallery (galleries run chronologically through the match)
    order = urls[1::3] + urls[0::3] + urls[2::3]
    for u in order:
        if len(out) >= n:
            break
        path = os.path.join(CACHE, hashlib.md5(u.encode()).hexdigest()[:12] + os.path.splitext(u)[1])
        try:
            if not os.path.exists(path):
                r = urllib.request.Request(u, headers={"User-Agent": C.UA})
                with urllib.request.urlopen(r, timeout=60) as resp, open(path, "wb") as f:
                    f.write(resp.read())
            im = Image.open(path); w, h = im.size
            if w < 900:
                continue
            jpg = path.rsplit(".", 1)[0] + ".jpg"
            im.convert("RGB").save(jpg, quality=92)
            out.append({"title": u, "license": "BCCI", "author": "BCCI", "page": gallery, "url": u,
                        "w": w, "h": h, "path": jpg, "source": "bcci"})
        except Exception as e:
            log("bcci photo failed:", u[-40:], type(e).__name__)
    return out


def credit_line(photo_list):
    """One description line for all photos used."""
    if not photo_list:
        return ""
    if any(p.get("source") == "bcci" for p in photo_list):
        rest = [p for p in photo_list if p.get("source") != "bcci"]
        return "\n".join(["Photo: BCCI"] + [credit(p) for p in rest])
    return "\n".join(credit(p) for p in photo_list)
