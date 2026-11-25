"""Generic Shorts renderer: one moment + one template config -> finished 9:16 MP4.
Moment keys: start, end, impact (source seconds), type, player, kicker, title, score, stats[list], text
"""
import math, random, re, shutil, subprocess, pathlib
import numpy as np
from scipy.io import wavfile
from PIL import Image, ImageDraw, ImageFont, ImageFilter
from . import sfx, metadata, motion
from .templates import T, BIG, HOOKS, CARD, MAX_TOTAL, MAX_RUN, FOOTAGE_MAX, CLEAN, MOTION

W, H, FPS, SR = 1080, 1920, 30, 48000
ROOT = pathlib.Path(__file__).resolve().parent.parent
FONTS = ROOT / "fonts"
ENC = ["-c:v", "libx264", "-preset", "fast", "-crf", "14", "-pix_fmt", "yuv420p"]   # near-lossless intermediates
SHARP = "unsharp=5:5:0.55:5:5:0.0"   # 9:16 crop upscales the source ~1.8x: restore edge detail


def run(cmd):
    r = subprocess.run(cmd, capture_output=True, text=True)
    if r.returncode:
        raise RuntimeError(" ".join(map(str, cmd))[:600] + "\n" + r.stderr[-1500:])
    return r


def clean_txt(s):
    """Fonts have no emoji glyphs: strip them for on-video text."""
    return re.sub(r"[^\x00-\x7F\u00b0\u2022\u25c0]+", "", s or "").strip()


def src_info(src):
    r = run(["ffprobe", "-v", "error", "-select_streams", "v:0", "-show_entries", "stream=width,height",
             "-of", "csv=p=0", src])
    w, h = [int(x) for x in r.stdout.strip().split(",")[:2]]
    return w, h


def crop_filter(src):
    w, h = src_info(src)
    if w * 16 > h * 9 + 2:      # landscape -> center crop
        return f"crop=ih*9/16:ih:(iw-ih*9/16)/2:0,scale=1080:1920:flags=lanczos,{SHARP},setsar=1"
    return f"scale=1080:1920:force_original_aspect_ratio=increase:flags=lanczos,crop=1080:1920,{SHARP},setsar=1"


# ---------------------------------------------------------------- plan
VARIANTS = ["wide", "push"] if CLEAN else ["wide", "push", "drift"]


def shots(name, a, b, k0=0):
    """Cut [a,b] source seconds into shots of <= MAX_RUN with alternating reframes, so no long stretch of
    untouched broadcast footage survives. Pieces >= 3s are split in two (wide -> punch-in)."""
    d = b - a
    if d <= 0.25: return []
    n = max(1, math.ceil(d / MAX_RUN))
    if n == 1 and d >= 3.0 and not CLEAN: n = 2
    cuts = [a + d * i / n for i in range(n + 1)]
    if n == 2: cuts[1] = a + d * 0.55
    return [dict(name=f"{name}{i or ''}", kind="norm", a=cuts[i], b=cuts[i + 1], var=VARIANTS[(k0 + i) % len(VARIANTS)])
            for i in range(n)]


def plan(cfg, m, intro=True, stats=True):
    I, S, E = m["impact"], m["start"], m["end"]
    lo, hi = cfg["len"]; hi = min(hi, MAX_TOTAL)
    fx = cfg["freeze"] > 0 or bool(cfg["slow"])
    slow_out = cfg["slow"][1] if cfg["slow"] else 0
    slow_src = cfg["slow"][0] * slow_out if cfg["slow"] else 0
    extra = CARD["intro"] * intro + CARD["stats"] * stats + CARD["outro"] + (1.3 if cfg["hook"] else 0) + \
            (0.5 if cfg["rewind"] else 0) + cfg["freeze"] + slow_out
    budget = max(4.0, min(hi - extra, FOOTAGE_MAX))     # plain-speed broadcast footage stays a minority
    pre = min(I - S, budget * 0.5)
    post = max(0.0, min(E - I - slow_src, budget - pre))
    segs = [dict(name="intro", kind="card", card="intro", a=I, b=I, out=CARD["intro"])] if intro else []
    if cfg["hook"]:
        segs.append(dict(name="hook", kind="norm", a=max(0, I - 0.9), b=I + 0.4, var="push"))
    if cfg["rewind"]:
        segs.append(dict(name="rewind", kind="rev", a=max(0, I - 1.4), b=I + 0.4, out=0.5))
    mains = shots("main", I - pre, I if fx else I + post)
    if mains: mains[-1]["pre_impact"] = fx
    segs += mains
    after = I
    if cfg["freeze"] > 0:
        segs.append(dict(name="freeze", kind="freeze", a=I, b=I, out=cfg["freeze"]))
    if cfg["slow"]:
        segs.append(dict(name="slow", kind="slow", a=I, b=I + slow_src, out=slow_out)); after = I + slow_src
    if fx and post > 0.3:
        segs += shots("post", after, after + post, k0=1)
    endsrc = after + (post if fx else 0)
    if stats: segs.append(dict(name="stats", kind="card", card="stats", a=endsrc, b=endsrc, out=CARD["stats"]))
    segs.append(dict(name="outro", kind="card", card="outro", a=endsrc, b=endsrc, out=CARD["outro"]))
    t = 0.0
    for s in segs:
        d = s.get("out", s["b"] - s["a"])
        s["n"] = max(1, int(round(d * FPS))); s["dur"] = s["n"] / FPS
        s["o0"] = t; t += s["dur"]; s["o1"] = t
    return segs, t


# ---------------------------------------------------------------- video segments
def reframe(var, d):
    """wide = straight crop; push = slow punch-in 1.10->1.24; drift = 1.2x with a sideways pan."""
    if var == "push" and CLEAN:      # gentle: 1.00 -> 1.06, centred
        z = f"(1.0+0.06*t/{d:.3f})"
        return f",scale=w='trunc(1080*{z}/2)*2':h='trunc(1920*{z}/2)*2':eval=frame,crop=1080:1920:(iw-1080)/2:(ih-1920)/2"
    if var == "push":
        z = f"(1.10+0.14*t/{d:.3f})"
        return f",scale=w='trunc(1080*{z}/2)*2':h='trunc(1920*{z}/2)*2':eval=frame,crop=1080:1920:(iw-1080)/2:(ih-1920)/2.6"
    if var == "drift":
        return f",scale=1296:2304:flags=lanczos,crop=1080:1920:'40+136*t/{d:.3f}':150"
    return ""


def seg_norm(src, crop, s, path):
    run(["ffmpeg", "-y", "-v", "error", "-ss", f"{s['a']:.3f}", "-t", f"{s['dur'] + 0.2:.3f}", "-i", src,
         "-vf", f"{crop},fps={FPS}{reframe(s.get('var', 'wide'), s['dur'])}", "-frames:v", str(s["n"]), "-an", *ENC, path])


