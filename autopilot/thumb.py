"""1280x720 thumbnails (owner 24 Dec 2026): a player photo on every thumbnail where one exists, NO channel
logo, and a different look every day (style + colours + font rotate; state/thumb_history.json).

cutout: {path, kind} from bcci_photos.pick (kind="photo", a real BCCI match photo, caption-verified)
        or cutouts.get (a transparent Commons cut-out PNG).  None -> stat-graphic styles.
"""
import hashlib, os
import numpy as np
from PIL import Image, ImageDraw, ImageFilter, ImageFont, ImageOps
from . import config as C
from .util import jload, jsave

TW, TH = 1280, 720
HIST = os.path.join(C.STATE_DIR, "thumb_history.json")
PHOTO_STYLES = ["side", "fullbleed", "band", "poster", "split"]
CUT_STYLES = ["cut_right", "cut_center"]
PLAIN_STYLES = ["stat", "bold", "slab"]
SCHEMES = [  # accent, second accent, dark
    ((255, 196, 0), (255, 255, 255), (12, 12, 20)),
    ((255, 120, 30), (255, 230, 120), (20, 8, 4)),
    ((0, 210, 255), (255, 255, 255), (4, 14, 28)),
    ((255, 60, 90), (255, 220, 80), (24, 4, 10)),
    ((120, 255, 120), (255, 255, 255), (4, 20, 8)),
    ((255, 255, 255), (255, 196, 0), (10, 10, 10)),
]
FONTS = ["Anton-Regular.ttf", "BebasNeue-Regular.ttf", "Bungee-Regular.ttf", "LuckiestGuy-Regular.ttf", "Staatliches-Regular.ttf"]
LAST = {}


def _font(name, size):
    return ImageFont.truetype(os.path.join(C.FONT_DIR, name), int(size))


def _fit(d, txt, name, size, maxw, minsize=24):
    while size > minsize:
        f = _font(name, size)
        if d.textlength(txt, font=f) <= maxw:
            return f
        size -= 4
    return _font(name, minsize)


def _choose(key, pool, field, recent=3):
    h = jload(HIST, {"recent": []})
    last = [r.get(field) for r in h.get("recent", [])[-recent:]]
    opts = [p for p in pool if p not in last] or list(pool)
    return opts[int(hashlib.md5(f"{key}{field}".encode()).hexdigest(), 16) % len(opts)]


def _record(key, style, scheme, font):
    h = jload(HIST, {"recent": []})
    h["recent"] = (h.get("recent", []) + [{"key": key, "style": style, "scheme": scheme, "font": font}])[-30:]
    jsave(HIST, h)


def _grad(w, h, a0, a1, horizontal=True, c=(0, 0, 0)):
    t = np.linspace(a0, a1, w if horizontal else h, dtype=np.float32)
    al = np.tile(t[None, :], (h, 1)) if horizontal else np.tile(t[:, None], (1, w))
    arr = np.zeros((h, w, 4), np.uint8); arr[..., :3] = c; arr[..., 3] = np.clip(al * 255, 0, 255).astype(np.uint8)
    return Image.fromarray(arr, "RGBA")


def _cover(im, W, H):
    from .bcci_photos import cover
    return cover(im.convert("RGB"), W, H).convert("RGBA")


def _shadow_text(img, xy, txt, font, fill, anchor="lm", stroke=6, glow=None):
    if glow:
        g = Image.new("RGBA", img.size); ImageDraw.Draw(g).text(xy, txt, font=font, fill=glow + (200,), anchor=anchor, stroke_width=stroke + 8)
        img.alpha_composite(g.filter(ImageFilter.GaussianBlur(16)))
    ImageDraw.Draw(img).text(xy, txt, font=font, fill=fill + (255,), anchor=anchor, stroke_width=stroke, stroke_fill=(0, 0, 0, 255))


