"""No-photo stat-graphics renderer (owner style 27 Nov 2026, like 'Sehwag 278 gend').

Dark warm gradient, bold condensed headline, animated stat bars with numbers, a highlighted
boxed big stat, 'CRICKET KAAND' footer and a progress bar. Works for 1080x1920 Shorts and
1920x1080 long videos. Fast: elements animate in the first ~1.3 s of a scene, after that the
scene frame is cached and only the progress bar is repainted.

Scene types (same as render.py, plus long-video ones):
  hook{kicker,big,sub,stamp} stat{kicker,big,unit,sub} rows{title,rows,hl} versus{left,right,note}
  text{head,body} cta{question,options} rank{n,title,sub} title{head,sub} bars{title,bars[[label,value]],hl}
"""
import math, os, re, subprocess, zlib
import numpy as np
from PIL import Image, ImageDraw, ImageFilter

from . import config as C
from .util import log, jload, jsave

FONT_DIR = C.FONT_DIR
PALETTES = [   # dark warm backgrounds, accent, accent2
    dict(name="ember", bg0=(38, 14, 8), bg1=(8, 4, 4), acc=(255, 176, 32), acc2=(255, 94, 58), text=(255, 246, 232), muted=(230, 190, 150)),
    dict(name="maroon", bg0=(60, 10, 22), bg1=(12, 3, 8), acc=(255, 204, 64), acc2=(255, 120, 90), text=(255, 244, 236), muted=(238, 180, 170)),
    dict(name="copper", bg0=(52, 26, 10), bg1=(10, 6, 4), acc=(255, 140, 26), acc2=(255, 220, 120), text=(255, 248, 236), muted=(222, 186, 140)),
    dict(name="dusk", bg0=(44, 16, 40), bg1=(8, 4, 12), acc=(255, 168, 64), acc2=(255, 90, 120), text=(255, 242, 240), muted=(220, 176, 200)),
    dict(name="saffron", bg0=(62, 30, 4), bg1=(14, 6, 2), acc=(255, 196, 0), acc2=(80, 200, 120), text=(255, 250, 238), muted=(235, 200, 140)),
    dict(name="rust", bg0=(48, 18, 14), bg1=(6, 4, 6), acc=(255, 112, 48), acc2=(255, 214, 92), text=(255, 246, 236), muted=(226, 176, 150)),
]
HEAD_FONTS = ["Anton-Regular.ttf", "BebasNeue-Regular.ttf", "Staatliches-Regular.ttf"]
BAR_STYLES = ["round", "sharp", "segment"]
NUM = re.compile(r"(\d[\d,]*)")
HIST = os.path.join(C.STATE_DIR, "gfx_history.json")


def ease(x):
    x = min(1.0, max(0.0, x)); return 1 - (1 - x) ** 3


def back(x):
    x = min(1.0, max(0.0, x)); c = 1.6; return 1 + (c + 1) * (x - 1) ** 3 + c * (x - 1) ** 2


def pick_look(vid, record=True):
    """Palette/font/bar style that differ from the previous video on every dimension."""
    h = jload(HIST, [])
    for e in h:
        if e["video"] == vid:
            return e["look"]
    last = h[-1]["look"] if h else {}
    rnd = zlib.crc32(vid.encode()) % 9973
    def choose(opts, key):
        ok = [o for o in opts if o != last.get(key)]
        try:                                   # views feedback (perf.py): better looks come up more often
            from . import perf
            if key in ("palette", "font"):
                w = [max(0.25, 1 + perf.lift(key, o, "long" if "long" in vid else "shorts")) for o in ok]
                x = (rnd % 1000) / 1000 * sum(w)
                for o, wi in zip(ok, w):
                    x -= wi
                    if x <= 0:
                        return o
        except Exception:
            pass
        return ok[rnd % len(ok)]
    look = {"palette": choose([p["name"] for p in PALETTES], "palette"), "font": choose(HEAD_FONTS, "font"),
            "bars": choose(BAR_STYLES, "bars"), "align": choose(["c", "l"], "align") if "long" not in vid else "l"}
    if record:
        h.append({"video": vid, "look": look}); jsave(HIST, h[-300:])
    return look