def seg_rev(src, crop, s, path):
    sp = (s["b"] - s["a"]) / s["dur"]
    run(["ffmpeg", "-y", "-v", "error", "-ss", f"{s['a']:.3f}", "-t", f"{s['b'] - s['a']:.3f}", "-i", src,
         "-vf", f"{crop},reverse,setpts=(PTS-STARTPTS)/{sp},fps={FPS},tblend=all_mode=average,rgbashift=rh=14:bh=-14",
         "-frames:v", str(s["n"]), "-an", *ENC, path])


def grab(src, crop, t, path):
    run(["ffmpeg", "-y", "-v", "error", "-ss", f"{t:.3f}", "-i", src, "-vf", crop, "-frames:v", "1", "-update", "1", path])


def frames_to_mp4(pattern, n, path):
    run(["ffmpeg", "-y", "-v", "error", "-framerate", str(FPS), "-i", pattern, "-frames:v", str(n), *ENC, path])


def seg_freeze(src, crop, s, path, tmp, seed):
    grab(src, crop, s["a"], str(tmp / "fz.png"))
    first = Image.open(tmp / "fz.png").convert("RGB")
    rnd = random.Random(seed)
    for i in range(s["n"]):
        k = i / max(1, s["n"] - 1)
        z = 1.0 + 0.16 * math.exp(-k * 3.0); amp = 26 * (1 - k)
        if CLEAN: z, amp = 1.0 + 0.04 * k, 0.0           # calm hold, no punch/shake
        dx, dy = rnd.uniform(-amp, amp), rnd.uniform(-amp, amp)
        ww, hh = int(W * z), int(H * z)
        im = first.resize((ww, hh), Image.BICUBIC)
        x0 = max(0, min(ww - W, int((ww - W) / 2 + dx))); y0 = max(0, min(hh - H, int((hh - H) / 2 + dy)))
        im.crop((x0, y0, x0 + W, y0 + H)).save(tmp / f"fz_{i + 1:04d}.png")
    frames_to_mp4(str(tmp / "fz_%04d.png"), s["n"], path)


def behind_layers(word):
    word = clean_txt(word).upper()[:8] or "WOW"
    size = 720 if len(word) <= 3 else int(2000 / max(4, len(word)))
    txt = Image.new("RGBA", (W, H), (0, 0, 0, 0)); d = ImageDraw.Draw(txt)
    f = ImageFont.truetype(str(FONTS / "Anton-Regular.ttf"), size)
    d.text((540, 760), word, font=f, fill=(255, 215, 0, 255), anchor="mm")
    return txt, txt.filter(ImageFilter.GaussianBlur(34))