def _pill(img, x, y, txt, font, bg, fg, pad=18, anchor_right=False):
    d = ImageDraw.Draw(img)
    w = d.textlength(txt, font=font)
    x0 = x - w - 2 * pad if anchor_right else x
    d.rounded_rectangle((x0, y, x0 + w + 2 * pad, y + font.size + 2 * pad - 6), 14, fill=bg + (255,))
    d.text((x0 + pad, y + pad - 4), txt, font=font, fill=fg + (255,))


def _texts(thumb):
    return thumb.get("top", "").upper(), thumb.get("big", ""), thumb.get("bottom", "").upper()


def _bg(scheme):
    acc, _, dark = scheme
    yy = np.linspace(0, 1, TH, dtype=np.float32)[:, None]; xx = np.linspace(0, 1, TW, dtype=np.float32)[None, :]
    r = np.clip(np.sqrt((xx - .3) ** 2 + (yy - .5) ** 2) * 1.4, 0, 1)[..., None]
    c0 = np.array(dark, np.float32) * 0.6 + np.array(acc, np.float32) * 0.18
    base = c0 * (1 - r) + np.array(dark, np.float32) * 0.5 * r
    return Image.fromarray(np.clip(base, 0, 255).astype(np.uint8)).convert("RGBA")


# ------------------------------------------------------------------ photo styles
def s_side(ph, t, sc, F):
    acc, acc2, dark = sc
    img = Image.new("RGBA", (TW, TH), dark + (255,))
    img.alpha_composite(_cover(ph, 800, TH), (480, 0))
    img.alpha_composite(_grad(380, TH, 1, 0, c=dark), (480, 0))
    d = ImageDraw.Draw(img)
    d.polygon([(0, 0), (600, 0), (500, TH), (0, TH)], fill=dark + (255,))
    d.polygon([(600, 0), (622, 0), (522, TH), (500, TH)], fill=acc + (255,))
    top, big, bot = _texts(t)
    _pill(img, 40, 50, top, _fit(d, top, "Montserrat-Bold.ttf", 44, 520), acc, dark)
    _shadow_text(img, (40, 360), big, _fit(d, big, F, 300, 520), acc, glow=acc)
    _shadow_text(img, (44, 600), bot, _fit(d, bot, F, 76, 480), acc2, stroke=4)
    return img


def s_fullbleed(ph, t, sc, F):
    acc, acc2, dark = sc
    img = _cover(ph, TW, TH)
    img.alpha_composite(_grad(TW, TH, 0.92, 0.0, c=dark))
    d = ImageDraw.Draw(img)
    top, big, bot = _texts(t)
    _shadow_text(img, (50, 110), top, _fit(d, top, "Montserrat-Bold.ttf", 56, 640), (255, 255, 255), stroke=4)
    _shadow_text(img, (46, 390), big, _fit(d, big, F, 320, 640), acc, glow=acc)
    d = ImageDraw.Draw(img)
    d.rectangle((50, 560, 50 + 12, 660), fill=acc + (255,))
    _shadow_text(img, (80, 612), bot, _fit(d, bot, F, 84, 600), acc2, stroke=4)
    return img


def s_band(ph, t, sc, F):
    acc, acc2, dark = sc
    img = _cover(ph, TW, TH)
    img.alpha_composite(_grad(TW, TH, 0.0, 0.95, horizontal=False, c=dark))
    d = ImageDraw.Draw(img)
    top, big, bot = _texts(t)
    _pill(img, TW - 40, 40, top, _fit(d, top, "Montserrat-Bold.ttf", 42, 700), acc, dark, anchor_right=True)
    f = _fit(d, big, F, 250, 760)
    _shadow_text(img, (50, 560), big, f, acc, glow=acc)
    bw = d.textlength(big, font=f)
    _shadow_text(img, (80 + bw, 590), bot, _fit(d, bot, F, 80, max(200, TW - 140 - bw)), acc2, stroke=4)
    return img


