"""Template v2 (pro style) renderer: SKY century short.
Segments -> intermediate mp4s -> concat -> final grade/fx/ASS pass + synthesized SFX mix."""
import os, pathlib as _pl
ROOT_DIR = _pl.Path(os.environ.get("SHORTS_ROOT", "/workspace/work/shorts"))
SRC_PATH = os.environ.get("SRC", str(ROOT_DIR / "src" / "src.mp4"))
SRT_PATH = os.environ.get("SRT", str(ROOT_DIR / "src" / "src.srt"))
OUT_DIR = _pl.Path(os.environ.get("OUT_DIR", str(ROOT_DIR / "out"))); OUT_DIR.mkdir(parents=True, exist_ok=True)

import re, pathlib, subprocess, math, random, shutil
import numpy as np
from scipy.io import wavfile
from scipy.signal import butter, sosfilt
from PIL import Image, ImageDraw, ImageFont, ImageFilter

W, H, FPS, SR = 1080, 1920, 30, 48000
ROOT = ROOT_DIR
SRC = SRC_PATH
TMP = ROOT / "v2"
TMP.mkdir(parents=True, exist_ok=True)
FONTS = ROOT / "fonts"
CROP = "crop=ih*9/16:ih:(iw-ih*9/16)/2:0,scale=1080:1920:flags=lanczos,setsar=1"

def run(cmd):
    r = subprocess.run(cmd, capture_output=True, text=True)
    if r.returncode:
        print(" ".join(cmd)); print(r.stderr); raise SystemExit(1)

# ---------------- segment plan (source seconds) ----------------
SEG = [
    dict(name="hook",   a=432.00, b=433.50, kind="norm"),
    dict(name="rewind", a=431.50, b=433.50, kind="rev", out=0.50),
    dict(name="build",  a=408.00, b=418.00, kind="norm"),
    dict(name="runup",  a=430.80, b=432.17, kind="norm"),
    dict(name="freeze", a=432.20, b=432.20, kind="freeze", out=0.50),
    dict(name="slowmo", a=432.20, b=432.95, kind="slow", out=2.50),
    dict(name="race",   a=432.95, b=436.40, kind="norm"),
    dict(name="celeb",  a=436.40, b=444.60, kind="norm"),
    dict(name="smile",  a=448.60, b=455.00, kind="norm"),
    dict(name="end",    a=455.00, b=455.00, kind="endcard", out=3.30),
]
t = 0.0
for s in SEG:
    d = s.get("out", s["b"] - s["a"])
    s["n"] = int(round(d * FPS)); s["dur"] = s["n"] / FPS
    s["o0"] = t; t += s["dur"]; s["o1"] = t
TOTAL = t
O = {s["name"]: s for s in SEG}
print("total", round(TOTAL, 2))

# ---------------- video segments ----------------
def seg_norm(s, path):
    run(["ffmpeg", "-y", "-v", "error", "-ss", f"{s['a']:.3f}", "-t", f"{s['dur']+0.2:.3f}", "-i", SRC,
         "-vf", f"{CROP},fps={FPS}", "-frames:v", str(s["n"]), "-an",
         "-c:v", "libx264", "-preset", "veryfast", "-crf", "14", "-pix_fmt", "yuv420p", path])

def seg_rev(s, path):
    sp = (s["b"] - s["a"]) / s["dur"]
    run(["ffmpeg", "-y", "-v", "error", "-ss", f"{s['a']:.3f}", "-t", f"{s['b']-s['a']:.3f}", "-i", SRC,
         "-vf", f"{CROP},reverse,setpts=(PTS-STARTPTS)/{sp},fps={FPS},tblend=all_mode=average",
         "-frames:v", str(s["n"]), "-an",
         "-c:v", "libx264", "-preset", "veryfast", "-crf", "14", "-pix_fmt", "yuv420p", path])

def frames_to_mp4(pattern, n, path):
    run(["ffmpeg", "-y", "-v", "error", "-framerate", str(FPS), "-i", pattern, "-frames:v", str(n),
         "-c:v", "libx264", "-preset", "veryfast", "-crf", "14", "-pix_fmt", "yuv420p", path])