def seg_slow(src, crop, s, path, tmp, smooth, behind_word=None):
    sp = (s["b"] - s["a"]) / s["dur"]
    if not smooth and not behind_word:
        run(["ffmpeg", "-y", "-v", "error", "-ss", f"{s['a']:.3f}", "-t", f"{s['b'] - s['a'] + 0.3:.3f}", "-i", src,
             "-vf", f"{crop},setpts=(PTS-STARTPTS)/{sp},fps={FPS},tblend=all_mode=average",
             "-frames:v", str(s["n"]), "-an", *ENC, path]); return
    fdir = tmp / f"slow_{s['name']}"; shutil.rmtree(fdir, ignore_errors=True); fdir.mkdir()
    # optical flow at half res for speed, then upscale
    run(["ffmpeg", "-y", "-v", "error", "-ss", f"{max(0, s['a'] - 0.2):.3f}", "-t", f"{s['b'] - s['a'] + 0.6:.3f}",
         "-i", src, "-vf", f"{crop},scale=720:1280,trim=start=0.2,setpts=(PTS-STARTPTS)/{sp},"
                           f"minterpolate=fps={FPS}:mi_mode=mci:mc_mode=aobmc:me_mode=bidir:vsbmc=1",
         "-frames:v", str(s["n"]), str(fdir / "s_%04d.png")])
    files = sorted(fdir.glob("s_*.png"))
    sess = None
    if behind_word:
        try:
            from rembg import remove, new_session
            sess = new_session("u2net_human_seg"); txt, glow = behind_layers(behind_word)
        except Exception as e:  # model download failed etc. -> plain slow-mo
            print("rembg off:", e); sess = None
    for i, p in enumerate(files):
        small = Image.open(p).convert("RGB"); im = small.resize((W, H), Image.LANCZOS)
        if sess:
            m = remove(small, session=sess, only_mask=True).convert("L").resize((W, H), Image.LANCZOS)
            a = min(1.0, i / 6.0); sc = 1.0 + 0.18 * (1 - min(1.0, i / 8.0)) + 0.04 * i / len(files)
            tw, th = int(W * sc), int(H * sc); box = ((tw - W) // 2, (th - H) // 2, (tw - W) // 2 + W, (th - H) // 2 + H)
            t2 = txt.resize((tw, th), Image.BICUBIC).crop(box); g2 = glow.resize((tw, th), Image.BICUBIC).crop(box)
            if a < 1:
                t2.putalpha(t2.getchannel("A").point(lambda v: int(v * a)))
                g2.putalpha(g2.getchannel("A").point(lambda v: int(v * a)))
            base = Image.alpha_composite(Image.alpha_composite(im.convert("RGBA"), g2), t2)
            im = Image.composite(im.convert("RGBA"), base, m).convert("RGB")
        im.save(fdir / f"o_{i + 1:04d}.png")
    frames_to_mp4(str(fdir / "o_%04d.png"), min(s["n"], len(files)), path)
    # pad if interpolation produced fewer frames
    have = len(files)
    if have < s["n"]:
        run(["ffmpeg", "-y", "-v", "error", "-i", path, "-vf", f"tpad=stop_mode=clone:stop={s['n'] - have}", *ENC,
             str(path) + ".p.mp4"]); shutil.move(str(path) + ".p.mp4", path)


def _shadow(im, r=28, a=170):
    sh = Image.new("RGBA", im.size, (0, 0, 0, 0)); sh.paste((0, 0, 0, a), (0, 0, *im.size), im.getchannel("A"))
    return sh.filter(ImageFilter.GaussianBlur(r))


def card_bg(src, crop, s, tmp):
    """Original designed background for the intro / stats / outro cards (PIL), from one source frame."""
    t = max(0, s["a"] - 0.05)
    grab(src, crop, t, str(tmp / f"{s['name']}_c.png"))
    base = Image.open(tmp / f"{s['name']}_c.png").convert("RGB")
    bg = base.filter(ImageFilter.GaussianBlur(30))
    dark = {"intro": 0.45, "stats": 0.32, "outro": 0.28}[s["card"]]
    if CLEAN and s["card"] == "outro":       # the moment's last frame, softly dimmed: a calm, clear ending
        bg = base.filter(ImageFilter.GaussianBlur(10)); dark = 0.5
    bg = Image.blend(Image.new("RGB", (W, H), (8, 8, 14)), bg, dark).convert("RGBA")
    d = ImageDraw.Draw(bg)
    if CLEAN and s["card"] in ("intro", "outro"):
        pass                                 # text only (ASS), no tilted still, no bars
    elif s["card"] == "intro":     # tilted framed still of the moment = a preview, not the broadcast
        run(["ffmpeg", "-y", "-v", "error", "-ss", f"{t:.3f}", "-i", src, "-vf", "scale=900:-2:flags=lanczos",
             "-frames:v", "1", "-update", "1", str(tmp / "intro_raw.png")])
        r = Image.open(tmp / "intro_raw.png").convert("RGB")
        fr = Image.new("RGBA", (r.width + 20, r.height + 20), (255, 255, 255, 255)); fr.paste(r, (10, 10))
        fr = fr.rotate(-3, expand=True, resample=Image.BICUBIC)
        x, y = (W - fr.width) // 2, 1080 - fr.height // 2
        bg.alpha_composite(_shadow(fr), (x + 10, y + 18)); bg.alpha_composite(fr, (x, y))
        d.rectangle((0, 0, W, 14), fill=(255, 215, 0, 255))
    elif s["card"] == "stats":
        panel = Image.new("RGBA", (940, 860), (0, 0, 0, 0))
        ImageDraw.Draw(panel).rounded_rectangle((0, 0, 939, 859), 36, fill=(12, 12, 18, 205))
        ImageDraw.Draw(panel).rounded_rectangle((0, 0, 16, 859), 8, fill=(255, 215, 0, 255))
        bg.alpha_composite(_shadow(panel, 30, 140), (70, 560)); bg.alpha_composite(panel, (70, 540))
    else:
        d.rectangle((0, 0, W, 14), fill=(255, 215, 0, 255)); d.rectangle((0, H - 14, W, H), fill=(255, 215, 0, 255))
        d.rectangle((340, 880, 740, 890), fill=(255, 215, 0, 255))
    out = tmp / f"{s['name']}_bg.png"; bg.convert("RGB").save(out); return out


def seg_card(src, crop, s, path, tmp):
    bgp = card_bg(src, crop, s, tmp)
    z = "1.0" if CLEAN else f"(1.0+0.05*t/{s['dur']:.3f})"
    run(["ffmpeg", "-y", "-v", "error", "-loop", "1", "-framerate", str(FPS), "-i", str(bgp),
         "-vf", f"scale=w='trunc(1080*{z}/2)*2':h='trunc(1920*{z}/2)*2':eval=frame,crop=1080:1920",
         "-frames:v", str(s["n"]), *ENC, path])


# ---------------------------------------------------------------- audio
def build_audio(src, segs, total, cfg, tmp):
    run(["ffmpeg", "-y", "-v", "error", "-i", src, "-vn", "-ac", "2", "-ar", str(SR), str(tmp / "src.wav")])
    sr0, a = wavfile.read(str(tmp / "src.wav")); a = a.astype(np.float32) / 32768.0
    N = int(math.ceil(total * SR)) + SR; mix = np.zeros((N, 2), np.float32)

    def put(sig, t0, g=1.0):
        if sig.ndim == 1: sig = np.stack([sig, sig], 1)
        i0 = int(max(0, t0) * SR); i1 = min(N, i0 + len(sig))
        if i1 > i0: mix[i0:i1] += sig[: i1 - i0] * g

    def fades(x, fi=0.03, fo=0.03):
        x = x.copy(); p = int(fi * SR); q = int(fo * SR)
        if p and len(x) > p: x[:p] *= np.linspace(0, 1, p)[:, None]
        if q and len(x) > q: x[-q:] *= np.linspace(1, 0, q)[:, None]
        return x

    clip = lambda p, q: a[int(p * SR): int(q * SR)]
    O = {s["name"]: s for s in segs}
    for s in segs:
        if s["kind"] == "norm":
            x = clip(s["a"], s["a"] + s["dur"])
            if len(x) == 0: continue
            if s.get("pre_impact"):
                k = min(len(x), int(0.3 * SR)); x = x.copy(); x[-k:] *= np.linspace(1, 0, k)[:, None] ** 2
            put(fades(x), s["o0"])
        elif s["kind"] == "rev":
            x = clip(s["a"], s["b"])[::-1]
            if len(x): put(fades(sfx.hp(x[np.linspace(0, len(x) - 1, int(s["dur"] * SR)).astype(int)], 200) * 0.55), s["o0"])
        elif s["kind"] == "slow":
            x = clip(s["a"], s["b"] + 0.5)
            if len(x): put(fades(sfx.lp(x[np.linspace(0, len(x) - 1, int(s["dur"] * SR)).astype(int)], 700) * 0.9, 0.02, 0.25), s["o0"])
        elif s["kind"] == "card":    # muffled crowd bed under the designed cards
            p0 = max(0, s["a"] - 0.6) if s["card"] == "intro" else s["a"]
            x = clip(p0, p0 + s["dur"])
            g, f = {"intro": (0.45, 1200), "stats": (0.4, 1300), "outro": (0.35, 900)}[s["card"]]
            if len(x): put(fades(sfx.lp(x, f) * g, 0.08, 0.5), s["o0"])
    if CLEAN:      # footage sound only, no booms/risers/ticks
        mix = np.tanh(mix * 0.9) * 0.95
        wavfile.write(str(tmp / "mix.wav"), SR, (mix[: int(total * SR)] * 32767).astype(np.int16)); return
    # SFX
    put(sfx.boom(1.0, 80, 40, 0.5), 0.05, 0.7); put(sfx.whoosh(0.5), O["intro"]["o1"] - 0.25, 0.8)
    if "hook" in O: put(sfx.whoosh(0.5), O["hook"]["o1"] - 0.25, 0.8)
    if "rewind" in O: put(sfx.whoosh(0.6, up=False), O["rewind"]["o1"] - 0.15, 0.6)
    imp = O.get("freeze", O.get("slow", None))
    if imp:
        put(sfx.riser(1.8), imp["o0"] - 1.8, 0.7)
        put(sfx.boom(2.0, 95, 34, 1.1), imp["o0"])
        if cfg["glitch"]: put(sfx.glitch(0.25), imp["o0"], 0.6)
    if "slow" in O: put(sfx.whoosh(0.5, up=False), O["slow"]["o1"] - 0.3, 0.6)
    mains = [s for s in segs if s["name"].startswith("main")]
    if cfg["heartbeat"] and mains:
        t1 = mains[-1]["o1"]; d = min(4.0, t1 - mains[0]["o0"]); put(sfx.heartbeat(d), t1 - d, 0.6)
    e0 = O["stats"]["o0"]; put(sfx.whoosh(0.45), e0 - 0.2, 0.7)
    for k in range(4): put(sfx.tick(2400, 0.03), e0 + 0.3 + k * 0.25, 0.45)
    put(sfx.whoosh(0.4), O["outro"]["o0"] - 0.15, 0.6); put(sfx.boom(1.0, 75, 40, 0.5), O["outro"]["o0"] + 0.1, 0.6)
    mix = np.tanh(mix * 0.9) * 0.95
    wavfile.write(str(tmp / "mix.wav"), SR, (mix[: int(total * SR)] * 32767).astype(np.int16))


# ---------------------------------------------------------------- ASS graphics
HEAD = """[Script Info]
ScriptType: v4.00+
PlayResX: 1080
PlayResY: 1920
WrapStyle: 2

[V4+ Styles]
Format: Name, Fontname, Fontsize, PrimaryColour, SecondaryColour, OutlineColour, BackColour, Bold, Italic, Underline, StrikeOut, ScaleX, ScaleY, Spacing, Angle, BorderStyle, Outline, Shadow, Alignment, MarginL, MarginR, MarginV, Encoding
Style: Cap,Luckiest Guy,84,&H00FFFFFF,&H00FFFFFF,&H00000000,&HA0000000,0,0,0,0,100,100,2,0,1,6,4,2,60,60,560,1
Style: Pill,Luckiest Guy,84,&H00000000,&H00FFFFFF,&H0000D7FF,&H0000D7FF,0,0,0,0,100,100,2,0,3,16,0,2,60,60,560,1
Style: Title,Anton,104,&H00FFFFFF,&H00FFFFFF,&H00000000,&HA0000000,0,0,0,0,100,100,3,0,1,6,4,8,40,40,170,1
Style: Kicker,Montserrat,42,&H0000D7FF,&H00FFFFFF,&H00000000,&HA0000000,1,0,0,0,100,100,8,0,1,3,2,8,40,40,120,1
Style: Big,Anton,230,&H0000D7FF,&H00FFFFFF,&H00000000,&HC0000000,0,0,0,0,100,100,6,0,1,12,8,5,40,40,0,1
Style: Num,Bebas Neue,250,&H0000D7FF,&H00FFFFFF,&H00000000,&HC0000000,0,0,0,0,100,100,4,0,1,8,6,5,40,40,0,1
Style: Stat,Bebas Neue,110,&H00FFFFFF,&H00FFFFFF,&H00000000,&HA0000000,0,0,0,0,100,100,6,0,1,5,4,5,40,40,0,1
Style: Fx,Arial,10,&H00FFFFFF,&H00FFFFFF,&H00FFFFFF,&H00FFFFFF,0,0,0,0,100,100,0,0,1,0,0,7,0,0,0,1
Style: Tag,Montserrat,40,&H00000000,&H00FFFFFF,&H0000D7FF,&H00000000,1,0,0,0,100,100,4,0,3,14,0,1,0,0,0,1
Style: Tag2,Montserrat,40,&H00FFFFFF,&H00FFFFFF,&H00141414,&H00000000,1,0,0,0,100,100,4,0,3,14,0,1,0,0,0,1
Style: Q,Luckiest Guy,78,&H00000000,&H00FFFFFF,&H0000D7FF,&H00000000,0,0,0,0,100,100,2,0,3,18,0,8,40,40,330,1
Style: Ana,Montserrat,60,&H00FFFFFF,&H00FFFFFF,&H00000000,&H00000000,1,0,0,0,100,100,0,0,1,0,0,7,0,0,0,1
Style: SL,Montserrat,34,&H0000D7FF,&H00FFFFFF,&H00000000,&H00000000,1,0,0,0,100,100,4,0,1,0,0,7,0,0,0,1
Style: SV,Bebas Neue,110,&H00FFFFFF,&H00FFFFFF,&H00000000,&H80000000,0,0,0,0,100,100,2,0,1,3,2,7,0,0,0,1

[Events]
Format: Layer, Start, End, Style, Name, MarginL, MarginR, MarginV, Effect, Text
"""


def at(x):
    x = max(0, x); return f"{int(x // 3600)}:{int(x % 3600 // 60):02d}:{x % 60:05.2f}"


_FM = {}
FF = {"Title": "Anton-Regular.ttf", "Big": "Anton-Regular.ttf", "Kicker": "Montserrat-Bold.ttf", "Ana": "Montserrat-Bold.ttf",
      "Tag": "Montserrat-Bold.ttf", "SL": "Montserrat-Bold.ttf", "SV": "BebasNeue-Regular.ttf", "Cap": "LuckiestGuy-Regular.ttf",
      "Q": "LuckiestGuy-Regular.ttf"}
SP = {"Title": 3, "Kicker": 8, "Tag": 4, "SL": 4, "SV": 2, "Cap": 2, "Q": 2}


def tw(text, st, size):
    """Rendered width in px of `text` in ASS style `st` at ASS font size `size` (libass sizes by ascent+descent)."""
    key = (st, size)
    if key not in _FM:
        f0 = ImageFont.truetype(str(FONTS / FF[st]), 100); a, d = f0.getmetrics()
        _FM[key] = ImageFont.truetype(str(FONTS / FF[st]), max(6, int(size * 100 / (a + d))))
    return _FM[key].getlength(text) + SP.get(st, 0) * len(text)


def fit(text, st, size, maxw, lines=2, min_size=34):
    """Word-wrap into <= `lines` lines that fit `maxw`, shrinking the font if needed. -> (list, size)"""
    words = (text or "").split()
    while True:
        out, cur = [], ""
        for w in words:
            t = (cur + " " + w).strip()
            if cur and tw(t, st, size) > maxw: out.append(cur); cur = w
            else: cur = t
        if cur: out.append(cur)
        if (len(out) <= lines and all(tw(x, st, size) <= maxw for x in out)) or size <= min_size:
            return out, size
        size -= 4


def build_ass(cfg, m, segs, total, srt_events, rnd, path, ov=None):
    ov = ov or metadata.overlay(m, rnd)
    L = [HEAD]
    D = lambda layer, a, b, st, tx: L.append(f"Dialogue: {layer},{at(a)},{at(b)},{st},,0,0,0,,{tx}")
    def flash(t0, d=0.08, a0="00"):
        D(9, t0, t0 + d, "Fx", f"{{\\1a&H{a0}&\\p1}}m 0 0 l 1080 0 1080 1920 0 1920{{\\p0}}")
    def leak(t0, d=1.2):
        D(7, t0, t0 + d, "Fx", f"{{\\an7\\pos(0,0)\\1c&H1A7AFF&\\blur120\\fad(250,700)\\1a&H60&\\p1}}m -200 -100 l 700 -100 500 900 -200 1100{{\\p0}}")
    def txt(st, text, size, maxw, lines=2):
        ls, fs = fit(clean_txt(text), st, size, maxw, lines); return f"\\fs{fs}", "\\N".join(ls)
    def panel(label, text, t0, t1, y):     # analysis panel: yellow bar, dark box, label pill, Hinglish text
        ls, fs = fit(clean_txt(text), "Ana", 60, 840, 3)
        if not ls: return
        w = int(max(tw(x, "Ana", fs) for x in ls) + 84); h = int(len(ls) * fs * 1.12 + 50); x = 60
        fa = "\\fad(180,160)"
        D(6, t0, t1, "Fx", f"{{\\an7\\pos({x},{y})\\1c&H140D0D&\\1a&H30&{fa}\\p1}}m 0 0 l {w} 0 {w} {h} 0 {h}{{\\p0}}")
        D(6, t0, t1, "Fx", f"{{\\an7\\pos({x},{y})\\1c&H00D7FF&{fa}\\p1}}m 0 0 l 14 0 14 {h} 0 {h}{{\\p0}}")
        D(7, t0, t1, "Tag", f"{{\\an1\\pos({x + 14},{y - 20})\\fs36{fa}}} {label} ")
        D(7, t0, t1, "Ana", f"{{\\an7\\pos({x + 44},{y + 25})\\fs{fs}{fa}}}" + "\\N".join(ls))
    O = {s["name"]: s for s in segs}
    typ = m.get("type", "shot")
    I1 = O["intro"]["o1"]; end0 = O["stats"]["o0"]
    if m.get("hide_scorebar", True):
        D(1, I1, end0, "Fx", "{\\1c&H000000&\\blur30\\p1}m -50 1590 l 1130 1590 1130 1990 -50 1990{\\p0}")
    kicker = clean_txt(m.get("kicker", "")).upper()
    title = clean_txt(m.get("title", "")).upper()
    hooks = [h for h in HOOKS.get(typ, HOOKS["shot"]) if clean_txt(h).upper() != ov["hook"]] or HOOKS["shot"]
    hook = clean_txt(m.get("hook") or rnd.choice(hooks)).upper()
    big = clean_txt(m.get("big") or rnd.choice(BIG.get(typ, BIG["shot"]))).upper()
    # ---- intro card: channel brand + context hook (original, first ~1.5s)
    D(8, 0, I1, "Tag", "{\\an8\\pos(540,96)\\fs46\\fscx130\\fscy130\\t(0,160,\\fscx100\\fscy100)} " + ov["brand"] + " ")
    if ov["kicker"]:
        fs, t_ = txt("Kicker", ov["kicker"].upper(), 42, 940, 2); D(8, 0.05, I1, "Kicker", f"{{\\an8\\pos(540,232){fs}\\fad(150,0)}}{t_}")
    head = ov["main"] or ov["hook"]
    fs, t_ = txt("Title", head, 124, 960, 2)
    D(8, 0.1, I1, "Title", f"{{\\an8\\pos(540,{340 if ov['kicker'] else 260}){fs}\\fscx125\\fscy125\\t(0,180,\\fscx100\\fscy100)}}{t_}")
    if ov["main"]:
        fs, t_ = txt("Q", ov["hook"], 74, 900, 2); D(8, 0.35, I1, "Q", f"{{\\an8\\pos(540,1470){fs}\\fad(120,0)}} {t_} ")
    flash(0, 0.07, "40"); flash(I1 - 0.07, 0.07)
    # ---- footage overlays
    if "hook" in O:
        hk = O["hook"]; fs, t_ = txt("Title", hook, 104, 960, 2)
        D(4, hk["o0"], hk["o1"], "Title", f"{{{fs}\\fscx135\\fscy135\\t(0,180,\\fscx100\\fscy100)}}{t_}")
        flash(hk["o1"] - 0.07, 0.07)
    if "rewind" in O:
        rw = O["rewind"]; D(8, rw["o0"], rw["o1"], "Kicker", "{\\an5\\pos(540,960)\\fs70\\fsp20\\c&HFFFFFF&\\t(\\fsp4)}\u25c0\u25c0  REWIND")
    mains = [s for s in segs if s["name"].startswith("main")]
    posts = [s for s in segs if s["name"].startswith("post")]
    T0 = mains[0]["o0"] if mains else I1
    T1 = O["freeze"]["o0"] if "freeze" in O else (O["slow"]["o0"] if "slow" in O else (mains[-1]["o1"] if mains else I1))
    if "freeze" in O and "slow" in O and O["slow"]["o0"] < O["freeze"]["o0"]: T1 = O["slow"]["o0"]
    title_end = T0
    if not cfg["hook"] and not cfg["question"] and not title:
        fs, t_ = txt("Title", hook, 104, 960, 2); title_end = min(T0 + 1.6, T1)
        D(4, T0, title_end, "Title", f"{{{fs}\\fscx130\\fscy130\\t(0,160,\\fscx100\\fscy100)\\fad(0,200)}}{t_}")
    if cfg["question"]:
        fs, t_ = txt("Q", cfg["question"], 78, 940, 1); D(6, I1, end0, "Q", f"{{{fs}\\fscx120\\fscy120\\t(0,160,\\fscx100\\fscy100)}} {t_} ")
    elif title:
        leak(T0, 1.3); title_end = min(T1, T0 + 2.6)
        if kicker: D(4, T0, title_end, "Kicker", f"{{\\fad(400,200)}}{kicker}")
        ls, fs = fit(title, "Title", 104, 960, 2)
        tt = "\\N".join(ls); hl = ls[-1].split()[-1] if ls else ""
        tt = tt[: len(tt) - len(hl)] + f"{{\\c&H00D7FF&}}{hl}"
        D(4, T0 + 0.1, title_end, "Title", f"{{\\fs{fs}\\fad(0,200)\\move(-700,170,540,170,0,260)}}{tt}")
    player = clean_txt(m.get("player", "")).upper()
    if player:
        D(4, T0 + 0.6, min(T1, T0 + 6), "Tag", f"{{\\fad(0,250)\\move(-600,1460,60,1460,0,240)}}{player}")
        if m.get("score"):
            D(4, T0 + 0.8, min(T1, T0 + 6), "Tag2", f"{{\\fad(0,250)\\move(-600,1530,60,1530,0,240)}}{clean_txt(m['score']).upper()}")
    if cfg["equation"] and m.get("equation"):
        D(6, T0, T1, "Tag2", f"{{\\an8\\pos(540,330)\\fs56}}  {clean_txt(m['equation']).upper()}  ")
    # ---- analysis panels (Hinglish, from the official title + moment data)
    py = 520 if cfg["question"] else 300
    wins = [(max(title_end, T0) + 0.3, T1 - 0.1)]
    if "slow" in O and not cfg["behind"]: wins.append((O["slow"]["o0"] + 0.9, O["slow"]["o1"]))
    if posts: wins.append((posts[0]["o0"] + 0.2, posts[-1]["o1"] - 0.1))
    wins = [w for w in wins if w[1] - w[0] >= 1.4]
    items = [("KYA HUA", ov["what"]), ("KYUN KHAAS", ov["why"])]
    shown = 0
    for (w0, w1), (lab, tx_) in zip(wins, items):
        panel(lab, tx_, w0, min(w1, w0 + 5.0), py); shown += 1
    imp = O.get("freeze") or O.get("slow")
    if imp and cfg["bigtext"]:
        i0 = imp["o0"]; flash(i0, 0.1); flash(i0 + 0.17, 0.07, "50")
        dur = (O["freeze"]["dur"] if "freeze" in O else 0) + 0.8
        fs, t_ = txt("Big", big, 230, 980, 1)
        D(8, i0, i0 + dur, "Big", f"{{\\an5\\pos(540,1180){fs}\\frz-6\\fscx160\\fscy160\\t(0,120,\\fscx100\\fscy100)\\fad(0,150)}}{t_}")
    # captions: 3-word chunks, active word on yellow pill, shrunk to fit the width
    if cfg["captions"] and srt_events:
        def s2o(x):
            for s in segs:
                if s["kind"] == "norm" and s["name"] != "hook" and s["a"] <= x < s["a"] + s["dur"]:
                    return s["o0"] + x - s["a"]
            return None
        fix = m.get("fix", {})
        for i, (a, b, tx) in enumerate(srt_events):
            nxt = srt_events[i + 1][0] if i + 1 < len(srt_events) else a + 3
            e = min(nxt, a + 3.5)
            o = s2o(a)
            if o is None: continue
            for k, v in fix.items(): tx = tx.replace(k, v)
            words = clean_txt(re.sub(r"<[^>]+>|\{[^}]*\}", "", tx)).upper().split()
            if not words: continue
            per = (e - a) / len(words)
            for c in range(0, len(words), 3):
                chunk = words[c:c + 3]
                cs = 84
                while cs > 48 and tw(" ".join(chunk), "Cap", cs) * 1.1 > 930: cs -= 4
                for j, w in enumerate(chunk):
                    ws = o + (c + j) * per; we = ws + per
                    if we > end0: break
                    line = " ".join((f"{{\\rPill\\fs{cs}\\fscx110\\fscy110\\t(0,90,\\fscx100\\fscy100)}}{x}{{\\rCap\\fs{cs}}}" if q == j else x)
                                    for q, x in enumerate(chunk))
                    D(3, ws, we, "Cap", f"{{\\fs{cs}}}" + line)
    # ---- stats card
    sc = O["stats"]; s0, s1 = sc["o0"], sc["o1"]; flash(s0, 0.07, "60")
    D(5, s0 + 0.05, s1, "Kicker", "{\\an8\\pos(540,452)\\fs46\\fad(150,0)}MATCH CARD")
    rows = [("", clean_txt(x).upper()) for x in (m.get("stats") or [])][:4] or ov["rows"]
    rh = min(220, 790 // max(1, len(rows)))
    for i, (lab, val) in enumerate(rows):
        y = 585 + i * rh + max(0, (790 - rh * len(rows)) // 2); t0 = s0 + 0.15 + 0.18 * i
        if lab: D(5, t0, s1, "SL", f"{{\\an7\\fad(120,0)\\move(1200,{y},150,{y},0,200)}}{lab}")
        fs, t_ = txt("SV", val, 110, 800, 1)
        D(5, t0, s1, "SV", f"{{\\an7{fs}\\fad(120,0)\\move(1200,{y + 46},150,{y + 46},0,200)}}{t_}")
    if shown < 2:
        fs, t_ = txt("Ana", ov["why"] if shown else ov["what"], 50, 940, 2)
        D(5, s0 + 0.9, s1, "Ana", f"{{\\an8\\pos(540,1440){fs}\\fad(200,0)}}{t_}")
    # ---- outro card
    oc = O["outro"]; o0, o1 = oc["o0"], oc["o1"]; flash(o0, 0.07, "60")
    D(5, o0 + 0.05, o1, "Title", f"{{\\an2\\pos(540,860)\\fs130\\c&H00D7FF&\\fscx120\\fscy120\\t(0,160,\\fscx100\\fscy100)}}{ov['brand']}")
    D(5, o0 + 0.15, o1, "Kicker", f"{{\\an8\\pos(540,912)\\fs40\\fad(150,0)}}{ov['handle'].upper()}")
    fs, t_ = txt("Cap", cfg["question"] or ov["question"], 78, 920, 2)
    D(5, o0 + 0.3, o1, "Cap", f"{{\\an8\\pos(540,1050){fs}\\fad(150,0)}}{t_}")
    cta = "COMMENT KARO" if (cfg["question"] or cfg["endcard"] == "cta") else "FOLLOW FOR MORE"
    D(5, o0 + 0.5, o1, "Tag", f"{{\\an5\\pos(540,1380)\\fs52\\fscx140\\fscy140\\t(0,160,\\fscx100\\fscy100)}}  {cta}  ")
    pathlib.Path(path).write_text("\n".join(L) + "\n")


def build_ass_clean(cfg, m, segs, total, srt_events, ov, path):
    """Clean layer (user rule 2026-11-16): footage is the hero. Text appears only where a real fact fits,
    small, semi-transparent, in the bottom band (over the hidden broadcast scorebar), never over the action."""
    L = [HEAD]
    D = lambda layer, a, b, st, tx: L.append(f"Dialogue: {layer},{at(a)},{at(b)},{st},,0,0,0,,{tx}")
    def txt(st, text, size, maxw, lines=2):
        ls, fs = fit(clean_txt(text), st, size, maxw, lines); return f"\\fs{fs}", "\\N".join(ls)
    O = {s["name"]: s for s in segs}
    foot = [s for s in segs if s["kind"] != "card"]
    T0 = foot[0]["o0"] if foot else 0.0
    end0 = O["stats"]["o0"] if "stats" in O else O["outro"]["o0"]
    fa = "\\fad(200,200)"
    if m.get("hide_scorebar", True):     # soft dark band at the bottom: hides the stale broadcast score bar
        D(1, T0, end0, "Fx", "{\\1c&H000000&\\1a&H18&\\blur40\\p1}m -50 1560 l 1130 1560 1130 1990 -50 1990{\\p0}")
    # ---- intro (~1s, only when there is real context): brand, match line, player/score
    if "intro" in O:
        i0, i1 = O["intro"]["o0"], O["intro"]["o1"]
        D(8, i0, i1, "Tag", f"{{\\an8\\pos(540,150)\\fs34\\fad(100,0)}} {ov['brand']} ")
        if ov["kicker"]:
            fs, t_ = txt("Kicker", ov["kicker"].upper(), 40, 940, 2); D(8, i0, i1, "Kicker", f"{{\\an2\\pos(540,880){fs}\\fad(100,0)}}{t_}")
        head = ov["main"] or ov["kicker"]
        if head and head != ov["kicker"]:
            fs, t_ = txt("Title", head, 96, 940, 2); D(8, i0, i1, "Title", f"{{\\an8\\pos(540,910){fs}\\fad(100,0)}}{t_}")
    # ---- footage: one small name tag, then fact panels only if facts exist (each <= 2.5s), all in the bottom band
    t = T0 + 0.4
    player = clean_txt(m.get("player", "") or (ov["main"] if ov.get("what_fact") else "")).upper()
    if player and t + 2.0 < end0:
        D(4, t, min(t + 2.5, end0 - 0.1), "Tag", f"{{\\an4\\pos(60,1700)\\fs40{fa}}} {player} ")
        t += 3.0
    items = ([("KYA HUA", ov["what"])] if ov.get("what_fact") else []) + ([("KYUN KHAAS", ov["why"])] if ov.get("why_fact") else [])
    for lab, tx_ in items:
        if t + 1.5 > end0: break
        t1 = min(t + 2.5, end0 - 0.1)
        ls, fs = fit(clean_txt(tx_), "Ana", 52, 900, 2)
        if not ls: continue
        w = int(max(tw(x, "Ana", fs) for x in ls) + 70); h = int(len(ls) * fs * 1.12 + 34); x, y = 60, 1660
        D(6, t, t1, "Fx", f"{{\\an7\\pos({x},{y})\\1c&H140D0D&\\1a&H60&{fa}\\p1}}m 0 0 l {w} 0 {w} {h} 0 {h}{{\\p0}}")
        D(6, t, t1, "Fx", f"{{\\an7\\pos({x},{y})\\1c&H00D7FF&{fa}\\p1}}m 0 0 l 8 0 8 {h} 0 {h}{{\\p0}}")
        D(7, t, t1, "SL", f"{{\\an1\\pos({x + 8},{y - 8})\\fs34{fa}}}{lab}")
        D(7, t, t1, "Ana", f"{{\\an7\\pos({x + 34},{y + 17})\\fs{fs}{fa}}}" + "\\N".join(ls))
        t = t1 + 0.6
    if cfg["equation"] and m.get("equation"):
        D(6, T0, end0, "Tag2", f"{{\\an8\\pos(540,140)\\fs44}}  {clean_txt(m['equation']).upper()}  ")
    # ---- commentary captions: small, calm, just above the bottom band
    if False and cfg["captions"] and srt_events:   # off in clean mode: sources often carry burned-in subtitles
        def s2o(x):
            for s in segs:
                if s["kind"] == "norm" and s["a"] <= x < s["a"] + s["dur"]:
                    return s["o0"] + x - s["a"]
            return None
        fix = m.get("fix", {})
        for i, (a, b, tx) in enumerate(srt_events):
            nxt = srt_events[i + 1][0] if i + 1 < len(srt_events) else a + 3
            o = s2o(a)
            if o is None: continue
            for k, v in fix.items(): tx = tx.replace(k, v)
            words = clean_txt(re.sub(r"<[^>]+>|\{[^}]*\}", "", tx)).upper().split()
            if not words: continue
            e = min(nxt, a + 3.5); per = (e - a) / len(words)
            for c in range(0, len(words), 4):
                chunk = " ".join(words[c:c + 4]); cs = 54
                while cs > 40 and tw(chunk, "Cap", cs) > 940: cs -= 4
                ws, we = o + c * per, min(o + (c + 4) * per, end0)
                if ws >= end0: break
                D(3, ws, we, "Cap", f"{{\\an2\\pos(540,1590)\\fs{cs}\\bord4\\shad2}}{chunk}")
    # ---- stats card (only planned when >= 2 real facts)
    if "stats" in O:
        s0, s1 = O["stats"]["o0"], O["stats"]["o1"]
        D(5, s0, s1, "Kicker", f"{{\\an8\\pos(540,452)\\fs44{fa}}}MATCH CARD")
        rows = [("", clean_txt(x).upper()) for x in (m.get("stats") or [])][:4] or ov["rows"]
        rh = min(200, 790 // max(1, len(rows)))
        for i, (lab, val) in enumerate(rows):
            y = 585 + i * rh + max(0, (790 - rh * len(rows)) // 2)
            if lab: D(5, s0, s1, "SL", f"{{\\an7\\pos(150,{y})\\fad(200,0)}}{lab}")
            fs, t_ = txt("SV", val, 100, 800, 1)
            D(5, s0, s1, "SV", f"{{\\an7\\pos(150,{y + 44}){fs}\\fad(200,0)}}{t_}")
    # ---- plain end card: brand + follow, no animation
    o0, o1 = O["outro"]["o0"], O["outro"]["o1"]
    D(5, o0, o1, "Title", f"{{\\an2\\pos(540,930)\\fs110\\c&H00D7FF&\\fad(150,0)}}{ov['handle']}")
    D(5, o0, o1, "Kicker", f"{{\\an8\\pos(540,965)\\fs58\\fad(150,0)}}FOLLOW KARO")
    pathlib.Path(path).write_text("\n".join(L) + "\n")


GRADES = {
    "teal_orange": "colorbalance=rs=-0.05:gs=-0.02:bs=0.08:rh=0.08:gh=0.02:bh=-0.06,eq=contrast=1.14:saturation=1.22:gamma=0.97",
    "punchy": "eq=contrast=1.2:saturation=1.35:gamma=0.98,unsharp=5:5:0.7",
    "cold": "colorbalance=bs=0.10:bm=0.05:rh=-0.03,eq=contrast=1.16:saturation=1.05",
    "bw_to_color": "colorbalance=rs=-0.05:bs=0.08:rh=0.08:bh=-0.06,eq=contrast=1.14:saturation=1.22",
}


def sharpness(path):
    """Edge energy of the centre of a frame: motion blur and fades score low."""
    g = Image.open(path).convert("L").resize((270, 480))
    e = np.asarray(g.crop((30, 60, 240, 420)).filter(ImageFilter.FIND_EDGES), dtype=np.float32)
    return float(e.var())


def best_thumb(src, crop, m, tmp, out, fallback_video, impact_t):
    """Clean 9:16 cover (no text): the sharpest source frame around the moment's peak.
    YouTube (thumbnails.set, Shorts since Nov 2026) and Instagram both show it in grids and search."""
    t0 = float(m.get("impact") or m.get("start") or 0)
    best, best_s = None, -1.0
    for i, dt in enumerate((-0.4, -0.2, 0.0, 0.2, 0.4, 0.6, 0.8)):
        t = t0 + dt
        if t < 0: continue
        p = str(tmp / f"th{i}.png")
        try:
            grab(src, crop, t, p); sc = sharpness(p)
        except Exception:
            continue
        if sc > best_s: best, best_s = p, sc
    if best:
        Image.open(best).convert("RGB").save(out, "JPEG", quality=94, optimize=True, progressive=True)
    else:
        run(["ffmpeg", "-y", "-v", "error", "-ss", f"{impact_t + 0.2:.3f}", "-i", fallback_video, "-frames:v", "1", "-q:v", "2", str(out)])


# ---------------------------------------------------------------- main entry
def render(src, moment, template, out_path, srt_events=None, workdir="/tmp/shorts_work", seed=None):
    cfg = T[template]; rnd = random.Random(seed)
    ov = metadata.overlay(moment, random.Random(seed))
    if MOTION:      # v3 motion-graphics style (approved 2026-11-17), 30-45 s, footage-first; legacy clean path is the fallback
        tmp = pathlib.Path(workdir) / f"m_{template}_{int(moment['impact'] * 100)}"
        shutil.rmtree(tmp, ignore_errors=True)
        try:
            r = motion.render(src, moment, out_path, tmp, ov)
            thumb = pathlib.Path(out_path).with_suffix(".jpg")
            best_thumb(src, crop_filter(src), moment, tmp, thumb, r["path"], r["impact_out"])
            shutil.rmtree(tmp, ignore_errors=True)
            print("motion render", {k: r[k] for k in ("duration", "footage", "shots", "replays", "window", "facts")})
            return dict(path=r["path"], yt_path=r["yt_path"], thumb=str(thumb), cover_ms=int(r["impact_out"] * 1000),
                        duration=r["duration"], template=template, raw_share=round(r["footage"] / r["duration"], 2),
                        longest_shot=r["longest_shot"])
        except Exception as e:
            print("motion render failed, using clean renderer:", str(e)[:800])
            shutil.rmtree(tmp, ignore_errors=True)
            moment.setdefault("start", max(0.0, moment["impact"] - 8)); moment.setdefault("end", moment["impact"] + 10)
    if CLEAN:   # strip attention-grabbing effects; graphics only where a fact fits
        cfg = dict(cfg, hook=False, rewind=False, glitch=False, behind=False, question=None, bigtext=False,
                   heartbeat=False, freeze=min(cfg["freeze"], 0.4),
                   grade="teal_orange" if cfg["grade"] in ("bw_to_color", "punchy") else cfg["grade"])
        has_intro = bool(ov["main"] or ov["kicker"])
        has_stats = ov.get("nfacts", 0) >= 2
    else:
        has_intro = has_stats = True
    tmp = pathlib.Path(workdir) / f"w_{template}_{int(moment['impact'] * 100)}"
    shutil.rmtree(tmp, ignore_errors=True); tmp.mkdir(parents=True)
    crop = crop_filter(src)
    segs, total = plan(cfg, moment, has_intro, has_stats)
    behind = None
    if cfg["behind"]:
        behind = moment.get("behind") or (clean_txt(moment.get("player", "")).split() or [None])[-1] or rnd.choice(BIG.get(moment.get("type"), ["WOW"]))
    for s in segs:
        p = str(tmp / f"seg_{s['name']}.mp4")
        k = s["kind"]
        if k == "norm": seg_norm(src, crop, s, p)
        elif k == "rev": seg_rev(src, crop, s, p)
        elif k == "freeze": seg_freeze(src, crop, s, p, tmp, seed or 7)
        elif k == "slow": seg_slow(src, crop, s, p, tmp, cfg["smooth"], behind)
        elif k == "card": seg_card(src, crop, s, p, tmp)
    (tmp / "list.txt").write_text("".join(f"file '{tmp}/seg_{s['name']}.mp4'\n" for s in segs))
    run(["ffmpeg", "-y", "-v", "error", "-f", "concat", "-safe", "0", "-i", str(tmp / "list.txt"), "-c", "copy", str(tmp / "cat.mp4")])
    build_audio(src, segs, total, cfg, tmp)
    ass = tmp / "g.ass"
    if CLEAN: build_ass_clean(cfg, moment, segs, total, srt_events or [], ov, ass)
    else: build_ass(cfg, moment, segs, total, srt_events or [], rnd, ass)
    O = {s["name"]: s for s in segs}
    impact_t = (O.get("freeze") or O.get("slow") or O.get("main") or segs[0])["o0"]
    vf = [GRADES[cfg["grade"]]]
    if cfg["grade"] == "bw_to_color":
        vf.append(f"hue=s=0:enable='lt(t,{impact_t:.3f})'")
    if not CLEAN:
        vf.append(f"scale=w='trunc(1080*(1+0.04*t/{total:.3f})/2)*2':h='trunc(1920*(1+0.04*t/{total:.3f})/2)*2':eval=frame,crop=1080:1920")
    if cfg["glitch"]:
        vf.append(f"rgbashift=rh=16:bh=-16:enable='between(t,{impact_t:.3f},{impact_t + 0.12:.3f})+between(t,{impact_t + 0.3:.3f},{impact_t + 0.36:.3f})'")
    vf += ["vignette=PI/6" if CLEAN else "vignette=PI/4.5", "noise=alls=3:allf=t" if CLEAN else "noise=alls=5:allf=t", f"fade=in:st=0:d=0.15,fade=out:st={max(0, total - 0.4):.3f}:d=0.4",
           f"ass={ass}:fontsdir={FONTS}"]
    out_tmp = tmp / "final.mp4"
    run(["ffmpeg", "-y", "-v", "error", "-i", str(tmp / "cat.mp4"), "-i", str(tmp / "mix.wav"),
         "-vf", ",".join(vf), "-map", "0:v", "-map", "1:a",
         "-af", f"loudnorm=I=-14:TP=-1:LRA=11,afade=out:st={max(0, total - 0.4):.3f}:d=0.4",
         "-c:v", "libx264", "-preset", "slow", "-crf", "17", "-profile:v", "high", "-level", "4.2",
         "-maxrate", "20M", "-bufsize", "30M", "-g", str(FPS), "-bf", "2",
         "-colorspace", "bt709", "-color_primaries", "bt709", "-color_trc", "bt709",
         "-pix_fmt", "yuv420p", "-r", str(FPS),
         "-c:a", "aac", "-b:a", "256k", "-ar", "48000", "-movflags", "+faststart", "-t", f"{total:.3f}", str(out_tmp)])
    pathlib.Path(out_path).parent.mkdir(parents=True, exist_ok=True)
    shutil.copy(out_tmp, out_path)
    thumb = pathlib.Path(out_path).with_suffix(".jpg")
    best_thumb(src, crop, moment, tmp, thumb, str(out_tmp), impact_t)
    shutil.rmtree(tmp, ignore_errors=True)
    raw = sum(s["dur"] for s in segs if s["kind"] == "norm" and s.get("var", "wide") == "wide")
    return dict(path=str(out_path), thumb=str(thumb), cover_ms=int(impact_t * 1000), duration=round(total, 2), template=template,
                raw_share=round(raw / total, 2), longest_shot=round(max([s["dur"] for s in segs if s["kind"] == "norm"] or [0]), 2))
