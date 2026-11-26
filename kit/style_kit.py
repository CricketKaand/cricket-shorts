"""Cricket Kaand style kit: shared look pools + 7-day no-repeat picker.

Why: every Short used to be a hand-written render.py with one fixed look.
YouTube's "inauthentic / mass-produced" check looks for near-identical
uploads, so every video should pick a different combination of
theme + background + fonts + transition + caption style + music, and no full
combination may come back within 7 days. Consecutive videos must differ in
every single dimension.

Only free/open-source tools: Pillow, NumPy, ffmpeg. Fonts are SIL OFL.

Usage inside a per-short render.py:
    from kit.style_kit import pick_style, Look
    style = pick_style("2026-11-25_nz_series")      # records to history
    look = Look(style)                              # fonts/colours/bg/transitions/captions
    img  = look.background(t)                       # PIL RGBA frame
    img  = look.transition(prev_img, next_img, p)   # p 0..1 across the cut
    look.caption(img, "SIRF *2* BAAR", t_local, kind="stat")
"""
import json, math, os, random, datetime as dt
import numpy as np
from PIL import Image, ImageDraw, ImageFont, ImageFilter

W, H, FPS = 1080, 1920, 30
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
FONT_DIR = os.path.join(ROOT, "fonts")
HISTORY = os.path.join(ROOT, "kit", "style_history.json")

# --------------------------------------------------------------------------
# POOLS (grow these over time; each entry is one rotating option)
# --------------------------------------------------------------------------
# Colour themes: bg0 = centre glow, bg1 = edge, acc = main accent, acc2 = second
THEMES = {
    "midnight_teal": dict(bg0=(10, 60, 66), bg1=(4, 12, 18), acc=(255, 153, 51), acc2=(32, 214, 190), text=(255, 255, 255), muted=(150, 176, 186), ink=(8, 22, 28)),
    "royal_blue":    dict(bg0=(22, 48, 120), bg1=(6, 10, 34), acc=(255, 215, 0), acc2=(90, 170, 255), text=(255, 255, 255), muted=(160, 175, 215), ink=(6, 10, 34)),
    "crimson_night": dict(bg0=(110, 18, 30), bg1=(20, 4, 8), acc=(255, 230, 120), acc2=(255, 90, 90), text=(255, 255, 255), muted=(220, 160, 160), ink=(20, 4, 8)),
    "pitch_green":   dict(bg0=(18, 90, 52), bg1=(4, 20, 12), acc=(255, 255, 255), acc2=(190, 255, 90), text=(255, 255, 255), muted=(170, 210, 180), ink=(4, 20, 12)),
    "charcoal_lime": dict(bg0=(48, 52, 56), bg1=(12, 13, 15), acc=(200, 255, 0), acc2=(255, 255, 255), text=(255, 255, 255), muted=(160, 165, 170), ink=(12, 13, 15)),
    "violet_saffron":dict(bg0=(70, 30, 110), bg1=(14, 6, 26), acc=(255, 160, 40), acc2=(200, 140, 255), text=(255, 255, 255), muted=(190, 170, 215), ink=(14, 6, 26)),
}

# Font sets: head = giant numbers/hooks, label = chips/small caps, body = sub-lines
FONT_SETS = {
    "anton_mont":       dict(head="Anton-Regular.ttf", label="BebasNeue-Regular.ttf", body="Montserrat-Bold.ttf"),
    "bebas_poppins":    dict(head="BebasNeue-Regular.ttf", label="Poppins-ExtraBold.ttf", body="Montserrat-Regular.ttf"),
    "bungee_mont":      dict(head="Bungee-Regular.ttf", label="Montserrat-Bold.ttf", body="Montserrat-Regular.ttf"),
    "staatliches_pop":  dict(head="Staatliches-Regular.ttf", label="Poppins-ExtraBold.ttf", body="Montserrat-Bold.ttf"),
    "righteous_bebas":  dict(head="Righteous-Regular.ttf", label="BebasNeue-Regular.ttf", body="Montserrat-Bold.ttf"),
    "luckiest_mont":    dict(head="LuckiestGuy-Regular.ttf", label="Montserrat-Bold.ttf", body="Montserrat-Regular.ttf"),
}