def sky_layers():
    txt = Image.new("RGBA", (W, H), (0, 0, 0, 0)); d = ImageDraw.Draw(txt)
    f = ImageFont.truetype(str(FONTS / "Anton-Regular.ttf"), 720)
    d.text((540, 760), "SKY", font=f, fill=(255, 215, 0, 255), anchor="mm")
    glow = txt.filter(ImageFilter.GaussianBlur(34))
    return txt, glow

def seg_freeze_slow():
    from rembg import remove, new_session
    fz, sl = O["freeze"], O["slowmo"]
    fdir = TMP / "slowframes"; shutil.rmtree(fdir, ignore_errors=True); fdir.mkdir()
    sp = (sl["b"] - sl["a"]) / sl["dur"]
    # small-res optical-flow slow motion
    run(["ffmpeg", "-y", "-v", "error", "-ss", f"{sl['a']-0.2:.3f}", "-t", f"{sl['b']-sl['a']+0.6:.3f}", "-i", SRC,
         "-vf", f"crop=ih*9/16:ih:(iw-ih*9/16)/2:0,trim=start=0.2,setpts=(PTS-STARTPTS)/{sp},"
                f"minterpolate=fps={FPS}:mi_mode=mci:mc_mode=aobmc:me_mode=bidir:vsbmc=1",
         "-frames:v", str(sl["n"]), str(fdir / "s_%04d.png")])
    sess = new_session("u2net_human_seg")
    txt, glow = sky_layers()
    rnd = random.Random(7)
    # freeze: first slow frame, zoom punch + shake
    first = Image.open(fdir / "s_0001.png").convert("RGB").resize((W, H), Image.LANCZOS)
    for i in range(fz["n"]):
        k = i / max(1, fz["n"] - 1)
        z = 1.0 + 0.16 * math.exp(-k * 3.0)
        amp = 26 * (1 - k)
        dx, dy = rnd.uniform(-amp, amp), rnd.uniform(-amp, amp)
        ww, hh = int(W * z), int(H * z)
        im = first.resize((ww, hh), Image.BICUBIC)
        x0 = int((ww - W) / 2 + dx); y0 = int((hh - H) / 2 + dy)
        x0 = max(0, min(ww - W, x0)); y0 = max(0, min(hh - H, y0))
        im.crop((x0, y0, x0 + W, y0 + H)).save(TMP / f"fz_{i+1:04d}.png")
    frames_to_mp4(str(TMP / "fz_%04d.png"), fz["n"], str(TMP / "seg_freeze.mp4"))
    # slowmo with SKY behind the batter
    for i in range(sl["n"]):
        p = fdir / f"s_{i+1:04d}.png"
        small = Image.open(p).convert("RGB")
        m = remove(small, session=sess, only_mask=True).convert("L").resize((W, H), Image.LANCZOS)
        im = small.resize((W, H), Image.LANCZOS)
        a = min(1.0, i / 6.0)
        sc = 1.0 + 0.18 * (1 - min(1.0, i / 8.0)) + 0.04 * i / sl["n"]
        tw, th = int(W * sc), int(H * sc)
        t2 = txt.resize((tw, th), Image.BICUBIC).crop(((tw - W)//2, (th - H)//2, (tw - W)//2 + W, (th - H)//2 + H))
        g2 = glow.resize((tw, th), Image.BICUBIC).crop(((tw - W)//2, (th - H)//2, (tw - W)//2 + W, (th - H)//2 + H))
        if a < 1:
            t2.putalpha(t2.getchannel("A").point(lambda v: int(v * a)))
            g2.putalpha(g2.getchannel("A").point(lambda v: int(v * a)))
        base = Image.alpha_composite(im.convert("RGBA"), g2)
        base = Image.alpha_composite(base, t2)
        out = Image.composite(im.convert("RGBA"), base, m)
        out.convert("RGB").save(fdir / f"o_{i+1:04d}.png")
    frames_to_mp4(str(fdir / "o_%04d.png"), sl["n"], str(TMP / "seg_slowmo.mp4"))

def seg_end(s, path):
    # frozen last frame of smile, blurred + darkened
    run(["ffmpeg", "-y", "-v", "error", "-ss", f"{s['a']-0.05:.3f}", "-i", SRC, "-vf",
         f"{CROP},gblur=sigma=26,eq=brightness=-0.18:saturation=0.8", "-frames:v", "1", "-update", "1",
         str(TMP / "endbg.png")])
    run(["ffmpeg", "-y", "-v", "error", "-loop", "1", "-framerate", str(FPS), "-i", str(TMP / "endbg.png"),
         "-vf", f"scale=w='trunc(1080*(1.10-0.06*t/{s['dur']})/2)*2':h='trunc(1920*(1.10-0.06*t/{s['dur']})/2)*2':eval=frame,crop=1080:1920",
         "-frames:v", str(s["n"]), "-c:v", "libx264", "-preset", "veryfast", "-crf", "14", "-pix_fmt", "yuv420p", path])

for s in SEG:
    path = str(TMP / f"seg_{s['name']}.mp4")
    if s["kind"] == "norm": seg_norm(s, path)
    elif s["kind"] == "rev": seg_rev(s, path)
    elif s["kind"] == "endcard": seg_end(s, path)
seg_freeze_slow()
(TMP / "list.txt").write_text("".join(f"file '{TMP}/seg_{s['name']}.mp4'\n" for s in SEG))
run(["ffmpeg", "-y", "-v", "error", "-f", "concat", "-safe", "0", "-i", str(TMP / "list.txt"), "-c", "copy", str(TMP / "cat.mp4")])
print("segments done")

# ---------------- audio ----------------
sr0, src = wavfile.read(str(TMP / "src.wav")); src = src.astype(np.float32) / 32768.0
assert sr0 == SR
N = int(math.ceil(TOTAL * SR)) + SR
mix = np.zeros((N, 2), np.float32)
def put(sig, t0, gain=1.0):
    if sig.ndim == 1: sig = np.stack([sig, sig], 1)
    i0 = int(t0 * SR); i1 = min(N, i0 + len(sig))
    if i1 > i0: mix[i0:i1] += sig[: i1 - i0] * gain
def fades(x, fi=0.03, fo=0.03):
    x = x.copy(); a = int(fi * SR); b = int(fo * SR)
    if a: x[:a] *= np.linspace(0, 1, a)[:, None]
    if b: x[-b:] *= np.linspace(1, 0, b)[:, None]
    return x
def clip(a, b): return src[int(a * SR): int(b * SR)]
def lp(x, f): return sosfilt(butter(4, f, "low", fs=SR, output="sos"), x, axis=0).astype(np.float32)
def hp(x, f): return sosfilt(butter(2, f, "high", fs=SR, output="sos"), x, axis=0).astype(np.float32)
def bp(x, lo, hi): return sosfilt(butter(2, [lo, hi], "band", fs=SR, output="sos"), x, axis=0).astype(np.float32)
rng = np.random.default_rng(3)
def env(n, att, rel_pow=2.0):
    t_ = np.linspace(0, 1, n); a = int(att * n)
    e = np.ones(n); e[:a] = np.linspace(0, 1, a) if a else 1
    e[a:] = (1 - np.linspace(0, 1, n - a)) ** rel_pow
    return e.astype(np.float32)
def whoosh(d=0.45, up=True):
    n = int(d * SR); x = rng.standard_normal(n).astype(np.float32)
    out = np.zeros(n, np.float32); blk = 1024
    for i in range(0, n, blk):
        k = i / n; fc = 300 + (3500 if up else 3500 * (1 - k)) * (k if up else 1)
        seg = x[max(0, i - 2048): i + blk]
        y = bp(seg, max(80, fc * 0.6), min(16000, fc * 1.6))
        out[i: i + blk] = y[-len(out[i: i + blk]):]
    e = np.sin(np.linspace(0, np.pi, n)) ** 1.5
    return (out * e * 0.9).astype(np.float32)
def riser(d=1.8):
    n = int(d * SR); tt = np.arange(n) / SR
    f = 150 * (2 ** (tt / d * 4.5)); ph = 2 * np.pi * np.cumsum(f) / SR
    tone = 0.25 * np.sin(ph) + 0.12 * np.sin(2 * ph)
    nz = hp(rng.standard_normal(n).astype(np.float32), 2500) * 0.25
    e = (tt / d) ** 2.2
    return ((tone + nz * (tt / d)) * e).astype(np.float32)
def boom(d=1.6, f0=85, f1=36, g=1.0):
    n = int(d * SR); tt = np.arange(n) / SR
    f = f1 + (f0 - f1) * np.exp(-tt * 9); ph = 2 * np.pi * np.cumsum(f) / SR
    body = np.tanh(2.2 * np.sin(ph)) * np.exp(-tt * 2.6)
    click = lp(rng.standard_normal(n).astype(np.float32), 4000) * np.exp(-tt * 60) * 0.8
    tail = lp(rng.standard_normal(n).astype(np.float32), 300) * np.exp(-tt * 3) * 0.5
    return ((body * 0.9 + click + tail) * g).astype(np.float32)
def tick(f=2200, d=0.05):
    n = int(d * SR); tt = np.arange(n) / SR
    return (0.35 * np.sin(2 * np.pi * f * tt) * np.exp(-tt * 70)).astype(np.float32)

for s in SEG:
    if s["kind"] == "norm":
        x = fades(clip(s["a"], s["a"] + s["dur"]))
        if s["name"] == "runup":   # silence before impact
            k = int(0.35 * SR); x[-k:] *= np.linspace(1, 0, k)[:, None] ** 2
        if s["name"] == "build":
            x = fades(x, 0.25, 0.03)
        put(x, s["o0"])
    elif s["kind"] == "rev":
        x = clip(s["a"], s["b"])[::-1]
        idx = np.linspace(0, len(x) - 1, int(s["dur"] * SR)).astype(int)
        put(fades(hp(x[idx], 200) * 0.55, 0.01, 0.08), s["o0"])
# slowmo bed: pitched-down muffled crowd
sl = O["slowmo"]; x = clip(432.20, 433.45)
idx = np.linspace(0, len(x) - 1, int(sl["dur"] * SR)).astype(int)
put(fades(lp(x[idx], 700) * 0.9, 0.02, 0.25), sl["o0"])
# end card: crowd tail under
ec = O["end"]; put(fades(lp(clip(455.0, 458.3), 1500) * 0.5, 0.05, 0.8), ec["o0"])

# SFX
put(whoosh(0.5), O["hook"]["o1"] - 0.25, 0.8)              # into rewind
put(whoosh(0.6, up=False), O["rewind"]["o1"] - 0.15, 0.6)  # out of rewind into build
put(boom(1.0, 70, 40, 0.5), O["build"]["o0"])               # soft hit on title
put(whoosh(0.35), O["build"]["o0"] + 0.15, 0.45)            # lower-third slider
put(riser(1.9), O["freeze"]["o0"] - 1.9, 0.8)
put(boom(2.2, 95, 34, 1.15), O["freeze"]["o0"])             # IMPACT
put(whoosh(0.5, up=False), O["slowmo"]["o1"] - 0.3, 0.6)    # ramp back to 1x
put(boom(1.4, 80, 38, 0.8), O["celeb"]["o0"] + 0.45)        # 100! reveal
for i in range(4): put(tick(1800 + 250 * i), O["celeb"]["o0"] + 0.45 + 0.1 * (i - 4) + 0.0, 0.8)
put(whoosh(0.45), O["end"]["o0"] - 0.2, 0.7)
for k in range(12): put(tick(2400, 0.03), O["end"]["o0"] + 0.25 + k * 0.07, 0.4)   # counter
for k, dt in enumerate([1.25, 1.55, 1.85]): put(whoosh(0.3), O["end"]["o0"] + dt - 0.1, 0.4); put(tick(1600), O["end"]["o0"] + dt + 0.12, 0.8)
put(boom(1.0, 75, 40, 0.5), O["end"]["o0"] + 2.3)
mix = np.tanh(mix * 0.9) * 0.95
wavfile.write(str(TMP / "mix.wav"), SR, (mix[: int(TOTAL * SR)] * 32767).astype(np.int16))
print("audio done")

# ---------------- ASS graphics ----------------
SRT = pathlib.Path(SRT_PATH).read_text()
def ts(x):
    h, m, r = x.replace(",", ".").split(":"); return int(h) * 3600 + int(m) * 60 + float(r)
ev = []
for b in re.split(r"\n\n+", SRT.strip()):
    l = b.strip().splitlines()
    if len(l) >= 4: ev.append((ts(l[1].split(" --> ")[0]), l[3].strip()))
def at(x):
    x = max(0, x); return f"{int(x//3600)}:{int(x%3600//60):02d}:{x%60:05.2f}"
def s2o(x):   # source time -> output time (1x segments, not the hook)
    for s in SEG:
        if s["kind"] == "norm" and s["name"] != "hook" and s["a"] <= x < s["a"] + s["dur"]:
            return s["o0"] + x - s["a"]
    return None
FIX = {"Sir Kumar": "Surya Kumar", "Sherik Kumar": "Suryakumar", "sunn": "an", "And Pache": "", " in style and done in": " in style"}

HEAD = """[Script Info]
ScriptType: v4.00+
PlayResX: 1080
PlayResY: 1920
WrapStyle: 2

[V4+ Styles]
Format: Name, Fontname, Fontsize, PrimaryColour, SecondaryColour, OutlineColour, BackColour, Bold, Italic, Underline, StrikeOut, ScaleX, ScaleY, Spacing, Angle, BorderStyle, Outline, Shadow, Alignment, MarginL, MarginR, MarginV, Encoding
Style: Cap,Luckiest Guy,84,&H00FFFFFF,&H00FFFFFF,&H00000000,&HA0000000,0,0,0,0,100,100,2,0,1,6,4,2,60,60,560,1
Style: Title,Anton,104,&H00FFFFFF,&H00FFFFFF,&H00000000,&HA0000000,0,0,0,0,100,100,3,0,1,6,4,8,40,40,170,1
Style: Kicker,Montserrat,42,&H0000D7FF,&H00FFFFFF,&H00000000,&HA0000000,1,0,0,0,100,100,8,0,1,3,2,8,40,40,120,1
Style: Big,Anton,260,&H0000D7FF,&H00FFFFFF,&H00000000,&HC0000000,0,0,0,0,100,100,6,0,1,12,8,5,40,40,0,1
Style: Num,Bebas Neue,250,&H0000D7FF,&H00FFFFFF,&H00000000,&HC0000000,0,0,0,0,100,100,4,0,1,8,6,5,40,40,0,1
Style: Stat,Bebas Neue,110,&H00FFFFFF,&H00FFFFFF,&H00000000,&HA0000000,0,0,0,0,100,100,6,0,1,5,4,5,40,40,0,1
Style: Fx,Arial,10,&H00FFFFFF,&H00FFFFFF,&H00FFFFFF,&H00FFFFFF,0,0,0,0,100,100,0,0,1,0,0,7,0,0,0,1
Style: Tag,Montserrat,40,&H00000000,&H00FFFFFF,&H0000D7FF,&H00000000,1,0,0,0,100,100,4,0,3,14,0,1,0,0,0,1
Style: Tag2,Montserrat,40,&H00FFFFFF,&H00FFFFFF,&H00141414,&H00000000,1,0,0,0,100,100,4,0,3,14,0,1,0,0,0,1

[Events]
Format: Layer, Start, End, Style, Name, MarginL, MarginR, MarginV, Effect, Text
"""
L = [HEAD]
def D(layer, a, b, style, text): L.append(f"Dialogue: {layer},{at(a)},{at(b)},{style},,0,0,0,,{text}")
def flash(t0, d=0.08, a0="00"):
    D(9, t0, t0 + d, "Fx", f"{{\\1a&H{a0}&\\p1}}m 0 0 l 1080 0 1080 1920 0 1920{{\\p0}}")
def leak(t0, d=1.2):
    D(7, t0, t0 + d, "Fx", f"{{\\an7\\pos(0,0)\\1c&H1A7AFF&\\blur120\\fad(250,700)\\1a&H60&\\p1}}m -200 -100 l 700 -100 500 900 -200 1100{{\\p0}}")
    D(7, t0, t0 + d, "Fx", f"{{\\an7\\pos(0,0)\\1c&H40C0FF&\\blur160\\fad(300,700)\\1a&H90&\\p1}}m 1300 600 l 1300 1500 600 1300 700 700{{\\p0}}")

# dark band hiding the broadcast scorebar (whole video except end card)
D(1, 0, O["end"]["o0"], "Fx", "{\\1c&H000000&\\blur30\\p1}m -50 1590 l 1130 1590 1130 1990 -50 1990{\\p0}")

# HOOK
hk = O["hook"]
D(4, 0, hk["o1"], "Kicker", "{\\fad(120,0)}97* (48)  \u2022  1 BALL")
D(4, 0, hk["o1"], "Title", "{\\fscx135\\fscy135\\t(0,180,\\fscx100\\fscy100)}PHIR YE {\\c&H00D7FF&}HUA...")
flash(0, 0.07, "40")
flash(hk["o1"] - 0.07, 0.07)
rw = O["rewind"]
D(8, rw["o0"], rw["o1"], "Kicker", "{\\an5\\pos(540,960)\\fs70\\fsp20\\c&HFFFFFF&\\t(\\fsp4)}\u25c0\u25c0  REWIND")
# BUILD: title slider + lower third
bd = O["build"]; T0 = bd["o0"]; T1 = O["runup"]["o1"]
leak(T0, 1.3)
D(4, T0, T1, "Kicker", "{\\fad(400,200)}BLACKCAPS v INDIA  \u2022  2ND T20I  \u2022  2022")
D(4, T0 + 0.1, T1, "Title", "{\\fad(0,200)\\move(-700,170,540,170,0,260)}SKY KI {\\c&H00D7FF&\\blur3}CENTURY")
D(4, T0 + 0.1, T1, "Title", "{\\fad(0,200)\\move(-700,170,540,170,0,260)\\alpha&HFF&\\3a&HFF&}SKY KI {\\1a&H50&\\c&H00D7FF&\\bord0\\blur18}CENTURY")
# lower third: yellow name block + dark score block slide in
D(4, T0 + 0.6, T0 + 6.0, "Tag", "{\\fad(0,250)\\move(-600,1460,60,1460,0,240)}SURYAKUMAR YADAV")
D(4, T0 + 0.8, T0 + 6.0, "Tag2", "{\\fad(0,250)\\move(-600,1530,60,1530,0,240)}97* (48)  \u2022  NEEDS 3")
# impact
fz = O["freeze"]; flash(fz["o0"], 0.1); flash(fz["o0"] + 0.17, 0.07, "50")
D(8, fz["o0"], fz["o1"], "Big", "{\\an5\\pos(540,1180)\\fs200\\frz-6\\fscx160\\fscy160\\t(0,120,\\fscx100\\fscy100)}BOOM!")
# CELEB: count-up + 100!
ce = O["celeb"]; c0 = ce["o0"]
flash(c0 + 0.42, 0.08)
for i, v in enumerate([97, 98, 99]):
    D(8, c0 + 0.05 + 0.1 * i, c0 + 0.15 + 0.1 * i, "Num", f"{{\\an5\\pos(540,880)\\fscx120\\fscy120}}{v}")
D(8, c0 + 0.45, c0 + 3.4, "Big", "{\\an5\\pos(540,880)\\fad(0,300)\\fscx260\\fscy260\\t(0,200,\\fscx100\\fscy100)\\t(2400,2950,\\fscx112\\fscy112)}100!")
D(7, c0 + 0.45, c0 + 3.4, "Big", "{\\an5\\pos(540,880)\\fad(0,300)\\1a&H40&\\3a&HFF&\\bord0\\blur25\\fscx260\\fscy260\\t(0,200,\\fscx100\\fscy100)}100!")
D(8, c0 + 0.7, c0 + 3.4, "Kicker", "{\\an5\\pos(540,1080)\\fs58\\fad(200,300)}2ND T20I HUNDRED")
# SMILE lower third
sm = O["smile"]
D(4, sm["o0"] + 0.2, sm["o1"] - 0.2, "Tag", "{\\fad(0,250)\\move(-600,1460,60,1460,0,240)}MR. 360\u00b0")
D(4, sm["o0"] + 0.4, sm["o1"] - 0.2, "Tag2", "{\\fad(0,250)\\move(-600,1530,60,1530,0,240)}BAY OVAL  \u2022  20 NOV 2022")
# END CARD
ec = O["end"]; e0 = ec["o0"]; e1 = ec["o1"]
flash(e0, 0.07, "60")
D(5, e0 + 0.1, e1, "Kicker", "{\\an5\\pos(540,560)\\fs50\\fad(250,0)}SURYAKUMAR YADAV")
steps = 12
for k in range(steps):
    v = round(111 * (k + 1) / steps)
    D(5, e0 + 0.25 + k * 0.07, e0 + 0.25 + (k + 1) * 0.07 if k < steps - 1 else e1, "Num",
      f"{{\\an5\\pos(540,760)}}{v}*" + ("" if k < steps - 1 else "{\\fs90\\c&HFFFFFF&} (51)"))
for k, (dt, txt) in enumerate([(1.25, "11 FOURS"), (1.55, "7 SIXES"), (1.85, "SR 217.6")]):
    y = 1000 + k * 125
    D(5, e0 + dt, e1, "Stat", f"{{\\an5\\fad(120,0)\\move(1500,{y},540,{y},0,180)}}{txt}")
D(5, e0 + 2.3, e1, "Tag", "{\\an5\\pos(540,1440)\\fs52\\fscx140\\fscy140\\t(0,160,\\fscx100\\fscy100)}  FOLLOW FOR MORE  ")

# captions: word-by-word pill, 3-word chunks
for i, (t_, txt) in enumerate(ev):
    end = ev[i + 1][0] if i + 1 < len(ev) else t_ + 3
    end = min(end, t_ + 3.5)
    for k_, v_ in FIX.items(): txt = txt.replace(k_, v_)
    words = txt.upper().replace("{", "").replace("}", "").split()
    if not words: continue
    per = (end - t_) / len(words)
    chunks = [words[k:k + 3] for k in range(0, len(words), 3)]
    idx = 0
    for ch in chunks:
        for j in range(len(ch)):
            ws = t_ + (idx + j) * per; we = ws + per
            a_, b_ = s2o(ws + 0.01), s2o(we - 0.01)
            if a_ is None or b_ is None or b_ <= a_: continue
            if O["celeb"]["o0"] <= a_ < O["celeb"]["o0"] + 3.4: continue   # keep 100! clean
            parts = []
            for k, w in enumerate(ch):
                if k == j:
                    parts.append(f"{{\\1c&H000000&\\3c&H00D7FF&\\bord16\\shad0\\fscx110\\fscy110\\t(0,100,\\fscx100\\fscy100)}}{w}{{\\r}}")
                else: parts.append(w)
            D(5, a_, b_, "Cap", ("{\\fad(60,0)}" if j == 0 else "") + "\\h".join(parts))
        idx += len(ch)
ass = TMP / "v2.ass"; ass.write_text("\n".join(L) + "\n")

# ---------------- final pass ----------------
def win(a, b): return f"between(t,{a:.3f},{b:.3f})"
rgb = "+".join([win(rw["o0"], rw["o1"]), win(fz["o0"], fz["o1"]), win(c0 + 0.42, c0 + 0.62),
                win(hk["o1"] - 0.1, hk["o1"]), win(sl["o1"] - 0.15, sl["o1"] + 0.1)])
pc = c0 + 0.45
Z = f"(1+0.035*t/{TOTAL}+if(gte(t,{pc}),0.12*exp(-(t-{pc})*2.2),0)+if(between(t,0,{hk['o1']}),0.06*t/{hk['dur']},0))"
vf = (f"[0:v]scale=w='trunc(1080*{Z}/2)*2':h='trunc(1920*{Z}/2)*2':eval=frame:flags=bicubic,crop=1080:1920,"
      "unsharp=5:5:0.7,"
      "colorbalance=rs=-0.06:gs=-0.01:bs=0.07:rm=0.03:bm=-0.02:rh=0.08:gh=0.02:bh=-0.07,"
      "eq=contrast=1.15:saturation=1.25:gamma=0.97,"
      "huesaturation=hue=0:saturation=-0.25:colors=g:strength=1,"
      f"rgbashift=rh=-14:bh=14:rv=4:bv=-4:enable='{rgb}',"
      "vignette=PI/4.5,noise=alls=5:allf=t,"
      f"fade=in:st=0:d=0.15,fade=out:st={TOTAL-0.4:.3f}:d=0.4,"
      f"ass={ass}:fontsdir={FONTS}[v]")
out = pathlib.Path("/tmp/short_08_v2_pro.mp4")
run(["ffmpeg", "-y", "-v", "error", "-progress", "/tmp/v2.progress", "-i", str(TMP / "cat.mp4"), "-i", str(TMP / "mix.wav"),
     "-filter_complex", vf, "-map", "[v]", "-map", "1:a",
     "-af", f"loudnorm=I=-14:TP=-1:LRA=11,afade=out:st={TOTAL-0.4:.3f}:d=0.4",
     "-c:v", "libx264", "-preset", "veryfast", "-crf", "21", "-pix_fmt", "yuv420p", "-r", str(FPS),
     "-c:a", "aac", "-b:a", "192k", "-movflags", "+faststart", "-t", f"{TOTAL:.3f}", str(out)])
shutil.copy(out, OUT_DIR / out.name)
print("DONE", OUT_DIR / out.name, round(TOTAL, 2))
