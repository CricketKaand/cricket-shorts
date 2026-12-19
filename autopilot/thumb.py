"""1280x720 thumbnail: big stat/result text, India tricolour accents, Cricket Kaand logo.
No player photos on thumbnails (safer while the copyright strike is active)."""
import os
import numpy as np
from PIL import Image, ImageDraw, ImageFilter, ImageFont
from . import config as C

TW, TH = 1280, 720
SAFFRON, GREEN, NAVY = (255, 153, 51), (19, 136, 8), (0, 0, 128)


def _font(name, size):
    return ImageFont.truetype(os.path.join(C.FONT_DIR, name), size)


def _fit(d, txt, name, size, maxw):
    while size > 20:
        f = _font(name, size)
        if d.textlength(txt, font=f) <= maxw:
            return f
        size -= 4
    return _font(name, size)


def make(thumb, theme, out_png, cutout=None):
    """thumb: {top, big, bottom}; theme: style_kit THEMES entry; cutout: optional {path} player cut-out
    (free-licence Commons, owner 19 Dec 2026) placed on the right instead of the logo."""
    yy = np.linspace(0, 1, TH, dtype=np.float32)[:, None]; xx = np.linspace(0, 1, TW, dtype=np.float32)[None, :]
    r = np.clip(np.sqrt((xx - .35) ** 2 + (yy - .5) ** 2) * 1.5, 0, 1)[..., None]
    base = np.array(theme["bg0"], np.float32) * (1 - r) + np.array(theme["bg1"], np.float32) * r
    stripes = ((np.floor((xx * 14 - yy * 6)) % 2) * 10)[..., None]
    img = Image.fromarray(np.clip(base + stripes, 0, 255).astype(np.uint8)).convert("RGBA")
    d = ImageDraw.Draw(img)
    # tricolour diagonal band on the right edge
    for i, col in enumerate((SAFFRON, (255, 255, 255), GREEN)):
        x = 1010 + i * 60
        d.polygon([(x, 0), (x + 60, 0), (x - 140, TH), (x - 200, TH)], fill=col + (255,))
    cut_im = None
    if cutout:
        try:
            cut_im = Image.open(cutout["path"]).convert("RGBA")
            ch = TH - 30
            cut_im = cut_im.resize((max(1, int(cut_im.width * ch / cut_im.height)), ch), Image.LANCZOS)
            m = cut_im.split()[3].filter(ImageFilter.MaxFilter(9)).filter(ImageFilter.GaussianBlur(12))
            rim = Image.new("RGBA", cut_im.size, tuple(theme["acc"]) + (0,)); rim.putalpha(m)
            x = TW - cut_im.width + 30
            img.alpha_composite(rim, (x, 30)); img.alpha_composite(cut_im, (x, 30))
            d = ImageDraw.Draw(img)
        except Exception:
            cut_im = None
    # logo
    if cut_im is None and os.path.exists(C.LOGO):
        lg = Image.open(C.LOGO).convert("RGBA").resize((210, 210), Image.LANCZOS)
        m = Image.new("L", (210, 210), 0); ImageDraw.Draw(m).ellipse((0, 0, 209, 209), fill=255); lg.putalpha(m)
        sh = Image.new("RGBA", (250, 250)); ImageDraw.Draw(sh).ellipse((20, 20, 230, 230), fill=(0, 0, 0, 160))
        img.alpha_composite(sh.filter(ImageFilter.GaussianBlur(10)), (1030, 455)); img.alpha_composite(lg, (1050, 470))
    acc = tuple(theme["acc"])
    top = thumb.get("top", "").upper(); big = thumb.get("big", ""); bottom = thumb.get("bottom", "").upper()
    ft = _fit(d, top, "Montserrat-Bold.ttf", 64, 880)
    d.rounded_rectangle((40, 40, 80 + d.textlength(top, font=ft), 140), 20, fill=(0, 0, 0, 170))
    d.text((60, 90), top, font=ft, fill=(255, 255, 255, 255), anchor="lm")
    fb = _fit(d, big, "Anton-Regular.ttf", 330, 900)
    glow = Image.new("RGBA", (TW, TH)); ImageDraw.Draw(glow).text((60, 375), big, font=fb, fill=acc + (220,), anchor="lm", stroke_width=14)
    img.alpha_composite(glow.filter(ImageFilter.GaussianBlur(18)))
    d = ImageDraw.Draw(img)
    d.text((60, 375), big, font=fb, fill=acc + (255,), anchor="lm", stroke_width=8, stroke_fill=(0, 0, 0, 255))
    fbo = _fit(d, bottom, "Anton-Regular.ttf", 80, 900)
    d.rounded_rectangle((40, 585, 80 + d.textlength(bottom, font=fbo), 690), 18, fill=SAFFRON + (255,))
    d.text((60, 637), bottom, font=fbo, fill=(10, 10, 30, 255), anchor="lm")
    img.convert("RGB").save(out_png, optimize=True)
    return out_png
