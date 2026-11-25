# Cricket Kaand Short: "NZ mein sirf 2 Test series jeet" (25 Nov 2026)
# Template: "Record Timeline" | theme: midnight-teal + saffron, diagonal light streaks, card stack.
# PIL/NumPy frames piped raw to ffmpeg. Needs /tmp/v3/timing.json (build_audio.py). Writes /tmp/v3/events.json + /tmp/v3/video.mp4
import json, math, subprocess, sys
import numpy as np
from PIL import Image, ImageDraw, ImageFont, ImageFilter

W, H, FPS = 1080, 1920, 30
FD = "/workspace/work/cs/fonts/"
_fc = {}
def font(n, s):
    if (n, s) not in _fc: _fc[(n, s)] = ImageFont.truetype(FD + n, s)
    return _fc[(n, s)]
ANTON = lambda s: font("Anton-Regular.ttf", s)
BEBAS = lambda s: font("BebasNeue-Regular.ttf", s)
MONT = lambda s: font("Montserrat-Bold.ttf", s)
MONTR = lambda s: font("Montserrat-Regular.ttf", s)

SAFF = (255, 153, 51); TEAL = (32, 214, 190); WHITE = (255, 255, 255); RED = (255, 72, 72)
MUTED = (150, 176, 186); GOLD = (255, 207, 64); INK = (8, 22, 28)

T = json.load(open('/tmp/v3/timing.json'))
ST, DU, TOTAL = T['starts'], T['durs'], T['total']
NF = int(round(TOTAL * FPS))
SC0 = [0.0] + [s - 0.12 for s in ST[1:]]
SC1 = SC0[1:] + [TOTAL]

def clamp(x): return max(0.0, min(1.0, x))
def oc(x): x = clamp(x); return 1 - (1 - x) ** 3
def ob(x, s=1.5): x = clamp(x); return 1 + (s + 1) * (x - 1) ** 3 + s * (x - 1) ** 2
def oexp(x): x = clamp(x); return 1 if x >= 1 else 1 - 2 ** (-10 * x)