def s_poster(ph, t, sc, F):
    acc, acc2, dark = sc
    g = ImageOps.grayscale(_cover(ph, TW, TH).convert("RGB"))
    img = ImageOps.colorize(ImageOps.autocontrast(g), black=dark, white=tuple(int(a * 0.9 + 25) for a in acc)).convert("RGBA")
    img.alpha_composite(_grad(TW, TH, 0.0, 0.85, c=dark))
    d = ImageDraw.Draw(img)
    top, big, bot = _texts(t)
    f = _fit(d, big, F, 330, 620)
    d.text((TW - 40, 360), big, font=f, fill=(255, 255, 255, 255), anchor="rm", stroke_width=10, stroke_fill=dark + (255,))
    _pill(img, TW - 40, 40, top, _fit(d, top, "Montserrat-Bold.ttf", 42, 640), (255, 255, 255), dark, anchor_right=True)
    _shadow_text(img, (TW - 44, 620), bot, _fit(d, bot, F, 80, 600), acc2, anchor="rm", stroke=5)
    return img


def s_split(ph, t, sc, F):
    acc, acc2, dark = sc
    img = Image.new("RGBA", (TW, TH), acc + (255,))
    img.alpha_composite(_cover(ph, 660, TH), (0, 0))
    d = ImageDraw.Draw(img)
    d.polygon([(620, 0), (TW, 0), (TW, TH), (560, TH)], fill=acc + (255,))
    top, big, bot = _texts(t)
    d.text((640, 90), top, font=_fit(d, top, "Montserrat-Bold.ttf", 48, 600), fill=dark + (255,), anchor="lm")
    d.text((620, 370), big, font=_fit(d, big, F, 300, 620), fill=dark + (255,), anchor="lm")
    d.rounded_rectangle((620, 560, TW - 40, 670), 16, fill=dark + (255,))
    d.text((645, 615), bot, font=_fit(d, bot, F, 78, TW - 700), fill=acc + (255,), anchor="lm")
    return img


# ------------------------------------------------------------------ cut-out / plain styles
def _cut_layer(cut, h, acc):
    cut = cut.resize((max(1, int(cut.width * h / cut.height)), h), Image.LANCZOS)
    m = cut.split()[3].filter(ImageFilter.MaxFilter(9)).filter(ImageFilter.GaussianBlur(12))
    rim = Image.new("RGBA", cut.size, acc + (0,)); rim.putalpha(m)
    rim.alpha_composite(cut)
    return rim


def s_cut_right(cut, t, sc, F):
    acc, acc2, dark = sc
    img = _bg(sc)
    lay = _cut_layer(cut, TH - 30, acc)
    img.alpha_composite(lay, (TW - lay.width + 20, 30))
    d = ImageDraw.Draw(img)
    top, big, bot = _texts(t)
    _pill(img, 40, 40, top, _fit(d, top, "Montserrat-Bold.ttf", 46, 760), acc, dark)
    _shadow_text(img, (40, 370), big, _fit(d, big, F, 320, 780), acc, glow=acc)
    _shadow_text(img, (44, 620), bot, _fit(d, bot, F, 80, 760), acc2, stroke=4)
    return img


