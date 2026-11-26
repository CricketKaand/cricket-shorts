"""Data-driven Shorts renderer: video spec + voice timing -> 1080x1920 MP4.

Reuses kit/style_kit.py (read-only) for themes, fonts, backgrounds, transitions and
key-beat captions, and adds photo motion-graphics treatments (PHOTO_FX) so every
video looks different from the one before it.

Scene types (one per voice line):
  hook   : kicker, big, sub, stamp     -> frame 0 already shows the payoff number
  stat   : kicker, big, unit, sub      -> count-up + zoom punch
  rows   : title, rows [[label, value]], hl (index to highlight)
  versus : left [name, value], right [name, value], note
  text   : head, body (list of short lines)
  cta    : question, options (list)
Optional per scene: photo (index into spec photos), caption ("hook"|"stat"|"punchline"),
cap (Roman Hinglish caption text, *word* = highlight).
"""
import math, os, random, re, subprocess, sys
import numpy as np
from PIL import Image, ImageDraw, ImageFilter, ImageOps, ImageEnhance

from . import config as C
from .util import log

sys.path.insert(0, C.ROOT)
from kit.style_kit import Look, out_back, out_cubic, out_expo, clamp, in_out_cubic   # noqa: E402

W, H, FPS = C.W, C.H, C.FPS
SX0, SX1, SY0, SY1 = 70, 900, 250, 1460        # safe zone (Shorts UI covers right rail + bottom)
CX = (SX0 + SX1) // 2
MAXW = SX1 - SX0 - 30
TR = 0.22                                        # transition half-window (s)
PHOTO_FX = ["cutout_parallax", "shape_mask", "split_screen", "duotone_frame"]
NUM = re.compile(r"^(\d[\d,]*)(.*)$")


def pick_photo_fx(history, seed):
    """Different photo treatment from the previous video."""
    last = history[-1].get("photo_fx") if history else None
    opts = [f for f in PHOTO_FX if f != last]
    return random.Random(seed).choice(opts)


# ------------------------------------------------------------------ photo prep
def _grade(im, c, strength=0.35):
    """Contrast/saturation tweak + duotone tint toward the theme + vignette."""
    im = ImageEnhance.Contrast(im.convert("RGB")).enhance(1.18)
    im = ImageEnhance.Color(im).enhance(0.85)
    g = np.asarray(ImageOps.grayscale(im), np.float32)[..., None] / 255.0
    lo, hi = np.array(c["bg1"], np.float32), np.array(c["acc"], np.float32) * 0.6 + 255 * 0.4
    duo = lo * (1 - g) + hi * g
    a = np.asarray(im, np.float32)
    out = a * (1 - strength) + duo * strength
    h, w = out.shape[:2]
    yy, xx = np.mgrid[0:h, 0:w].astype(np.float32)
    v = 1 - 0.45 * np.clip(((xx / w - .5) ** 2 + (yy / h - .5) ** 2) * 2.2, 0, 1)
    return Image.fromarray(np.clip(out * v[..., None], 0, 255).astype(np.uint8))


