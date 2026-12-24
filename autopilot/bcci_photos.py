"""Official BCCI match photos (owner 24 Dec 2026: "BCCI / match photo use karo, copyright mera risk").

Rules (owner 24 Dec 2026):
* The RIGHT player only: a photo is used only when its BCCI caption starts with "<Full Name> of India"
  (exact name or a listed alias). Team huddles, "X and Y", other teams' players and women's galleries never.
* Same match first (gallery slug given), else the latest men's senior galleries.
* Rotation: the least recently used photo of that player (state/photo_history.json), so photos do not repeat.
* Download only when needed into /tmp/ck_bcci, delete after the video is built (cleanup()).
Kill switch: env AP_BCCI_PHOTOS=off (or config BCCI_PHOTOS = False) -> callers fall back to Commons / graphics.
"""
import hashlib, html, os, re, shutil, time, urllib.parse
from . import config as C
from .util import log, jload, jsave, http_get

BASE = "https://www.bcci.tv"
LIST_URL = BASE + "/photos"
CACHE_DIR = "/tmp/ck_bcci"
INDEX = os.path.join(C.ROOT, "data", "bcci", "index.json")      # gallery listings (captions + urls), no images
HIST = os.path.join(C.STATE_DIR, "photo_history.json")           # photo url -> last use (IST)
MAX_GALLERIES = 14
LIST_TTL_H = 6
UA = {"User-Agent": "Mozilla/5.0 (Linux; Android 14) CricketKaand/1.0"}
ALIASES = {"Varun Chakravarthy": ["Varun Chakaravarthy"], "Suryakumar Yadav": ["Surya Kumar Yadav"],
           "Arshdeep Singh": [], "KL Rahul": ["K L Rahul", "Lokesh Rahul"], "MS Dhoni": ["Mahendra Singh Dhoni"],
           "Ravichandran Ashwin": ["R Ashwin", "Ravichandran Ashwin"]}
ACTION = re.compile(r"\b(bats|bowls|celebrat|plays a shot|hits|appeal|takes a catch|dives|raises his bat|run out)", re.I)
BAD = re.compile(r"\b(women|huddle|team photo|trophy|fans|crowd|general view|training|practice|net session)\b", re.I)


def enabled():
    """Off by env/config, or when the copyright guard tripped (state/runtime.json photos_source = commons)."""
    if jload(C.RUNTIME, {}).get("photos_source") == "commons":
        return False
    return getattr(C, "BCCI_PHOTOS", True) and os.environ.get("AP_BCCI_PHOTOS", "").lower() != "off"


def _get(url):
    return http_get(url, headers=UA, timeout=30)


def galleries():
    """Newest men's senior gallery slugs (cached LIST_TTL_H hours)."""
    idx = jload(INDEX, {})
    if idx.get("_list") and time.time() - idx.get("_list_ts", 0) < LIST_TTL_H * 3600:
        return idx["_list"]
    try:
        s = _get(LIST_URL)
    except Exception as e:
        log("bcci list failed", type(e).__name__)
        return idx.get("_list", [])
    out = []
    for slug in re.findall(r'href="/photos/([a-z0-9-]+)"', s):
        if slug in out or "women" in slug or "-u19" in slug or "india-a-" in slug or "-a-vs-" in slug:
            continue
        if "india" not in slug:
            continue
        out.append(slug)
    out = out[:MAX_GALLERIES]
    idx["_list"], idx["_list_ts"] = out, time.time()
    os.makedirs(os.path.dirname(INDEX), exist_ok=True); jsave(INDEX, idx)
    return out


def gallery(slug):
    """[{caption, url}] of one gallery (cached in INDEX; galleries do not change after the match)."""
    idx = jload(INDEX, {})
    g = idx.get("g", {}).get(slug)
    if g is not None:
        return g
    try:
        s = _get(f"{BASE}/photos/{slug}")
    except Exception as e:
        log("bcci gallery failed", slug, type(e).__name__)
        return []
    out = []
    for m in re.finditer(r'aria-label="([^"]+)"[^>]*data-testid="photo-gallery-tile"(.*?)</button>', s, re.S):
        cap = re.split(r"[\r\n]", html.unescape(m.group(1)))[0].strip()
        src = re.search(r'src="(/_next/image\?url=([^"&]+)[^"]*)"', m.group(2))
        if not src:
            continue
        path = urllib.parse.unquote(html.unescape(src.group(2)))
        url = path if path.startswith("http") else BASE + path
        out.append({"caption": cap, "url": url})
    idx.setdefault("g", {})[slug] = out
    os.makedirs(os.path.dirname(INDEX), exist_ok=True); jsave(INDEX, idx)
    return out