BACKGROUNDS = ["radial_streaks", "grid_scan", "halftone_dots", "bokeh_drift", "diagonal_bands", "pitch_stripes"]
TRANSITIONS = ["flash_cut", "whip_pan", "zoom_punch", "slide_wipe", "rgb_glitch"]
# caption style = animation; position rotates separately
CAPTION_STYLES = ["pop_bounce", "slide_mask", "typewriter", "underline_sweep", "neon_glow"]
CAPTION_POS = ["upper_third", "center_low", "lower_third", "top_band"]
LAYOUTS = ["card_stack", "split_left", "centered_big"]
# Music bed recipes for tools/audio_mix.py (own numpy synthesis, no licensed music)
MUSIC = {
    "am_f_c_g_100": dict(bpm=100, chords=[(57, 60, 64), (53, 57, 60), (48, 52, 55), (55, 59, 62)]),
    "dm_bb_f_c_92": dict(bpm=92, chords=[(50, 53, 57), (46, 50, 53), (53, 57, 60), (48, 52, 55)]),
    "em_c_g_d_110": dict(bpm=110, chords=[(52, 55, 59), (48, 52, 55), (55, 59, 62), (50, 54, 57)]),
    "cm_ab_eb_bb_86": dict(bpm=86, chords=[(48, 51, 55), (44, 48, 51), (51, 55, 58), (46, 50, 53)]),
    "fm_db_ab_eb_120": dict(bpm=120, chords=[(53, 56, 60), (49, 53, 56), (56, 60, 63), (51, 55, 58)]),
}
# Which SFX goes on a cut, per transition (names match tools/audio_mix.py GEN)
TRANSITION_SFX = {"flash_cut": "impact", "whip_pan": "whoosh", "zoom_punch": "hit", "slide_wipe": "whoosh", "rgb_glitch": "tick"}

DIMS = ["theme", "fonts", "background", "transition", "caption", "caption_pos", "layout", "music"]
POOLS = dict(theme=list(THEMES), fonts=list(FONT_SETS), background=BACKGROUNDS, transition=TRANSITIONS,
             caption=CAPTION_STYLES, caption_pos=CAPTION_POS, layout=LAYOUTS, music=list(MUSIC))


# --------------------------------------------------------------------------
# PICKER: different from the last video in every dimension, full combo not
# seen in the last 7 days, and (theme, background) pair also not repeated.
# --------------------------------------------------------------------------
def _load_hist(path=HISTORY):
    try:
        return json.load(open(path))
    except Exception:
        return []

def pick_style(video_id, today=None, path=HISTORY, record=True, days=7):
    today = today or dt.date.today().isoformat()
    hist = _load_hist(path)
    cutoff = (dt.date.fromisoformat(today) - dt.timedelta(days=days)).isoformat()
    recent = [h for h in hist if h["date"] > cutoff]
    last = hist[-1]["style"] if hist else None
    for h in hist:                      # same video re-rendered -> keep its look
        if h["video"] == video_id:
            return h["style"]
    rng = random.Random(f"{video_id}:{today}")
    seen = {tuple(h["style"][d] for d in DIMS) for h in recent}
    seen_pairs = {(h["style"]["theme"], h["style"]["background"]) for h in recent}
    for _ in range(5000):
        s = {d: rng.choice(POOLS[d]) for d in DIMS}
        if last and any(s[d] == last.get(d) for d in DIMS):
            continue
        if tuple(s[d] for d in DIMS) in seen or (s["theme"], s["background"]) in seen_pairs:
            continue
        break
    if record:
        hist.append({"date": today, "video": video_id, "style": s})
        json.dump(hist[-200:], open(path, "w"), indent=1)
    return s


# --------------------------------------------------------------------------
# EASING (shared)
# --------------------------------------------------------------------------
def clamp(x): return max(0.0, min(1.0, x))
def out_cubic(x): x = clamp(x); return 1 - (1 - x) ** 3
def out_back(x, s=1.7): x = clamp(x); return 1 + (s + 1) * (x - 1) ** 3 + s * (x - 1) ** 2
def out_expo(x): x = clamp(x); return 1.0 if x >= 1 else 1 - 2 ** (-10 * x)
def in_out_cubic(x): x = clamp(x); return 4 * x ** 3 if x < .5 else 1 - (-2 * x + 2) ** 3 / 2