class PhotoAsset:
    def __init__(self, p, c, want_cutout):
        im = Image.open(p["path"]).convert("RGB")
        im.thumbnail((1800, 1800))
        self.meta = p
        self.graded = _grade(im, c)
        # blurred, darkened fill used behind cut-outs (never the untouched photo full-screen)
        fill = ImageOps.fit(self.graded, (W // 4, H // 4), Image.BILINEAR).filter(ImageFilter.GaussianBlur(6))
        self.fill = ImageEnhance.Brightness(fill.resize((W + 160, H + 160), Image.BILINEAR)).enhance(0.45).convert("RGBA")
        self.cut = None
        if want_cutout:
            from .photos import cutout
            cut = cutout(p)
            if cut is not None:
                bb = cut.split()[3].getbbox()
                cut = cut.crop(bb) if bb else cut
                rgb = _grade(cut.convert("RGB"), c, 0.2).convert("RGBA"); rgb.putalpha(cut.split()[3])
                self.cut = rgb


def _kenburns(im, box_w, box_h, p, zoom=(1.0, 1.14), pan=(0.0, 0.06)):
    """Crop+resize so the photo slowly zooms/pans inside a box_w x box_h window."""
    z = zoom[0] + (zoom[1] - zoom[0]) * p
    iw, ih = im.size
    scale = max(box_w / iw, box_h / ih) * z
    cw, ch = box_w / scale, box_h / scale
    cx = iw / 2 + (pan[0] + (pan[1] - pan[0]) * p) * iw
    cy = ih * 0.42
    x0 = min(max(0, cx - cw / 2), iw - cw); y0 = min(max(0, cy - ch / 2), ih - ch)
    return im.crop((int(x0), int(y0), int(x0 + cw), int(y0 + ch))).resize((box_w, box_h), Image.BILINEAR)


def _glow_edge(mask, color, radius=18, alpha=200):
    g = mask.filter(ImageFilter.MaxFilter(9)).filter(ImageFilter.GaussianBlur(radius))
    lay = Image.new("RGBA", mask.size, color + (0,))
    lay.putalpha(g.point(lambda v: min(255, int(v * alpha / 255 * 1.6))))
    return lay


# ------------------------------------------------------------------ renderer
class Renderer:
    def __init__(self, spec, timing, style, photo_fx, photos, seed=0):
        self.spec, self.style, self.fx = spec, style, photo_fx
        st = dict(style); st["caption_pos"] = "lower_third"      # captions stay clear of content bands
        if st.get("caption") not in ("pop_bounce", "slide_mask", "typewriter", "underline_sweep"):
            st["caption"] = "pop_bounce"
        self.look = Look(st, seed=seed); self.c = self.look.c
        self.scenes = spec["scenes"]
        self.starts, self.durs, self.total = timing["starts"], timing["durs"], timing["total"]
        n = len(self.scenes)
        self.sc0 = [0.0] + [s - 0.12 for s in self.starts[1:n]]
        self.sc1 = self.sc0[1:] + [self.total]
        self.nf = int(round(self.total * FPS))
        self.align = "l" if style.get("layout") == "split_left" else "c"
        self.cards = style.get("layout") == "card_stack"
        self.photos = [PhotoAsset(p, self.c, photo_fx == "cutout_parallax") for p in photos]
        self.stamp_t = self.durs[0] * 0.62
        self._logo = None
        if os.path.exists(C.LOGO):
            lg = Image.open(C.LOGO).convert("RGBA").resize((86, 86), Image.LANCZOS)
            m = Image.new("L", (86, 86), 0); ImageDraw.Draw(m).ellipse((0, 0, 85, 85), fill=255)
            lg.putalpha(m); self._logo = lg
        rng = np.random.default_rng(seed + 3)
        leak = Image.new("RGB", (W // 8, H // 8))
        d = ImageDraw.Draw(leak)
        for _ in range(5):
            x, y, r = rng.uniform(0, W // 8), rng.uniform(0, H // 8), rng.uniform(20, 60)
            col = tuple(int(v) for v in (np.array(self.c["acc"]) * 0.8 + np.array([255, 120, 40]) * 0.2))
            d.ellipse((x - r, y - r, x + r, y + r), fill=col)
        self.leak = np.asarray(leak.filter(ImageFilter.GaussianBlur(14)).resize((W, H), Image.BILINEAR), np.float32)

    # -------------------------------------------------------------- text helpers
    def fit(self, role, txt, size, maxw=MAXW):
        while size > 22:
            f = self.look.font(role, size)
            if f.getlength(txt) <= maxw:
                return f
            size -= 4
        return self.look.font(role, size)

    def text(self, img, txt, role, size, fill, x, y, s=1.0, a=1.0, stroke=0, glow=None, align=None, maxw=MAXW):
        if s <= 0.03 or a <= 0.02 or not txt:
            return
        align = align or self.align
        f = self.fit(role, txt, max(10, int(size * s)), int(maxw * max(s, 0.3)))
        d = ImageDraw.Draw(img)
        anchor = "mm" if align == "c" else "lm"
        xx = x if align == "c" else SX0 + 10
        col = tuple(fill[:3]) + (int(255 * a),)
        if glow:
            gl = Image.new("RGBA", (W, H)); gd = ImageDraw.Draw(gl)
            gd.text((xx, y), txt, font=f, fill=tuple(glow) + (int(200 * a),), anchor=anchor, stroke_width=stroke + 6)
            img.alpha_composite(gl.filter(ImageFilter.GaussianBlur(14)))
        d.text((xx, y), txt, font=f, fill=col, anchor=anchor, stroke_width=stroke, stroke_fill=tuple(self.c["ink"]) + (int(255 * a),))

    def card(self, img, box, outline=None, a=1.0, fill=None):
        if a <= 0.02:
            return
        x0, y0, x1, y1 = box
        lay = Image.new("RGBA", (W, H)); d = ImageDraw.Draw(lay)
        d.rounded_rectangle((x0, y0 + 8, x1, y1 + 8), 28, fill=(0, 0, 0, int(110 * a)))
        f = fill or tuple(self.c["ink"])
        d.rounded_rectangle(box, 28, fill=f + (int(215 * a),), outline=tuple(outline or self.c["acc2"]) + (int(255 * a),), width=4)
        img.alpha_composite(lay)

    @staticmethod
    def pop(lt, t0, d=0.38):
        return out_back((lt - t0) / d) if lt >= t0 else 0.0

    @staticmethod
    def fade(lt, t0, d=0.18):
        return clamp((lt - t0) / d)

    @staticmethod
    def count(txt, lt, t0, d):
        """'176/7' counts 0->176 then shows '176/7'. Non-numeric text returned as is."""
        m = NUM.match(txt.replace(",", ""))
        if not m or lt >= t0 + d:
            return txt
        n = int(m.group(1)); v = int(round(n * out_expo((lt - t0) / d))) if lt > t0 else 0
        return f"{v}"

    # -------------------------------------------------------------- photo layer
    def photo_band(self, k):
        """Vertical band left for text when scene k shows a photo."""
        sc = self.scenes[k]
        if sc.get("photo") is None or sc["photo"] >= len(self.photos):
            return (SY0 + 60, SY1 - 120)
        if self.fx == "cutout_parallax" and self.photos[sc["photo"]].cut is not None:
            return (SY0 + 40, 900)
        if self.fx == "split_screen":
            return (900, SY1 - 110)
        return (SY0 + 40, 820)

    def draw_photo(self, img, k, lt, d):
        sc = self.scenes[k]
        i = sc.get("photo")
        if i is None or i >= len(self.photos):
            return None
        ph = self.photos[i]; p = clamp(lt / max(d, 0.1)); c = self.c
        fx = self.fx if not (self.fx == "cutout_parallax" and ph.cut is None) else "shape_mask"
        if fx == "cutout_parallax":
            ox = int(80 + 60 * p); oy = int(80 + 30 * math.sin(lt * 0.8))
            img.alpha_composite(ph.fill.crop((ox, oy, ox + W, oy + H)))
            return ("cut", ph, p)          # subject drawn after the big text (text-behind-player)
        if fx == "shape_mask":
            q = out_back(lt / 0.5, 1.2); size = int(600 * max(q, 0.01))
            if size < 20:
                return None
            cy = 1080
            photo = _kenburns(ph.graded, size, size, p)
            m = Image.new("L", (size, size), 0); md = ImageDraw.Draw(m)
            shape = self.style.get("background", "") in ("grid_scan", "halftone_dots")
            if shape:      # hexagon
                r = size / 2; md.polygon([(r + r * math.cos(math.pi / 3 * j + math.pi / 6), r + r * math.sin(math.pi / 3 * j + math.pi / 6)) for j in range(6)], fill=255)
            else:
                md.ellipse((0, 0, size - 1, size - 1), fill=255)
            lay = Image.new("RGBA", (W, H))
            ring = Image.new("L", (size + 80, size + 80), 0); ImageDraw.Draw(ring).paste(m, (40, 40))
            lay.alpha_composite(_glow_edge(ring, c["acc"]), (CX - size // 2 - 40, cy - size // 2 - 40))
            ph_rgba = photo.convert("RGBA"); ph_rgba.putalpha(m)
            lay.alpha_composite(ph_rgba, (CX - size // 2, cy - size // 2))
            dd = ImageDraw.Draw(lay)
            a0 = (lt * 90) % 360
            dd.arc((CX - size // 2 - 22, cy - size // 2 - 22, CX + size // 2 + 22, cy + size // 2 + 22), a0, a0 + 250, fill=c["acc2"] + (255,), width=8)
            img.alpha_composite(lay)
            return None
        if fx == "split_screen":
            e = out_cubic(lt / 0.45); bh = 620
            photo = _kenburns(ph.graded, W, bh, p, pan=(-0.04, 0.04)).convert("RGBA")
            m = Image.new("L", (W, bh), 0)
            ImageDraw.Draw(m).polygon([(0, 0), (W, 0), (W, bh - 110), (0, bh)], fill=255)
            photo.putalpha(m)
            x = int(-W * (1 - e))
            img.alpha_composite(photo, (x, SY0 + 10))
            dd = ImageDraw.Draw(img)
            dd.line([(x, SY0 + 10 + bh), (x + W, SY0 + 10 + bh - 110)], fill=c["acc"] + (255,), width=10)
            return None
        # duotone_frame: tilted rounded frame with glow edge
        q = out_cubic(lt / 0.4); fw, fh = 820, 600
        photo = _kenburns(ph.graded, fw, fh, p).convert("RGBA")
        m = Image.new("L", (fw, fh), 0); ImageDraw.Draw(m).rounded_rectangle((0, 0, fw - 1, fh - 1), 40, fill=255)
        photo.putalpha(m)
        tile = Image.new("RGBA", (fw + 80, fh + 80)); tile.alpha_composite(_glow_edge(self._pad_mask(m, 40), c["acc2"]))
        tile.alpha_composite(photo, (40, 40))
        ang = -4 + 2 * math.sin(lt * 0.6)
        tile = tile.rotate(ang, Image.BICUBIC, expand=True)
        y = int(880 + (1 - q) * 500)
        img.alpha_composite(tile, (CX - tile.width // 2, y))
        return None

    @staticmethod
    def _pad_mask(m, pad):
        out = Image.new("L", (m.width + 2 * pad, m.height + 2 * pad), 0); out.paste(m, (pad, pad)); return out

    def draw_cutout(self, img, ph, p, lt):
        cut = ph.cut; th = 1020
        s = th / cut.height * (1.0 + 0.06 * p)
        cw, chh = int(cut.width * s), int(cut.height * s)
        if cw > W * 1.05:
            s = W * 1.05 / cut.width; cw, chh = int(cut.width * s), int(cut.height * s)
        sub = cut.resize((cw, chh), Image.BILINEAR)
        rise = 1 - out_cubic(lt / 0.5)
        x = CX - cw // 2 + int(30 * (p - 0.5)); y = SY1 - 60 - chh + int(160 * rise)
        img.alpha_composite(_glow_edge(sub.split()[3], self.c["acc"], 14, 170), (x, y))
        img.alpha_composite(sub, (x, y))

    # -------------------------------------------------------------- scenes
    def draw_scene(self, img, k, lt, d):
        sc = self.scenes[k]; c = self.c
        y0, y1 = self.photo_band(k); bh = y1 - y0
        Y = lambda f: y0 + bh * f
        typ = sc.get("type", "text")
        cut = self.draw_photo(img, k, lt, d)
        if typ == "hook":
            s = 1.0 + 0.06 * (1 - out_cubic(lt / 0.3))
            self.text(img, sc.get("kicker", ""), "label", 62, c["muted"], CX, Y(0.10), s=s)
            self.text(img, sc.get("big", ""), "head", 300, c["acc"], CX, Y(0.40), s=s, stroke=6, glow=c["acc"])
            self.text(img, sc.get("sub", ""), "body", 46, c["text"], CX, Y(0.66), s=s, stroke=2)
            if sc.get("stamp"):
                q = self.pop(lt, self.stamp_t, 0.32)
                sh = 14 * math.sin(lt * 70) * math.exp(-max(0, lt - self.stamp_t) * 8) if lt > self.stamp_t else 0
                lay = Image.new("RGBA", (W, H))
                self.text(lay, sc["stamp"], "head", 120, c["acc2"], CX + sh, Y(0.86), s=q, stroke=6)
                img.alpha_composite(lay)
        elif typ == "stat":
            q = self.pop(lt, 0.0)
            self.text(img, sc.get("kicker", ""), "label", 64, c["muted"], CX, Y(0.10), s=q)
            big = self.count(sc.get("big", ""), lt, 0.25, 1.3)
            self.text(img, big, "head", 280, c["acc"], CX, Y(0.42), s=self.pop(lt, 0.15), stroke=6, glow=c["acc"] if big == sc.get("big") else None)
            self.text(img, sc.get("unit", ""), "label", 78, c["text"], CX, Y(0.66), a=self.fade(lt, 0.5))
            self.text(img, sc.get("sub", ""), "body", 42, c["muted"], CX, Y(0.84), a=self.fade(lt, 1.2), maxw=MAXW)
        elif typ == "rows":
            self.text(img, sc.get("title", ""), "label", 70, c["text"], CX, Y(0.08), s=self.pop(lt, 0.0))
            rows = sc.get("rows", [])[:4]; n = max(1, len(rows)); step = min(170, (bh * 0.82) / n)
            for i, (lab, val) in enumerate(rows):
                e = out_cubic((lt - 0.35 - i * 0.32) / 0.35)
                if e <= 0:
                    continue
                yc = Y(0.22) + i * step + step / 2; xo = (1 - e) * (700 if i % 2 else -700)
                hl = i == sc.get("hl", -1)
                lay = Image.new("RGBA", (W, H))
                self.card(lay, (SX0 + 10 + xo, yc - step * 0.42, SX1 - 10 + xo, yc + step * 0.42), outline=c["acc"] if hl else c["acc2"])
                f = self.fit("body", lab, 44, 470)
                ImageDraw.Draw(lay).text((SX0 + 40 + xo, yc), lab, font=f, fill=c["text"] + (255,), anchor="lm")
                fv = self.fit("head", str(val), 84, 300)
                ImageDraw.Draw(lay).text((SX1 - 40 + xo, yc), str(val), font=fv, fill=(c["acc"] if hl else c["text"]) + (255,), anchor="rm", stroke_width=2, stroke_fill=c["ink"])
                img.alpha_composite(lay)
        elif typ == "versus":
            for j, side in enumerate(("left", "right")):
                nm, val = (sc.get(side) or ["", ""])[:2]
                e = out_cubic((lt - 0.1 - j * 0.35) / 0.4)
                if e <= 0:
                    continue
                xo = (1 - e) * (-600 if j == 0 else 600)
                x0 = SX0 + 10 + j * ((SX1 - SX0) // 2 + 5) + xo; x1 = x0 + (SX1 - SX0) // 2 - 25
                lay = Image.new("RGBA", (W, H))
                self.card(lay, (x0, Y(0.12), x1, Y(0.70)), outline=c["acc"] if j == 0 else c["acc2"])
                self.text(lay, nm, "label", 52, c["muted"], (x0 + x1) / 2, Y(0.24), align="c", maxw=x1 - x0 - 30)
                self.text(lay, str(val), "head", 150, c["acc"] if j == 0 else c["acc2"], (x0 + x1) / 2, Y(0.46), align="c", maxw=x1 - x0 - 30, stroke=4)
                img.alpha_composite(lay)
            self.text(img, "VS", "head", 90, c["text"], CX, Y(0.42), s=self.pop(lt, 0.5), stroke=6, align="c")
            self.text(img, sc.get("note", ""), "body", 44, c["text"], CX, Y(0.86), a=self.fade(lt, 1.0))
        elif typ == "cta":
            self.text(img, sc.get("question", ""), "head", 120, c["text"], CX, Y(0.22), s=self.pop(lt, 0.0), stroke=6, glow=c["acc2"])
            opts = sc.get("options", [])[:3]
            for i, o in enumerate(opts):
                q = self.pop(lt, 0.5 + i * 0.3)
                if q <= 0:
                    continue
                yc = Y(0.45) + i * 120
                lay = Image.new("RGBA", (W, H)); dd = ImageDraw.Draw(lay)
                f = self.fit("label", o, int(60 * q), 600); tw = f.getlength(o)
                dd.rounded_rectangle((CX - tw / 2 - 40, yc - 50 * q, CX + tw / 2 + 40, yc + 50 * q), 40, fill=(c["acc"] if i == 0 else c["acc2"]) + (255,))
                dd.text((CX, yc), o, font=f, fill=c["ink"] + (255,), anchor="mm")
                img.alpha_composite(lay)
            self.text(img, sc.get("footer", "COMMENT KARO"), "body", 50, c["text"], CX, Y(0.92), s=self.pop(lt, 0.6 + 0.3 * len(opts)), stroke=3)
        else:   # text
            self.text(img, sc.get("head", ""), "head", 150, c["acc"], CX, Y(0.22), s=self.pop(lt, 0.0), stroke=5, glow=c["acc"])
            for i, line in enumerate(sc.get("body", [])[:4]):
                self.text(img, line, "body", 50, c["text"], CX, Y(0.45) + i * 85, a=self.fade(lt, 0.4 + i * 0.35), stroke=2)
        if cut:
            self.draw_cutout(img, cut[1], cut[2], lt)

    # -------------------------------------------------------------- frame
    def brand(self, img):
        if self._logo:
            img.alpha_composite(self._logo, (SX0, 150))
        ImageDraw.Draw(img).text((SX0 + 100, 193), "CRICKET KAAND", font=self.look.font("label", 40), fill=(255, 255, 255, 215), anchor="lm")
        b = self.spec.get("badge", "")
        if b:
            f = self.look.font("body", 30); tw = f.getlength(b); d = ImageDraw.Draw(img)
            d.rounded_rectangle((SX1 - tw - 40, 170, SX1, 216), 22, fill=self.c["acc"] + (235,))
            d.text((SX1 - tw / 2 - 20, 193), b, font=f, fill=self.c["ink"] + (255,), anchor="mm")

    def scene_at(self, t):
        return max(i for i in range(len(self.scenes)) if self.sc0[i] <= t)

    def compose(self, k, lt):
        """Full RGBA frame of scene k at local time lt (no transition)."""
        d = self.sc1[k] - self.sc0[k]
        img = self.look.background(self.sc0[k] + lt)
        self.draw_scene(img, k, lt, d)
        sc = self.scenes[k]
        # zoom punch on key stats
        if sc.get("type") == "stat" and 0.15 < lt < 0.45:
            z = 1 + 0.06 * (1 - out_cubic((lt - 0.15) / 0.3))
            zw, zh = int(W * z), int(H * z)
            img = img.resize((zw, zh), Image.BILINEAR).crop(((zw - W) // 2, (zh - H) // 2, (zw - W) // 2 + W, (zh - H) // 2 + H))
        if sc.get("caption") and sc.get("cap"):
            self.look.caption(img, sc["cap"], lt - 0.1, kind=sc["caption"], dur=min(2.2, max(1.2, d - 0.3)))
        self.brand(img)
        return img

    def frame(self, n):
        t = n / FPS; k = self.scene_at(t); lt = t - self.sc0[k]
        if k > 0 and lt < TR:                       # incoming half of a cut
            a = self.compose(k - 1, self.sc1[k - 1] - self.sc0[k - 1] - 0.01)
            b = self.compose(k, lt)
            img = self.look.transition(a, b, 0.5 + 0.5 * lt / TR)
        elif k < len(self.scenes) - 1 and self.sc1[k] - t < TR:   # outgoing half
            a = self.compose(k, lt)
            b = self.compose(k + 1, 0.0)
            img = self.look.transition(a, b, 0.5 * (1 - (self.sc1[k] - t) / TR))
        else:
            img = self.compose(k, lt)
        arr = np.asarray(img.convert("RGB"), np.float32)
        lk = 0.0
        if k == 0 and lt < 0.7:
            lk = 0.55 * (1 - lt / 0.7)
        elif self.scenes[k].get("type") == "stat" and lt < 0.5:
            lk = 0.35 * (1 - lt / 0.5)
        if lk > 0:
            arr = arr + self.leak * lk
        return np.clip(arr, 0, 255).astype(np.uint8)

    # -------------------------------------------------------------- audio events
    def events(self):
        ev = [("impact", 0.0), ("subdrop", 0.0)]
        cut = self.look.cut_sfx()
        for k, sc in enumerate(self.scenes):
            t0 = self.sc0[k]; typ = sc.get("type")
            if k > 0:
                ev.append((cut, t0 - 0.08))
            if typ == "hook" and sc.get("stamp"):
                ev.append(("impact", self.stamp_t))
            if typ == "stat":
                ev.append(("impact", t0 + 0.15))
                for j in range(1, 9):
                    ev.append(("tick", t0 + 0.25 + 1.3 * (-math.log2(1 - j / 9.0) / 10)))
                ev.append(("ding", t0 + 1.55))
            if typ == "rows":
                ev += [("pop", t0 + 0.35 + i * 0.32) for i in range(len(sc.get("rows", [])[:4]))]
            if typ == "versus":
                ev += [("whoosh", t0 + 0.1), ("whoosh", t0 + 0.45), ("hit", t0 + 0.5)]
            if typ == "cta":
                ev += [("pop", t0 + 0.5 + i * 0.3) for i in range(len(sc.get("options", [])[:3]))]
        if len(self.scenes) > 3:
            ev.append(("riser", max(0.5, self.sc0[-2] - 1.5)))
        return [(n, round(max(0.0, t - 0.03), 3)) for n, t in ev if t < self.total - 0.3]

    # -------------------------------------------------------------- encode
    def render_segment(self, a, b, path):
        p = subprocess.Popen(["ffmpeg", "-y", "-loglevel", "error", "-f", "rawvideo", "-pix_fmt", "rgb24", "-s", f"{W}x{H}",
                              "-r", str(FPS), "-i", "-", "-c:v", "libx264", "-preset", "veryfast", "-crf", "20",
                              "-pix_fmt", "yuv420p", path], stdin=subprocess.PIPE)
        for n in range(a, b):
            p.stdin.write(self.frame(n).tobytes())
        p.stdin.close()
        if p.wait() != 0:
            raise RuntimeError("ffmpeg segment failed")


_R = None
def _seg_worker(args):
    a, b, path = args
    _R.render_segment(a, b, path)
    return path


def render_video(renderer, audio_wav, out_mp4, procs=None):
    """Render all frames in parallel chunks, concat, mux audio."""
    global _R
    import multiprocessing as mp
    _R = renderer
    procs = procs or C.RENDER_PROCS
    os.makedirs(os.path.dirname(out_mp4), exist_ok=True)
    nf = renderer.nf; cuts = [nf * i // procs for i in range(procs + 1)]
    segs = [(cuts[i], cuts[i + 1], f"{out_mp4}.seg{i}.mp4") for i in range(procs)]
    if procs > 1:
        with mp.get_context("fork").Pool(procs) as pool:
            pool.map(_seg_worker, segs)
    else:
        for s in segs:
            _seg_worker(s)
    lst = out_mp4 + ".txt"
    with open(lst, "w") as f:
        for s in segs:
            f.write(f"file '{s[2]}'\n")
    subprocess.run(["ffmpeg", "-y", "-loglevel", "error", "-f", "concat", "-safe", "0", "-i", lst, "-i", audio_wav,
                    "-map", "0:v", "-map", "1:a", "-c:v", "copy", "-c:a", "aac", "-b:a", "192k", "-ar", "48000",
                    "-shortest", "-movflags", "+faststart", out_mp4], check=True)
    for s in segs:
        os.remove(s[2])
    os.remove(lst)
    return out_mp4