def names_for(player):
    return [player] + ALIASES.get(player, [])


def caption_ok(cap, player):
    """Strict: caption STARTS with '<name> of India'; nothing that is a group or another subject."""
    if BAD.search(cap):
        return False
    for n in names_for(player):
        if re.match(re.escape(n) + r"\s+of India\b", cap):
            head = re.split(r"\b(during|prior to|after|before|ahead of|at the)\b", cap, 1)[0]
            if re.search(r"\b(and|with|alongside)\b", head):        # two players in the frame -> skip
                return False
            return True
    return False


def candidates(player, slug=None):
    order = ([slug] if slug else []) + [g for g in galleries() if g != slug]
    out = []
    for rank, g in enumerate(order):
        for ph in gallery(g):
            if caption_ok(ph["caption"], player):
                same = 1 if g == slug else 0
                out.append(dict(ph, gallery=g, score=same * 100 + _act(ph["caption"]) - rank))
    return out


_ATEXIT = []


def _download(url):
    if not _ATEXIT:                       # delete downloaded match photos when the run ends (owner 24 Dec 2026)
        import atexit
        atexit.register(cleanup); _ATEXIT.append(1)
    os.makedirs(CACHE_DIR, exist_ok=True)
    fn = os.path.join(CACHE_DIR, hashlib.md5(url.encode()).hexdigest()[:12] + ".jpg")
    if os.path.exists(fn) and os.path.getsize(fn) > 10000:
        return fn
    import urllib.request
    with urllib.request.urlopen(urllib.request.Request(url, headers=UA), timeout=60) as resp:
        raw = resp.read()
    from PIL import Image
    import io
    im = Image.open(io.BytesIO(raw)).convert("RGB")
    if im.width > 2200:
        im = im.resize((2200, int(im.height * 2200 / im.width)), Image.LANCZOS)
    im.save(fn, quality=92)
    return fn


def pick(player, slug=None, mark=False, avoid=()):
    """{path, url, caption, gallery, credit} for the player's least recently used, best-scored BCCI photo."""
    if not enabled() or not player:
        return None
    cs = [c for c in candidates(player, slug) if c["url"] not in set(avoid)]
    if not cs:
        return None
    hist = jload(HIST, {})
    cs.sort(key=lambda c: (hist.get(c["url"], ""), -c["score"]))         # never used first, then best
    for c in cs[:4]:
        try:
            path = _download(c["url"])
        except Exception as e:
            log("bcci download failed", type(e).__name__); continue
        if mark:
            hist[c["url"]] = C.now_ist().isoformat(timespec="minutes"); jsave(HIST, hist)
        log("bcci photo:", player, "|", c["caption"][:90])
        return {"path": path, "url": c["url"], "caption": c["caption"], "gallery": c["gallery"],
                "credit": "Photo: BCCI (bcci.tv)", "kind": "photo"}
    return None


def subject_x(im):
    """0..1 horizontal centre of the busiest (sharpest) vertical band: where the player usually is."""
    import numpy as np
    g = np.asarray(im.convert("L").resize((160, 100)), np.float32)
    e = np.abs(np.diff(g, axis=1))[15:85].sum(axis=0)
    k = np.convolve(e, np.ones(25) / 25, mode="same")
    return float((int(k.argmax()) + 0.5) / len(k))


def cover(im, W, H, fx=None):
    """Crop-to-fill W x H keeping the subject (fx = 0..1 centre) in frame."""
    from PIL import Image
    fx = subject_x(im) if fx is None else fx
    s = max(W / im.width, H / im.height)
    r = im.resize((max(W, int(im.width * s + 0.5)), max(H, int(im.height * s + 0.5))), Image.LANCZOS)
    x = int(min(max(fx * r.width - W / 2, 0), r.width - W))
    y = int(min(max(0.42 * r.height - H / 2, 0), r.height - H)) if r.height > H else 0
    y = min(y, int((r.height - H) * 0.35))                                  # keep heads: bias to the top
    return r.crop((x, y, x + W, y + H))


def cleanup():
    """Owner 24 Dec 2026: downloaded match photos are deleted after use."""
    shutil.rmtree(CACHE_DIR, ignore_errors=True)


def _act(cap):
    """Solo action shots first (bats / bowls), celebrations are often group frames."""
    if re.search(r"\b(bats|bowls|plays a shot|hits|raises his bat|appeal)", cap, re.I):
        return 25
    if re.search(r"\b(celebrat|takes? a catch|dives)", cap, re.I):
        return 8
    return 0