class Look:
    """Everything visual for one video, built from a picked style dict."""

    def __init__(self, style, seed=0):
        self.s = style
        self.c = THEMES[style["theme"]]
        self.fs = FONT_SETS[style["fonts"]]
        self._fc = {}
        self._rng = np.random.default_rng(seed)
        self._prep_bg()

    # ---------------- fonts ----------------
    def font(self, role, size):
        key = (role, size)
        if key not in self._fc:
            self._fc[key] = ImageFont.truetype(os.path.join(FONT_DIR, self.fs[role]), size)
        return self._fc[key]

    # ---------------- backgrounds (NumPy, precomputed base) ----------------
    def _prep_bg(self):
        yy = np.linspace(0, 1, H, dtype=np.float32)[:, None]; xx = np.linspace(0, 1, W, dtype=np.float32)[None, :]
        self.yy, self.xx = yy, xx
        r = np.sqrt((xx - .5) ** 2 + ((yy - .38) * 1.1) ** 2)
        k = np.clip(r * 1.6, 0, 1)[..., None]
        self.base = np.array(self.c["bg0"], np.float32) * (1 - k) + np.array(self.c["bg1"], np.float32) * k
        self.grain = [self._rng.normal(0, 4.5, (H // 2, W // 2)).astype(np.float32) for _ in range(6)]
        a2 = np.array(self.c["acc2"], np.float32) / 255.0
        self.tint = a2
        if self.s["background"] == "bokeh_drift":   # 18 soft circles with own drift
            self.bokeh = [(self._rng.uniform(0, W), self._rng.uniform(0, H), self._rng.uniform(40, 140),
                           self._rng.uniform(-30, 30), self._rng.uniform(-60, -20)) for _ in range(18)]

    def background(self, t):
        b, xx, yy = self.s["background"], self.xx, self.yy
        img = self.base.copy()
        if b == "radial_streaks":
            ph = ((xx + yy * .55) - t * .06) * 9.0
            img += (np.sin(ph * math.pi) ** 24 * 26.0)[..., None] * self.tint
        elif b == "grid_scan":
            gx = (np.abs(((xx * W) % 90) - 45) < 1.2).astype(np.float32)
            gy = (np.abs(((yy * H + t * 40) % 90) - 45) < 1.2).astype(np.float32)
            scan = np.exp(-((yy - ((t * .25) % 1.2 - .1)) * 18) ** 2)
            img += (np.maximum(gx, gy) * 18 + scan * 30)[..., None] * self.tint
        elif b == "halftone_dots":
            cell = 36.0
            cx = (xx * W) % cell - cell / 2; cy = (yy * H + t * 25) % cell - cell / 2
            rad = (2 + 9 * (1 - yy)) * (0.85 + .15 * math.sin(t * 2))
            img += ((cx ** 2 + cy ** 2) < rad ** 2).astype(np.float32)[..., None] * 22 * self.tint
        elif b == "diagonal_bands":
            ph = (xx - yy * .8 + t * .05) * 5
            img += ((np.sin(ph * 2 * math.pi) > .6).astype(np.float32) * 14)[..., None] * self.tint
        elif b == "pitch_stripes":   # mowed-grass style vertical bands, slow parallax
            ph = (xx * 6 + t * .04)
            img += ((np.floor(ph) % 2) * 10 + np.exp(-((yy - .5) * 3) ** 2) * 10)[..., None] * self.tint
        elif b == "bokeh_drift":
            pass  # drawn as PIL ellipses below (cheaper than numpy discs)
        g = np.kron(self.grain[int(t * 12) % 6], np.ones((2, 2), np.float32))
        out = Image.fromarray(np.clip(img + g[..., None], 0, 255).astype(np.uint8)).convert("RGBA")
        if b == "bokeh_drift":
            L = Image.new("RGBA", (W, H)); d = ImageDraw.Draw(L)
            col = tuple(int(v * 255) for v in self.tint)
            for x, y, r, vx, vy in self.bokeh:
                px = (x + vx * t) % W; py = (y + vy * t) % H
                d.ellipse((px - r, py - r, px + r, py + r), fill=col + (28,))
            out.alpha_composite(L.filter(ImageFilter.GaussianBlur(18)))
        return out

    # ---------------- transitions ----------------
    def transition(self, a, b, p):
        """Blend outgoing frame a -> incoming frame b; p goes 0..1 over the cut
        window (~6-8 frames). Returns RGBA."""
        name = self.s["transition"]
        p = clamp(p)
        if name == "whip_pan":
            return whip_pan(a, b, p)
        if name == "flash_cut":
            img = (a if p < .5 else b).copy()
            k = 1 - abs(p - .5) * 2
            img.alpha_composite(Image.new("RGBA", (W, H), (255, 255, 255, int(170 * k))))
            return img
        if name == "zoom_punch":
            src, z = (a, 1 + .35 * in_out_cubic(p * 2)) if p < .5 else (b, 1 + .35 * (1 - in_out_cubic((p - .5) * 2)))
            zw, zh = int(W * z), int(H * z)
            big = src.resize((zw, zh), Image.BILINEAR)
            return big.crop(((zw - W) // 2, (zh - H) // 2, (zw - W) // 2 + W, (zh - H) // 2 + H))
        if name == "slide_wipe":
            e = in_out_cubic(p); x = int(W * e)
            img = a.copy(); img.paste(b.crop((W - x, 0, W, H)), (0, 0))
            d = ImageDraw.Draw(img); d.rectangle((x - 14, 0, x, H), fill=self.c["acc"] + (255,))
            return img
        if name == "rgb_glitch":
            src = a if p < .5 else b
            k = 1 - abs(p - .5) * 2
            r, g, bl, al = src.split()
            off = int(28 * k)
            r = r.transform((W, H), Image.AFFINE, (1, 0, -off, 0, 1, 0))
            bl = bl.transform((W, H), Image.AFFINE, (1, 0, off, 0, 1, 0))
            img = Image.merge("RGBA", (r, g, bl, al))
            if k > .3:   # 3 horizontal tear slices
                rs = random.Random(int(p * 1000))
                for _ in range(3):
                    y0 = rs.randrange(0, H - 80); hh = rs.randrange(20, 80); dx = rs.randrange(-60, 60)
                    img.paste(img.crop((0, y0, W, y0 + hh)), (dx, y0))
            return img
        return b

    # ---------------- captions (KEY BEATS ONLY) ----------------
    def caption(self, img, text, t, kind="stat", dur=1.6):
        """Draw one key caption. `text` marks the highlight word with *stars*,
        e.g. "SIRF *2* BAAR". `kind` must be one of CAPTION_KINDS; any other
        line gets no caption (voice alone carries it)."""
        if kind not in CAPTION_KINDS or t < 0 or t > dur:
            return img
        draw_caption(img, text, t, dur, self.s["caption"], self.s["caption_pos"], self, kind)
        return img

    def cut_sfx(self):
        return TRANSITION_SFX[self.s["transition"]]


# Captions only on these beats (task rule: not on every line)
CAPTION_KINDS = {"hook", "stat", "punchline", "name"}
POS_Y = {"upper_third": 520, "center_low": 1180, "lower_third": 1420, "top_band": 330}


# --------------------------------------------------------------------------
# NEW 2026-11-25: whip-pan transition with directional motion blur
# Two frames slide sideways (ease in-out) while a box-filter blur along x,
# whose length follows the speed curve, smears them like a fast camera pan.
# Blur is done in NumPy with a cumulative-sum running mean (O(W) per row,
# independent of blur length) so it stays cheap on a 2-vCPU runner.
# --------------------------------------------------------------------------
def _hblur(arr, n):
    if n < 2:
        return arr
    pad = np.pad(arr, ((0, 0), (n, n), (0, 0)), mode="edge").astype(np.float32)
    cs = np.cumsum(pad, axis=1)
    out = (cs[:, n:] - cs[:, :-n]) / n
    s = (out.shape[1] - arr.shape[1]) // 2
    return out[:, s:s + arr.shape[1]]

def whip_pan(a, b, p, max_blur=140):
    e = in_out_cubic(p)
    speed = math.sin(math.pi * p)               # 0 at ends, 1 in the middle
    off = int(W * e)
    strip = Image.new("RGBA", (W * 2, H))
    strip.paste(a, (0, 0)); strip.paste(b, (W, 0))
    view = np.asarray(strip.crop((off, 0, off + W, H)))
    blurred = _hblur(view, int(max_blur * speed))
    return Image.fromarray(np.clip(blurred, 0, 255).astype(np.uint8), "RGBA")


def _split_marked(text):
    """'SIRF *2* BAAR' -> [('SIRF',False),('2',True),('BAAR',False)]"""
    out = []
    for w in text.split():
        hl = w.startswith("*") and w.endswith("*") and len(w) > 2
        out.append((w.strip("*"), hl))
    return out

def draw_caption(img, text, t, dur, style, pos, look, kind):
    c = look.c
    size = 96 if kind in ("hook", "stat") else 78
    f = look.font("head", size)
    words = _split_marked(text)
    d0 = ImageDraw.Draw(img)
    space = d0.textlength(" ", font=f)
    widths = [d0.textlength(w, font=f) for w, _ in words]
    total = sum(widths) + space * (len(words) - 1)
    x = W / 2 - total / 2; cy = POS_Y[pos]
    out_a = 1 - clamp((t - (dur - .2)) / .2)    # fade out last 0.2 s
    L = Image.new("RGBA", (W, H)); d = ImageDraw.Draw(L)
    for i, ((w, hl), ww) in enumerate(zip(words, widths)):
        lt = t - i * 0.07                          # word-by-word stagger, 2 frames
        fill = c["acc"] if hl else c["text"]
        if style == "pop_bounce":                  # 85% -> 110% -> 100% scale pop
            k = out_back(lt / .22)
            if lt <= 0: x += ww + space; continue
            sz = max(8, int(size * (.85 + .15 * k) * (1.08 if hl else 1)))
            fw = look.font("head", sz)
            if hl:
                pad = 14; bw = d.textlength(w, font=fw)
                d.rounded_rectangle((x + ww / 2 - bw / 2 - pad, cy - sz * .62, x + ww / 2 + bw / 2 + pad, cy + sz * .62), 16, fill=c["ink"] + (230,))
            d.text((x + ww / 2, cy), w, font=fw, fill=fill + (int(255 * out_a),), anchor="mm", stroke_width=5, stroke_fill=c["ink"])
        elif style == "slide_mask":                # rises out of an invisible line
            k = out_expo(lt / .3)
            if lt <= 0: x += ww + space; continue
            wl = Image.new("RGBA", (int(ww) + 20, size * 2)); wd = ImageDraw.Draw(wl)
            wd.text((10, size + (1 - k) * size * 1.1), w, font=f, fill=fill + (255,), anchor="lm", stroke_width=4, stroke_fill=c["ink"])
            m = Image.new("L", wl.size, 0); ImageDraw.Draw(m).rectangle((0, 0, wl.size[0], int(size * 1.62)), fill=int(255 * out_a))
            L.paste(wl, (int(x) - 10, int(cy - size)), m)
        elif style == "typewriter":                # characters appear, accent cursor
            n = int(clamp(t / (.035 * max(1, len(text)))) * 999)
            shown = w[:max(0, n - sum(len(q) + 1 for q, _ in words[:i]))]
            d.text((x, cy), shown, font=f, fill=fill + (int(255 * out_a),), anchor="lm", stroke_width=4, stroke_fill=c["ink"])
            if shown and len(shown) < len(w):
                cx = x + d.textlength(shown, font=f) + 6
                d.rectangle((cx, cy - size * .45, cx + 8, cy + size * .45), fill=c["acc"] + (255,))
        elif style == "underline_sweep":           # fade-up words, accent bar sweeps under highlight
            k = out_cubic(lt / .25)
            d.text((x, cy + (1 - k) * 30), w, font=f, fill=fill + (int(255 * k * out_a),), anchor="lm", stroke_width=4, stroke_fill=c["ink"])
            if hl:
                s = out_cubic((t - .35) / .3)
                d.rectangle((x, cy + size * .5, x + ww * s, cy + size * .5 + 12), fill=c["acc2"] + (int(255 * out_a),))
        elif style == "neon_glow":                 # NEW 2026-11-26: Gaussian bloom neon text
            k = out_cubic(lt / .25)
            if lt <= 0: x += ww + space; continue
            flick = 1.0 if t > .35 else (0.6 + 0.4 * ((int(t * 60) % 3) != 0))  # short neon flicker-on
            glow = Image.new("RGBA", (W, H)); gd = ImageDraw.Draw(glow)
            gd.text((x, cy), w, font=f, fill=(fill if hl else c["acc2"]) + (255,), anchor="lm", stroke_width=10)
            for rad, amt in ((26, .9), (10, .8)):  # wide + tight halo, stacked
                g = glow.filter(ImageFilter.GaussianBlur(rad))
                g.putalpha(g.getchannel("A").point(lambda v, a=amt * k * flick * out_a: int(min(255, v * a * 1.6))))
                L.alpha_composite(g)
            d.text((x, cy), w, font=f, fill=(255, 255, 255, int(255 * k * out_a)) if not hl else fill + (int(255 * k * out_a),), anchor="lm", stroke_width=2, stroke_fill=fill + (int(200 * k),))
        x += ww + space
    img.alpha_composite(L)