def _num(v):
    m = NUM.search(str(v).replace(",", ""))
    return float(m.group(1)) if m else None


def jload_safe(p):
    try:
        import json
        return json.load(open(p))
    except Exception:
        return {}


class GfxRenderer:
    def __init__(self, spec, timing, look, W=1080, H=1920, fps=30, music=None):
        self.spec, self.look, self.W, self.H, self.fps = spec, look, W, H, fps
        self.c = next(p for p in PALETTES if p["name"] == look["palette"])
        self.long = W > H
        self.scenes = spec["scenes"]
        self.starts, self.durs, self.total = timing["starts"], timing["durs"], timing["total"]
        n = len(self.scenes)
        self.sc0 = [0.0] + [s - 0.12 for s in self.starts[1:n]]
        self.sc1 = self.sc0[1:] + [self.total]
        self.nf = int(round(self.total * fps))
        self._fc = {}
        if self.long:
            self.X0, self.X1, self.Y0, self.Y1 = 120, W - 120, 150, H - 150
            self.foot_y, self.bar_y = H - 70, H - 14
        else:   # Shorts safe zone (right rail + bottom UI)
            self.X0, self.X1, self.Y0, self.Y1 = 70, 930, 300, 1420
            self.foot_y, self.bar_y = 1500, 1545
        self.CX = (self.X0 + self.X1) // 2
        self.bg = self._background()
        self.used_photos, self._scene_cut = [], {}
        self.cut = self._load_cutout()

    # ------------------------------------------------------------ player cut-out (owner 19 Dec 2026)
    def _load_cutout(self):
        """Free-licence Commons cut-out of the fact's player (autopilot/cutouts.py), graded to the palette,
        with an accent rim light and a soft bottom fade. None when there is no cut-out or it is switched off."""
        try:
            from . import cutouts
            if self.long:
                return None
            c = cutouts.for_spec(self.spec)
            if not c:
                return None
            if c.get("kind") == "photo":           # real BCCI match photo -> full-screen darkened panel
                self.used_photos.append(c.get("url"))
                log("photo on:", self.spec.get("players", ["?"])[0], "|", c.get("caption", "")[:70])
                return self._photo_panel(c)
            im = Image.open(c["path"]).convert("RGBA")
            hgt = int((self.Y1 - self.Y0) * 0.70)
            im = im.resize((max(1, int(im.width * hgt / im.height)), hgt), Image.LANCZOS)
            a = np.asarray(im).astype(np.float32)
            rgb, al = a[..., :3], a[..., 3:4]
            grey = rgb.mean(axis=2, keepdims=True)
            tint = np.array(self.c["bg0"], np.float32) * 0.35 + np.array(self.c["acc"], np.float32) * 0.15
            rgb = (rgb * 0.62 + grey * 0.18 + tint * 0.4) * 0.82          # graded + darker so text stays on top
            fade = np.clip((np.linspace(1, 0, im.height)[:, None, None] - 0.0) / 0.22, 0, 1)   # bottom 22% fades out
            al = al * fade
            body = Image.fromarray(np.clip(np.concatenate([rgb, al], 2), 0, 255).astype(np.uint8), "RGBA")
            pad = 40
            rim = Image.new("RGBA", (im.width + 2 * pad, im.height + 2 * pad))
            m = Image.new("L", rim.size); m.paste(body.split()[3], (pad, pad))
            m = m.filter(ImageFilter.MaxFilter(9)).filter(ImageFilter.GaussianBlur(14))
            glow = Image.new("RGBA", rim.size, tuple(self.c["acc"]) + (0,)); glow.putalpha(m.point(lambda v: int(v * 0.75)))
            rim.alpha_composite(glow); rim.alpha_composite(body, (pad, pad))
            log("cutout on:", self.spec.get("players", ["?"])[0])
            return rim
        except Exception as e:
            log("cutout skipped:", type(e).__name__, str(e)[:80])
            return None

    def _photo_panel(self, c):
        """Owner 24 Dec 2026: the real match photo, full screen (8% oversize for a slow push-in), graded
        darker toward the palette so the stat text stays readable."""
        from . import bcci_photos
        W, H = int(self.W * 1.08), int(self.H * 1.08)
        im = bcci_photos.cover(Image.open(c["path"]).convert("RGB"), W, H)
        a = np.asarray(im).astype(np.float32)
        tint = np.array(self.c["bg1"], np.float32)
        yy = np.linspace(0, 1, H, dtype=np.float32)[:, None, None]
        dark = 0.50 + 0.30 * np.abs(yy - 0.45) * 2                       # darker at top/bottom (text zones)
        a = a * (1 - dark) + tint * dark
        return Image.fromarray(np.clip(a, 0, 255).astype(np.uint8)).convert("RGBA")

    def _about_other(self, sc, main):
        """True when the scene's words name another player (e.g. 'KLAASEN OUT', 'SURYA KA CATCH')."""
        txt = " ".join(str(sc.get(k, "")) for k in ("kicker", "head", "big", "sub", "title")).upper()
        txt += " " + " ".join(map(str, sc.get("body", []))).upper()
        mine = {w.upper() for w in main.split()} | {w.upper() for w in (self.spec.get("keywords") or [])[1:2]}
        if not hasattr(GfxRenderer, "_NAMES"):
            ns = set()
            try:
                from . import factfinder as FF, cutouts
                for n in FF.BATTERS + FF.BOWLERS + list(jload_safe(cutouts.INDEX).keys()):
                    ns.update(w.upper() for w in n.split() if len(w) > 3)
                ns.update(v.upper() for v in FF.SURNAME.values())
            except Exception:
                pass
            ns.update({"KLAASEN", "MILLER", "SURYA", "BABAR", "RIZWAN", "SMITH", "WARNER", "ROOT", "STOKES", "WILLIAMSON"})
            GfxRenderer._NAMES = ns - {"SINGH", "KUMAR", "SHARMA", "YADAV", "KHAN", "PATEL", "INDIA"}
        words = set(re.findall(r"[A-Z]{4,}", txt))
        return bool((words & GfxRenderer._NAMES) - mine)

    def cut_for(self, k):
        """Shorts: the main player's photo, but never on a scene about someone else (scene['player']).
        Long: each item scene gets its OWN player's BCCI photo (scene['player'], from longform)."""
        sc = self.scenes[k]
        if not self.long:
            main = (self.spec.get("players") or [None])[0]
            if sc.get("player") and main and sc["player"] != main:
                return None
            if self.cut is not None and main and self._about_other(sc, main):
                return None
            return self.cut
        pl = sc.get("player")
        if not pl:
            return None
        if pl not in self._scene_cut:
            panel = None
            try:
                from . import bcci_photos
                c = bcci_photos.pick(pl, mark=os.environ.get("AP_DRY_RUN") != "1", avoid=set(self.used_photos))
                if c:
                    panel = self._photo_panel(c); self.used_photos.append(c["url"])
            except Exception as e:
                log("scene photo skipped", pl, type(e).__name__)
            self._scene_cut[pl] = panel
        return self._scene_cut[pl]

    def draw_cutout(self, img, k, lt):
        sc = self.scenes[k]
        cut = self.cut_for(k)
        if cut is None or k == len(self.scenes) - 1:
            return
        full = cut.size[0] > self.W
        types = ("hook", "stat", "rank") if self.long else ("hook", "stat")
        if sc.get("type") not in types:
            return
        if full:                                   # slow push-in + fade: livelier than a still
            e = ease((lt - 0.0) / 0.45)
            if e <= 0:
                return
            z = 1.0 + 0.06 * min(1.0, lt / 5.0)
            W, H = cut.size
            cw, ch = int(W / z / 1.08 * 1.0), int(H / z / 1.08)
            x0, y0 = (W - cw) // 2, (H - ch) // 2
            fr = cut.crop((x0, y0, x0 + cw, y0 + ch)).resize((self.W, self.H), Image.BILINEAR)
            if e < 1:
                fr.putalpha(int(255 * e))
            img.alpha_composite(fr)
            return
        e = ease((lt - 0.05) / 0.55)
        if e <= 0:
            return
        w, h = cut.size
        drift = int(18 * min(1.0, lt / 4.0))                              # slow parallax after the slide-in
        x = self.W - int(w * 0.80) + int(220 * (1 - e)) - drift
        y = self.foot_y - 70 - h
        lay = cut if e >= 1 else cut.copy()
        if e < 1:
            lay.putalpha(lay.split()[3].point(lambda v: int(v * e)))
        img.alpha_composite(lay, (x, y))

    # ------------------------------------------------------------ assets
    def font(self, name, size):
        key = (name, int(size))
        if key not in self._fc:
            from PIL import ImageFont
            self._fc[key] = ImageFont.truetype(os.path.join(FONT_DIR, name), max(8, int(size)))
        return self._fc[key]

    def head(self, size):
        return self.font(self.look["font"], size)

    def body(self, size):
        return self.font("Montserrat-Bold.ttf", size)

    def fit(self, fn, txt, size, maxw):
        while size > 18 and fn(size).getlength(txt) > maxw:
            size -= 4
        return fn(size)

    def _background(self):
        W, H, c = self.W, self.H, self.c
        yy = np.linspace(0, 1, H, dtype=np.float32)[:, None]; xx = np.linspace(0, 1, W, dtype=np.float32)[None, :]
        g = np.clip(yy * 0.85 + 0.15 * xx, 0, 1)[..., None]
        base = np.array(c["bg0"], np.float32) * (1 - g) + np.array(c["bg1"], np.float32) * g
        cx, cy = (0.25, 0.25) if self.long else (0.5, 0.28)
        r = np.sqrt(((xx - cx) * (W / max(W, H))) ** 2 + ((yy - cy) * (H / max(W, H))) ** 2)
        glow = np.exp(-(r / 0.38) ** 2)[..., None] * np.array(c["acc"], np.float32) * 0.22
        stripes = ((np.floor((xx * W + yy * H) / 46) % 2) * 5)[..., None]
        vign = (1 - 0.45 * np.clip(r * 1.1, 0, 1))[..., None]
        arr = np.clip((base + glow + stripes) * vign, 0, 255).astype(np.uint8)
        img = Image.fromarray(arr).convert("RGBA")
        d = ImageDraw.Draw(img)
        # footer
        f = self.head(46 if self.long else 50)
        d.text((self.X0 if self.long else self.W // 2, self.foot_y), "CRICKET KAAND", font=f,
               fill=c["acc"] + (235,), anchor="lm" if self.long else "mm")
        b = self.spec.get("badge", "")
        if b:
            fb = self.body(28 if self.long else 30); tw = fb.getlength(b)
            x1 = self.X1; y = self.foot_y if self.long else self.Y0 - 120
            d.rounded_rectangle((x1 - tw - 40, y - 26, x1, y + 26), 10, fill=c["acc2"] + (230,))
            d.text((x1 - tw / 2 - 20, y), b, font=fb, fill=(20, 8, 4, 255), anchor="mm")
        # progress track
        d.rectangle((0, self.bar_y - 6, W, self.bar_y + 6), fill=(255, 255, 255, 40))
        return img

    # ------------------------------------------------------------ drawing helpers
    def tx(self, img, txt, fn, size, fill, x, y, a=1.0, maxw=None, anchor=None, stroke=0):
        if not txt or a <= 0.02:
            return
        maxw = maxw or (self.X1 - self.X0)
        f = self.fit(fn, txt, size, maxw)
        if anchor is None:
            anchor = "mm" if self.look["align"] == "c" else "lm"
            if anchor == "lm":
                x = self.X0
        lay = Image.new("RGBA", img.size); d = ImageDraw.Draw(lay)
        d.text((x, y), txt, font=f, fill=tuple(fill[:3]) + (int(255 * a),), anchor=anchor,
               stroke_width=stroke, stroke_fill=(0, 0, 0, int(200 * a)))
        img.alpha_composite(lay)

    def box(self, img, txt, size, y, a=1.0, s=1.0, sub=None):
        """Highlighted boxed big stat ('300 RUN / 278 GEND')."""
        if a <= 0.02 or not txt:
            return
        c = self.c
        f = self.fit(self.head, txt, int(size * s), (self.X1 - self.X0) - 80)
        tw = f.getlength(txt); th = size * s * 0.9
        fs = self.body(int(size * 0.26)) if sub else None
        sw = fs.getlength(sub) if sub else 0
        w = max(tw, sw) + 90; hgt = th + (size * 0.36 if sub else 0) + 60
        cx = self.CX if self.look["align"] == "c" else self.X0 + w / 2
        lay = Image.new("RGBA", img.size); d = ImageDraw.Draw(lay)
        x0, y0 = cx - w / 2, y - hgt / 2
        d.rounded_rectangle((x0 + 10, y0 + 14, x0 + w + 10, y0 + hgt + 14), 22, fill=(0, 0, 0, int(140 * a)))
        d.rounded_rectangle((x0, y0, x0 + w, y0 + hgt), 22, fill=c["acc"] + (int(250 * a),))
        d.rounded_rectangle((x0 + 8, y0 + 8, x0 + w - 8, y0 + hgt - 8), 16, outline=(20, 8, 4, int(120 * a)), width=3)
        ty = y0 + 30 + th / 2
        d.text((cx, ty), txt, font=f, fill=(24, 8, 4, int(255 * a)), anchor="mm")
        if sub:
            d.text((cx, ty + th / 2 + size * 0.2), sub, font=fs, fill=(24, 8, 4, int(230 * a)), anchor="mm")
        img.alpha_composite(lay)

    def bars(self, img, title, items, hl, lt, y0, y1):
        c = self.c
        self.tx(img, title, self.head, 74 if self.long else 84, c["text"], self.CX, y0, a=ease(lt / 0.3))
        items = items[:6]; n = max(1, len(items))
        vals = [_num(v) for _, v in items]
        mx = max([v for v in vals if v] or [1])
        step = min(210 if not self.long else 120, (y1 - y0 - 90) / n)
        lab_w = (self.X1 - self.X0) * (0.30 if self.long else 0.36)
        bx0 = self.X0 + lab_w; bx1 = self.X1 - (230 if self.long else 190)
        style = self.look["bars"]
        for i, (lab, val) in enumerate(items):
            e = ease((lt - 0.25 - i * 0.22) / 0.7)
            if e <= 0:
                continue
            yc = y0 + 100 + i * step + step / 2
            is_hl = (i == hl) if hl is not None and hl >= 0 else (vals[i] == mx)
            col = c["acc"] if is_hl else c["acc2"]
            frac = (vals[i] / mx) if vals[i] else 0.55
            frac = max(0.08, frac)
            bh = step * 0.52
            lay = Image.new("RGBA", img.size); d = ImageDraw.Draw(lay)
            fl = self.fit(self.body, str(lab).upper(), 40 if self.long else 50, lab_w - 20)
            d.text((self.X0, yc), str(lab).upper(), font=fl, fill=c["text"] + (int(255 * min(1, e * 2)),), anchor="lm")
            xe = bx0 + (bx1 - bx0) * frac * e
            d.rectangle((bx0, yc - bh / 2, bx1, yc + bh / 2), fill=(255, 255, 255, 22))
            if style == "round":
                d.rounded_rectangle((bx0, yc - bh / 2, max(bx0 + bh, xe), yc + bh / 2), int(bh / 2), fill=col + (255,))
            elif style == "sharp":
                d.rectangle((bx0, yc - bh / 2, max(bx0 + 6, xe), yc + bh / 2), fill=col + (255,))
                d.rectangle((bx0, yc - bh / 2, max(bx0 + 6, xe), yc - bh / 2 + 5), fill=(255, 255, 255, 90))
            else:
                k = 0; sw = 26
                while bx0 + k * sw + sw - 6 <= xe:
                    d.rectangle((bx0 + k * sw, yc - bh / 2, bx0 + k * sw + sw - 6, yc + bh / 2), fill=col + (255,)); k += 1
            v = _num(val)
            shown = str(val)
            if v is not None and e < 1:
                shown = NUM.sub(str(int(round(v * e))), str(val).replace(",", ""), count=1)
            fv = self.fit(self.head, shown, int(step * 0.62), 220)
            d.text((xe + 22, yc), shown, font=fv, fill=(col if is_hl else c["text"]) + (255,), anchor="lm", stroke_width=2, stroke_fill=(0, 0, 0, 200))
            img.alpha_composite(lay)

    # ------------------------------------------------------------ scenes
    def draw_scene(self, img, k, lt):
        sc = self.scenes[k]; c = self.c; typ = sc.get("type", "text")
        y0, y1 = self.Y0, self.Y1; Hh = y1 - y0
        Y = lambda f: y0 + Hh * f
        big = 340 if not self.long else 230
        a0 = ease(lt / 0.25)
        if typ in ("hook", "title"):
            self.tx(img, sc.get("kicker", "") or sc.get("sub_top", ""), self.body, 56 if self.long else 64, c["muted"], self.CX, Y(0.08), a=a0)
            headline = sc.get("head") or sc.get("big", "")
            if typ == "title":
                self.tx(img, headline, self.head, 150 if self.long else 130, c["text"], self.CX, Y(0.32), a=a0, stroke=3)
                self.box(img, sc.get("big2", ""), 170, Y(0.62), a=ease((lt - 0.4) / 0.3), s=back((lt - 0.4) / 0.45))
                self.tx(img, sc.get("sub", ""), self.body, 46, c["text"], self.CX, Y(0.90), a=ease((lt - 0.8) / 0.4))
            else:
                self.box(img, headline, big, Y(0.40), a=a0, s=back(lt / 0.4), sub=sc.get("unit"))
                self.tx(img, sc.get("sub", ""), self.body, 50 if self.long else 60, c["text"], self.CX, Y(0.70), a=ease((lt - 0.4) / 0.3))
                if sc.get("stamp"):
                    self.tx(img, sc["stamp"], self.head, 110, c["acc2"], self.CX, Y(0.88), a=ease((lt - 0.8) / 0.2), stroke=3)
        elif typ == "stat":
            self.tx(img, sc.get("kicker", ""), self.head, 84 if self.long else 110, c["text"], self.CX, Y(0.10), a=a0)
            v = _num(sc.get("big", "")); shown = sc.get("big", "")
            e = ease((lt - 0.15) / 1.0)
            if v is not None and e < 1:
                shown = NUM.sub(str(int(round(v * e))), shown.replace(",", ""), count=1)
            self.box(img, shown, big, Y(0.42), a=ease((lt - 0.1) / 0.2), s=back((lt - 0.1) / 0.4), sub=sc.get("unit"))
            self.tx(img, sc.get("sub", ""), self.body, 46, c["muted"], self.CX, Y(0.78), a=ease((lt - 0.9) / 0.3))
        elif typ in ("rows", "bars"):
            self.bars(img, sc.get("title", ""), sc.get("rows") or sc.get("bars") or [], sc.get("hl", -1), lt, Y(0.02), y1)
        elif typ == "versus":
            l = sc.get("left") or ["", ""]; r = sc.get("right") or ["", ""]
            self.bars(img, sc.get("title", "MUKABLA"), [l[:2], r[:2]], -1, lt, Y(0.08), Y(0.62))
            self.tx(img, sc.get("note", "").upper(), self.body, 46, c["muted"], self.CX, Y(0.80), a=ease((lt - 1.0) / 0.3))
        elif typ == "rank":
            self.tx(img, sc.get("kicker", "NUMBER"), self.body, 54, c["muted"], self.CX, Y(0.10), a=a0)
            self.box(img, f"#{sc.get('n', '')}", 300 if not self.long else 260, Y(0.38), a=a0, s=back(lt / 0.4))
            self.tx(img, sc.get("title", ""), self.head, 110 if self.long else 100, c["text"], self.CX, Y(0.70), a=ease((lt - 0.3) / 0.3), stroke=2)
            self.tx(img, sc.get("sub", ""), self.body, 44, c["muted"], self.CX, Y(0.86), a=ease((lt - 0.6) / 0.3))
        elif typ == "cta":
            self.tx(img, sc.get("question", ""), self.head, 130, c["text"], self.CX, Y(0.20), a=a0, stroke=3)
            for i, o in enumerate(sc.get("options", [])[:3]):
                q = ease((lt - 0.4 - i * 0.25) / 0.3)
                if q <= 0:
                    continue
                f = self.body(60); tw = f.getlength(o); yc = Y(0.45) + i * 140
                cx = self.CX if self.look["align"] == "c" else self.X0 + tw / 2 + 40
                lay = Image.new("RGBA", img.size); d = ImageDraw.Draw(lay)
                d.rounded_rectangle((cx - tw / 2 - 40, yc - 52, cx + tw / 2 + 40, yc + 52), 18, fill=(c["acc"] if i == 0 else c["acc2"]) + (int(255 * q),))
                d.text((cx, yc), o, font=f, fill=(24, 8, 4, int(255 * q)), anchor="mm")
                img.alpha_composite(lay)
            self.tx(img, sc.get("footer", "COMMENT KARO"), self.head, 70, c["acc"], self.CX, Y(0.92), a=ease((lt - 1.0) / 0.3))
        elif typ == "names":   # squad list (4 Dec 2026): 2 columns, up to 18 names, tagged (C)/(VC)/NEW
            self.tx(img, sc.get("head", ""), self.head, 110 if not self.long else 100, c["acc"], self.CX, Y(0.05), a=a0, stroke=3)
            names = sc.get("names", [])[:18]; hl = set(sc.get("hl", []))
            rows = (len(names) + 1) // 2; step = min(92, (Hh * 0.86) / max(1, rows))
            colw = (self.X1 - self.X0) / 2
            for i, nm in enumerate(names):
                q = ease((lt - 0.2 - i * 0.07) / 0.25)
                if q <= 0:
                    continue
                col, row = i % 2, i // 2
                x = self.X0 + col * colw + 10; y = Y(0.14) + row * step + step / 2
                self.tx(img, str(nm).upper(), self.body, 44 if not self.long else 40, c["acc2"] if i in hl else c["text"],
                        x, y, a=q, maxw=colw - 20, anchor="lm")
        else:   # text
            self.tx(img, sc.get("head", ""), self.head, 150 if not self.long else 140, c["acc"], self.CX, Y(0.25), a=a0, stroke=3)
            for i, line in enumerate(sc.get("body", [])[:4]):
                self.tx(img, str(line).upper(), self.body, 52, c["text"], self.CX, Y(0.48) + i * 90, a=ease((lt - 0.3 - i * 0.25) / 0.3))

    # ------------------------------------------------------------ frames
    ANIM = 1.6

    def scene_img(self, k, lt):
        img = self.bg.copy()
        self.draw_cutout(img, k, lt)
        # entry slide: whole content layer slides 60 px and fades in
        self.draw_scene(img, k, lt)
        return img

    def frame_iter(self):
        cache = {}
        for n in range(self.nf):
            t = n / self.fps
            k = max(i for i in range(len(self.scenes)) if self.sc0[i] <= t)
            lt = t - self.sc0[k]
            if lt >= self.ANIM:
                if k not in cache:
                    cache.clear(); cache[k] = np.asarray(self.scene_img(k, self.ANIM + 1.0).convert("RGB")).copy()
                arr = cache[k].copy()
            else:
                arr = np.asarray(self.scene_img(k, lt).convert("RGB")).copy()
                if k > 0 and lt < 0.12:      # quick flash cut
                    arr = np.clip(arr.astype(np.int16) + int(90 * (1 - lt / 0.12)), 0, 255).astype(np.uint8)
            if t < 0.45:   # brand intro sting (fx_sting plug-in); never allowed to break a render
                try:
                    from . import fx_sting
                    arr = fx_sting.apply(arr, t, str(self.spec.get("id") or self.spec.get("title") or "x"), self.c["acc"], os.path.join(FONT_DIR, "Anton-Regular.ttf"))
                    arr = np.ascontiguousarray(arr)
                except Exception as e:
                    log("sting skipped: %s" % e)
            arr = self._motion(arr, k, lt)
            x = int(self.W * min(1.0, t / self.total))
            arr[self.bar_y - 6:self.bar_y + 6, :x] = self.c["acc"]
            yield arr

    def _motion(self, arr, k, lt):
        """Camera motion (owner 19 Dec 2026, motion-graphics upgrade): slow push-in on every scene plus a short
        punch-in when a hook/stat number lands. Off with env AP_MOTION=off."""
        if os.environ.get("AP_MOTION", "").lower() == "off":
            return arr
        dur = max(0.5, self.sc1[k] - self.sc0[k])
        z = 1.0 + 0.035 * min(1.0, lt / dur)
        if self.scenes[k].get("type") in ("hook", "stat") and 0.1 < lt < 0.45:
            z += 0.025 * math.sin(math.pi * (lt - 0.1) / 0.35)
        if z <= 1.001:
            return arr
        W, H = self.W, self.H
        cw, ch = W / z, H / z
        x0, y0 = (W - cw) / 2, (H - ch) * 0.45
        im = Image.fromarray(arr).resize((W, H), Image.BILINEAR, box=(x0, y0, x0 + cw, y0 + ch))
        return np.array(im)

    def events(self):
        ev = [("impact", 0.0), ("subdrop", 0.0)]
        for k, sc in enumerate(self.scenes):
            t0 = self.sc0[k]; typ = sc.get("type")
            if k > 0:
                ev.append(("whoosh", t0 - 0.08))
            if typ in ("stat", "hook", "rank"):
                ev.append(("impact", t0 + 0.12))
            if typ in ("rows", "bars", "versus"):
                ev += [("pop", t0 + 0.25 + i * 0.22) for i in range(min(6, len(sc.get("rows") or sc.get("bars") or [1, 2])))]
            if typ == "stat":
                ev.append(("ding", t0 + 1.2))
        return [(n, round(max(0.0, t - 0.03), 3)) for n, t in ev if t < self.total - 0.3]


def render_video(r, audio_wav, out_mp4):
    os.makedirs(os.path.dirname(out_mp4), exist_ok=True)
    tmp = out_mp4 + ".v.mp4"
    p = subprocess.Popen(["ffmpeg", "-y", "-loglevel", "error", "-f", "rawvideo", "-pix_fmt", "rgb24", "-s", f"{r.W}x{r.H}",
                          "-r", str(r.fps), "-i", "-", "-c:v", "libx264", "-preset", "veryfast", "-crf", "21", "-tune", "animation",
                          "-pix_fmt", "yuv420p", tmp], stdin=subprocess.PIPE)
    for arr in r.frame_iter():
        p.stdin.write(arr.tobytes())
    p.stdin.close()
    if p.wait() != 0:
        raise RuntimeError("ffmpeg encode failed")
    subprocess.run(["ffmpeg", "-y", "-loglevel", "error", "-i", tmp, "-i", audio_wav, "-map", "0:v", "-map", "1:a",
                    "-c:v", "copy", "-c:a", "aac", "-b:a", "192k", "-ar", "48000", "-shortest", "-movflags", "+faststart", out_mp4], check=True)
    os.remove(tmp)
    return out_mp4