def s_cut_center(cut, t, sc, F):
    acc, acc2, dark = sc
    img = _bg(sc)
    d = ImageDraw.Draw(img)
    top, big, bot = _texts(t)
    f = _fit(d, big, F, 420, TW - 80)
    d.text((TW // 2, 330), big, font=f, fill=acc + (120,), anchor="mm")
    lay = _cut_layer(cut, TH - 60, acc)
    img.alpha_composite(lay, ((TW - lay.width) // 2, 60))
    _pill(img, 40, 40, top, _fit(d, top, "Montserrat-Bold.ttf", 44, 560), acc, dark)
    _shadow_text(img, (TW // 2, 640), bot, _fit(d, bot, F, 90, TW - 120), (255, 255, 255), anchor="mm", stroke=6)
    return img


def s_stat(_, t, sc, F):
    acc, acc2, dark = sc
    img = _bg(sc)
    d = ImageDraw.Draw(img)
    for i in range(0, TW + TH, 46):
        d.line([(i, 0), (i - TH, TH)], fill=acc + (18,), width=14)
    top, big, bot = _texts(t)
    _pill(img, 40, 40, top, _fit(d, top, "Montserrat-Bold.ttf", 50, 1000), acc, dark)
    _shadow_text(img, (TW // 2, 370), big, _fit(d, big, F, 360, TW - 100), acc, anchor="mm", glow=acc)
    _shadow_text(img, (TW // 2, 630), bot, _fit(d, bot, F, 90, TW - 120), acc2, anchor="mm", stroke=5)
    return img


def s_bold(_, t, sc, F):
    acc, acc2, dark = sc
    img = Image.new("RGBA", (TW, TH), acc + (255,))
    d = ImageDraw.Draw(img)
    top, big, bot = _texts(t)
    d.text((50, 80), top, font=_fit(d, top, "Montserrat-Bold.ttf", 56, TW - 100), fill=dark + (255,), anchor="lm")
    d.text((40, 380), big, font=_fit(d, big, F, 380, TW - 80), fill=dark + (255,), anchor="lm")
    d.rectangle((0, 575, TW, 690), fill=dark + (255,))
    d.text((50, 632), bot, font=_fit(d, bot, F, 84, TW - 100), fill=acc + (255,), anchor="lm")
    return img


def s_slab(_, t, sc, F):
    acc, acc2, dark = sc
    img = Image.new("RGBA", (TW, TH), dark + (255,))
    d = ImageDraw.Draw(img)
    d.polygon([(760, 0), (TW, 0), (TW, TH), (560, TH)], fill=acc + (255,))
    top, big, bot = _texts(t)
    _shadow_text(img, (50, 100), top, _fit(d, top, "Montserrat-Bold.ttf", 54, 900), (255, 255, 255), stroke=3)
    _shadow_text(img, (50, 380), big, _fit(d, big, F, 340, 1000), acc, glow=acc)
    _shadow_text(img, (50, 620), bot, _fit(d, bot, F, 84, 900), acc2, stroke=5)
    return img


STYLE_FN = {k: globals()["s_" + k] for k in PHOTO_STYLES + CUT_STYLES + PLAIN_STYLES}


def make(thumb, theme, out_png, cutout=None, vertical=None, key=None, record=True):
    """thumb {top, big, bottom}; theme kept for compatibility (colours now rotate on their own)."""
    key = key or os.path.basename(out_png)
    src, pool = None, PLAIN_STYLES
    if cutout and cutout.get("path") and os.path.exists(cutout["path"]):
        try:
            src = Image.open(cutout["path"])
            if cutout.get("kind") == "photo" or src.mode not in ("RGBA", "LA"):
                src, pool = src.convert("RGB"), PHOTO_STYLES
            else:
                src, pool = src.convert("RGBA"), CUT_STYLES
        except Exception:
            src, pool = None, PLAIN_STYLES
    style = _choose(key, pool, "style")
    si = _choose(key, list(range(len(SCHEMES))), "scheme", recent=2)
    font = _choose(key, FONTS, "font", recent=2)
    img = STYLE_FN[style](src, thumb, SCHEMES[si], font)
    rgb = img.convert("RGB")
    rgb.save(out_png, optimize=True)
    if os.path.getsize(out_png) > 1_900_000:              # YouTube thumbnail limit is 2 MB
        rgb.quantize(256, method=Image.Quantize.MEDIANCUT).save(out_png, optimize=True)
    LAST.update(style=style, scheme=si, font=font)
    if record and os.environ.get("AP_DRY_RUN") != "1":
        _record(key, style, si, font)
    return out_png