# ---------- background: teal radial + moving diagonal streaks + film grain ----------
yy = np.linspace(0, 1, H)[:, None]; xx = np.linspace(0, 1, W)[None, :]
r = np.sqrt((xx - 0.5) ** 2 + ((yy - 0.38) * 1.1) ** 2)
c0 = np.array([10, 60, 66], np.float32); c1 = np.array([4, 12, 18], np.float32)
k = np.clip(r * 1.6, 0, 1)[..., None]
BASE = c0 * (1 - k) + c1 * k
diag = (xx * 1.0 + yy * 0.55)  # diagonal coordinate
rng = np.random.default_rng(25)
GRAIN = [rng.normal(0, 5, (H // 2, W // 2)).astype(np.float32) for _ in range(6)]

def background(t):
    ph = (diag - t * 0.06) * 9.0
    streak = np.clip(np.sin(ph * math.pi) ** 24, 0, 1) * 26.0
    img = BASE + streak[..., None] * np.array([0.4, 1.0, 0.9], np.float32)
    g = np.kron(GRAIN[int(t * 12) % 6], np.ones((2, 2), np.float32))
    img = img + g[..., None]
    return Image.fromarray(np.clip(img, 0, 255).astype(np.uint8))

# ---------- drawing helpers ----------
def text_c(d, cx, y, s, f, fill, anchor="mm", stroke=0, sf=INK):
    d.text((cx, y), s, font=f, fill=fill, anchor=anchor, stroke_width=stroke, stroke_fill=sf)

def layer():
    return Image.new('RGBA', (W, H), (0, 0, 0, 0))

def paste_layer(base, lay, alpha=1.0, dy=0, scale=1.0, cx=W // 2, cy=H // 2):
    if alpha <= 0: return
    if scale != 1.0:
        lay = lay.resize((int(W * scale), int(H * scale)), Image.BICUBIC)
        ox, oy = int(cx - cx * scale), int(cy - cy * scale)
        tmp = layer(); tmp.paste(lay, (ox, oy), lay); lay = tmp
    if alpha < 1.0:
        a = lay.split()[3].point(lambda v: int(v * alpha)); lay.putalpha(a)
    base.alpha_composite(lay, (0, int(dy)))

def card(d, box, fill=(255, 255, 255, 18), outline=TEAL, r=28, w=3):
    d.rounded_rectangle(box, r, fill=fill, outline=outline + (255,) if len(outline) == 3 else outline, width=w)

def chip(d, cx, cy, s, f, bg, fg):
    tw = d.textlength(s, font=f); pad = 26
    d.rounded_rectangle((cx - tw / 2 - pad, cy - 38, cx + tw / 2 + pad, cy + 38), 38, fill=bg)
    text_c(d, cx, cy + 2, s, f, fg)

def brand(d):
    d.text((W // 2, 1750), "CRICKET KAAND", font=BEBAS(54), fill=(255, 255, 255, 150), anchor="mm")

EV = []  # (sfx_name, time)

# ---------- scenes ----------
def s0(t, img):  # HOOK: payoff on frame 0
    L = layer(); d = ImageDraw.Draw(L)
    text_c(d, W // 2, 330, "NEW ZEALAND MEIN", BEBAS(96), WHITE)
    text_c(d, W // 2, 430, "TEST SERIES JEET", BEBAS(96), WHITE)
    sc = 1.0 + 0.25 * (1 - ob(t / 0.45))
    big = layer(); bd = ImageDraw.Draw(big)
    text_c(bd, W // 2, 820, "SIRF 2", ANTON(330), SAFF, stroke=6)
    paste_layer(L, big, 1.0, 0, sc, W // 2, 820)
    for i, (yr, cap) in enumerate([("1968", "PATAUDI"), ("2009", "DHONI")]):
        a = oc((t - 0.5 - i * 0.25) / 0.4)
        x = 300 + i * 480; y = 1180 + (1 - a) * 80
        card(d, (x - 190, y - 120, x + 190, y + 120), fill=(0, 0, 0, int(120 * a)), outline=TEAL + (int(255 * a),))
        text_c(d, x, y - 25, yr, ANTON(120), WHITE + (int(255 * a),))
        text_c(d, x, y + 75, cap, MONT(40), TEAL + (int(255 * a),))
    paste_layer(img, L)

def s1(t, img):  # 1968
    L = layer(); d = ImageDraw.Draw(L); a = oc(t / 0.35)
    chip(d, W // 2, 300, "PEHLI JEET", MONT(44), SAFF, INK)
    text_c(d, W // 2, 560, "1967-68", ANTON(210), WHITE)
    rows = [("CAPTAIN", "MAK PATAUDI"), ("TESTS", "4"), ("RESULT", "INDIA 3-1")]
    for i, (k_, v) in enumerate(rows):
        b = oc((t - 0.4 - i * 0.35) / 0.35); y = 820 + i * 150
        x0 = 140 - (1 - b) * 300
        card(d, (x0, y - 55, x0 + 800, y + 55), fill=(255, 255, 255, int(20 * b)), outline=(255, 255, 255, int(60 * b)), w=2)
        d.text((x0 + 40, y), k_, font=MONT(38), fill=MUTED + (int(255 * b),), anchor="lm")
        d.text((x0 + 760, y), v, font=BEBAS(76), fill=(GOLD if i == 2 else WHITE) + (int(255 * b),), anchor="rm")
    paste_layer(img, L, a, (1 - a) * 40)

def s2(t, img):  # first overseas series win stamp
    L = layer(); d = ImageDraw.Draw(L)
    text_c(d, W // 2, 470, "VIDESH MEIN", BEBAS(110), WHITE)
    st = layer(); sd = ImageDraw.Draw(st)
    sd.rounded_rectangle((150, 640, 930, 960), 30, outline=SAFF, width=10)
    text_c(sd, W // 2, 740, "INDIA KI PEHLI", ANTON(92), SAFF)
    text_c(sd, W // 2, 865, "TEST SERIES JEET", ANTON(92), SAFF)
    st = st.rotate(-6, resample=Image.BICUBIC, center=(W // 2, 800))
    sc = 1.0 + 0.6 * (1 - oexp(t / 0.3))
    paste_layer(L, st, clamp(t / 0.15), 0, sc, W // 2, 800)
    text_c(d, W // 2, 1130, "(Dunedin, Wellington, Auckland mein jeet)", MONTR(34), MUTED)
    paste_layer(img, L)

def s3(t, img):  # 41-year wait timeline + Hamilton
    L = layer(); d = ImageDraw.Draw(L)
    p = oc(t / 1.6)
    yrs = int(round(41 * p))
    text_c(d, W // 2, 360, f"{yrs} SAAL", ANTON(200), WHITE)
    text_c(d, W // 2, 500, "KA INTEZAAR", BEBAS(80), MUTED)
    x0, x1, y = 140, 940, 700
    d.line((x0, y, x1, y), fill=(255, 255, 255, 60), width=8)
    d.line((x0, y, x0 + (x1 - x0) * p, y), fill=SAFF, width=8)
    for x, lab in ((x0, "1968"), (x1, "2009")):
        d.ellipse((x - 18, y - 18, x + 18, y + 18), fill=SAFF if (x == x0 or p >= 1) else (80, 90, 95))
        text_c(d, x, y + 70, lab, BEBAS(64), WHITE)
    b = oc((t - 1.7) / 0.4)
    if b > 0:
        card(d, (140, 960 - (1 - b) * 60, 940, 1260 - (1 - b) * 60), fill=(0, 0, 0, int(140 * b)), outline=TEAL + (int(255 * b),))
        text_c(d, W // 2, 1040 - (1 - b) * 60, "HAMILTON, MARCH 2009", MONT(40), TEAL + (int(255 * b),))
        text_c(d, W // 2, 1150 - (1 - b) * 60, "10 WICKET SE JEET", ANTON(96), WHITE + (int(255 * b),))
    paste_layer(img, L)

def s4(t, img):  # stat cards
    L = layer(); d = ImageDraw.Draw(L)
    text_c(d, W // 2, 300, "HAMILTON TEST", BEBAS(90), MUTED)
    stats = [("160", "SACHIN", "RUNS"), ("6/63", "HARBHAJAN", "2ND INNINGS"), ("1-0", "SERIES", "INDIA")]
    for i, (big, who, sub) in enumerate(stats):
        a = ob((t - i * 0.45) / 0.4); y = 560 + i * 330
        if a <= 0: continue
        x = W // 2 + (1 - a) * 700
        card(d, (x - 400, y - 130, x + 400, y + 130), fill=(255, 255, 255, 22), outline=(SAFF if i == 2 else TEAL))
        d.text((x - 360, y), big, font=ANTON(170), fill=GOLD if i == 2 else WHITE, anchor="lm")
        d.text((x + 360, y - 30), who, font=MONT(46), fill=WHITE, anchor="rm")
        d.text((x + 360, y + 35), sub, font=MONTR(34), fill=MUTED, anchor="rm")
    paste_layer(img, L)

def s5(t, img):  # since then: no series win
    L = layer(); d = ImageDraw.Draw(L)
    text_c(d, W // 2, 330, "USKE BAAD?", ANTON(150), WHITE)
    rows = [("2014", "NZ 1-0"), ("2020", "NZ 2-0")]
    for i, (yr, res) in enumerate(rows):
        a = oc((t - 0.4 - i * 0.5) / 0.35); y = 650 + i * 230
        card(d, (140, y - 90, 940, y + 90), fill=(255, 60, 60, int(30 * a)), outline=RED + (int(255 * a),))
        d.text((200, y), yr, font=ANTON(110), fill=WHITE + (int(255 * a),), anchor="lm")
        d.text((880, y), res, font=BEBAS(100), fill=RED + (int(255 * a),), anchor="rm")
    b = oc((t - 1.6) / 0.4)
    text_c(d, W // 2, 1170, "17 SAAL SE KOI SERIES JEET NAHI", MONT(44), (255, 255, 255, int(255 * b)))
    paste_layer(img, L)

def s6(t, img):  # now: decider + CTA
    L = layer(); d = ImageDraw.Draw(L)
    chip(d, W // 2, 290, "AB 2026", MONT(44), TEAL, INK)
    a = oc(t / 0.35)
    card(d, (140, 400, 940, 620), fill=(255, 255, 255, 18), outline=(255, 255, 255, 90), w=2)
    text_c(d, W // 2, 465, "1ST TEST, WELLINGTON", MONT(40), MUTED)
    text_c(d, W // 2, 560, "DRAW  (IND 720/9d)", BEBAS(84), WHITE)
    b = oc((t - 0.9) / 0.35)
    card(d, (140, 680 + (1 - b) * 60, 940, 900 + (1 - b) * 60), fill=(255, 153, 51, int(40 * b)), outline=SAFF + (int(255 * b),))
    text_c(d, W // 2, 745 + (1 - b) * 60, "2ND TEST, CHRISTCHURCH", MONT(40), SAFF + (int(255 * b),))
    text_c(d, W // 2, 840 + (1 - b) * 60, "27 NOV SE FAISLA", BEBAS(84), WHITE + (int(255 * b),))
    c = ob((t - 2.0) / 0.4)
    if c > 0:
        big = layer(); bd = ImageDraw.Draw(big)
        text_c(bd, W // 2, 1150, "TEESRI JEET?", ANTON(170), GOLD, stroke=5)
        text_c(bd, W // 2, 1320, "COMMENT KARO", MONT(54), WHITE)
        paste_layer(L, big, clamp(c), 0, 0.6 + 0.4 * c, W // 2, 1200)
    paste_layer(img, L, a)

SCENES = [s0, s1, s2, s3, s4, s5, s6]
# SFX cue sheet
EV += [("impact", 0.0), ("pop", 0.55), ("pop", 0.8)]
for k_, t0 in enumerate(SC0[1:], 1): EV.append(("whoosh", max(0, t0 - 0.2)))
EV += [("pop", SC0[1] + 0.4 + i * 0.35) for i in range(3)]
EV += [("impact", SC0[2] + 0.05), ("subdrop", SC0[2] + 0.05)]
EV += [("riser", SC0[3]), ("ding", SC0[3] + 1.6), ("hit", SC0[3] + 1.7)]
EV += [("hit", SC0[4] + i * 0.45) for i in range(3)]
EV += [("hit", SC0[5] + 0.4), ("hit", SC0[5] + 0.9)]
EV += [("pop", SC0[6] + 0.9), ("impact", SC0[6] + 2.0)]
json.dump(EV, open('/tmp/v3/events.json', 'w'))

def frame(i):
    t = i / FPS
    k_ = max(j for j in range(len(SC0)) if SC0[j] <= t + 1e-9)
    img = background(t).convert('RGBA')
    lt = t - SC0[k_]
    SCENES[k_](lt, img)
    # quick flash on scene cut
    if k_ > 0 and lt < 0.08:
        img.alpha_composite(Image.new('RGBA', (W, H), (255, 255, 255, int(90 * (1 - lt / 0.08)))))
    d = ImageDraw.Draw(img); brand(d)
    # progress bar (retention cue)
    d.rectangle((0, H - 10, int(W * t / TOTAL), H), fill=SAFF)
    return img.convert('RGB')

if __name__ == '__main__':
    if len(sys.argv) > 1 and sys.argv[1] == 'still':
        for ts in sys.argv[2:]:
            frame(int(float(ts) * FPS)).save(f'/tmp/v3/still_{ts}.png')
        sys.exit()
    p = subprocess.Popen(['ffmpeg', '-y', '-loglevel', 'error', '-f', 'rawvideo', '-pix_fmt', 'rgb24', '-s', f'{W}x{H}', '-r', str(FPS),
                          '-i', '-', '-c:v', 'libx264', '-preset', 'medium', '-crf', '19', '-pix_fmt', 'yuv420p', '/tmp/v3/video.mp4'],
                         stdin=subprocess.PIPE)
    for i in range(NF):
        p.stdin.write(frame(i).tobytes())
    p.stdin.close(); p.wait()
    print('frames', NF)
