"""Motion-graphics renderer v3 (approved style, demo kishan_motion_v2, 2026-11-17).

One moment -> one 30-45 s vertical short where the real footage is the hero: the full build-up, the shot,
the reaction and the broadcast replays, cut on the broadcast's own shot changes, each shot with an eased
9:16 crop pan that follows the action. Broadcast-style graphics on top (libass \\move / \\t / \\clip / \\fad):

  intro      match bar colour-wipe + player name letter reveal (first ~2.3 s, over footage)
  lower third player name + match line; a live score panel ONLY when ball-by-ball states are given
  SIX pop    only when the commentary clearly calls a six (or the job says so)
  distance   only when a real distance is known (moment["distance"])
  OUT stamp  only when the commentary clearly says out; dismissal lower-third only with moment["dismissal"]
  REPLAY     chip only on a shot detected as a slow-motion replay of the delivery camera
  fact strip innings numbers from the official title (runs/balls/SR or figures), never invented
  always     top progress bar + @CricKaand corner tag + animated FOLLOW KARO end card
             (button says SUBSCRIBE on the YouTube file, FOLLOW on the IG/FB file)

Safe zones: nothing in the bottom 350 px (y > 1570) and nothing in the right button column (x > 960).
Audio: footage sound + subtle synthesized SFX, two-pass loudnorm to -14 LUFS. One x264 pass for the body,
the end card encoded per platform and joined without re-encoding, so a second platform file costs ~2 s.
"""
import json, math, pathlib, re, shutil, subprocess
import numpy as np
from scipy.io import wavfile
from PIL import ImageFont
from . import sfx, metadata

W, H, FPS, SR = 1080, 1920, 30, 48000
ROOT = pathlib.Path(__file__).resolve().parent.parent
FONTS = ROOT / "fonts"
END = 1.7                       # end card seconds
LEN = (30.0, 45.0)              # target length of the whole short (user, 2026-11-17: "videos ko thoda bada")
CROP_H = 0.875                  # keep the top 87.5% of a landscape frame: drops the broadcast score bar
SAFE_BOTTOM, SAFE_RIGHT = H - 350, 960
GRADE = "colorbalance=rs=-0.03:gs=-0.01:bs=0.05:rh=0.05:gh=0.01:bh=-0.04,eq=contrast=1.08:saturation=1.12:gamma=0.98"
X264 = ["-c:v", "libx264", "-preset", "medium", "-crf", "18", "-profile:v", "high", "-level", "4.2",
        "-x264-params", "keyint=30:min-keyint=30:scenecut=0:bframes=2", "-pix_fmt", "yuv420p",
        "-colorspace", "bt709", "-color_primaries", "bt709", "-color_trc", "bt709"]
PRE = 8.0                                            # seconds of build-up before impact (snapped to a cut)
POST = {"six": 25, "four": 21, "wicket": 23, "catch": 23, "milestone": 26, "finish": 22, "funny": 18, "shot": 21}


def run(cmd):
    r = subprocess.run([str(c) for c in cmd], capture_output=True, text=True)
    if r.returncode:
        raise RuntimeError(" ".join(map(str, cmd))[:500] + "\n" + r.stderr[-1500:])
    return r


def run_bin(cmd):
    r = subprocess.run([str(c) for c in cmd], capture_output=True)
    if r.returncode:
        raise RuntimeError(" ".join(map(str, cmd))[:500] + "\n" + r.stderr.decode(errors="ignore")[-1500:])
    return r.stdout


def probe(src):
    r = run(["ffprobe", "-v", "error", "-select_streams", "v:0", "-show_entries", "stream=width,height:format=duration",
             "-of", "json", src])
    j = json.loads(r.stdout)
    s = j["streams"][0]
    return int(s["width"]), int(s["height"]), float(j["format"]["duration"])


# ---------------------------------------------------------------- ASS helpers (reusable by every template)
NAVY, SAFF, GREEN, WHITE = "&H3A1A0B&", "&H3399FF&", "&H088813&", "&HFFFFFF&"
YEL, RED, MAROON, BLACK, GREY = "&H00C4FF&", "&H2A1CE0&", "&H2E1E7B&", "&H000000&", "&HD8D0C8&"
TEAM_COL = {"IND": SAFF, "WI": MAROON, "AUS": "&H00CCFF&", "ENG": "&H5E2A0C&", "PAK": "&H2E6B00&", "SA": "&H3C7A00&",
            "NZ": "&H202020&", "SL": "&H8B3A0A&", "BAN": "&H4A6A00&", "AFG": "&HA0500A&", "ZIM": "&H1C1CC8&",
            "IRE": "&H3C9A2A&", "NED": "&H0070FF&", "SCO": "&H6E3A12&", "USA": "&H6E2A0A&", "NEP": "&H3020C0&",
            "UAE": "&H2A7A00&"}
FF = {"Anton": "Anton-Regular.ttf", "Bebas Neue": "BebasNeue-Regular.ttf", "Montserrat": "Montserrat-Bold.ttf"}
_FM = {}


def tw(text, font, size, sp=0):
    """libass-equivalent rendered width (libass sizes a font by ascent+descent)."""
    k = (font, size)
    if k not in _FM:
        f0 = ImageFont.truetype(str(FONTS / FF[font]), 100); a, d = f0.getmetrics()
        _FM[k] = ImageFont.truetype(str(FONTS / FF[font]), max(6, int(size * 100 / (a + d))))
    return _FM[k].getlength(text) + sp * len(text)


def fit(text, font, size, maxw, sp=0, lo=20):
    """Largest size <= `size` at which `text` fits `maxw` px on one line."""
    while size > lo and tw(text, font, size, sp) > maxw: size -= 2
    return size


def at(x):
    x = max(0.0, x)
    return f"{int(x // 3600)}:{int(x % 3600 // 60):02d}:{x % 60:05.2f}"


def ms(x): return int(round(x * 1000))


def rect(w, h): return f"m 0 0 l {w} 0 {w} {h} 0 {h}"


def rrect(w, h, r):
    k = r * 0.45
    return (f"m {r} 0 l {w - r} 0 b {w - k} 0 {w} {k} {w} {r} l {w} {h - r} b {w} {h - k} {w - k} {h} {w - r} {h} "
            f"l {r} {h} b {k} {h} 0 {h - k} 0 {h - r} l 0 {r} b 0 {k} {k} 0 {r} 0")


def para(w, h, s): return f"m {s} 0 l {w} 0 {w - s} {h} 0 {h}"     # slanted slab


CIRCLE = "m 0 -40 b 22 -40 40 -22 40 0 b 40 22 22 40 0 40 b -22 40 -40 22 -40 0 b -40 -22 -22 -40 0 -40"


def wipe(x, y, w, h, t0, t1, out=None):
    """\\clip left-to-right reveal between t0..t1 (ms relative to line start), optional wipe-out at `out` (s)."""
    s = f"\\clip({x},{y},{x},{y + h})\\t({ms(t0)},{ms(t1)},\\clip({x},{y},{x + w},{y + h}))"
    if out is not None: s += f"\\t({ms(out)},{ms(out + 0.25)},\\clip({x + w},{y},{x + w},{y + h}))"
    return s


def slide(x, y, dx=-700, dur=0.32):
    """\\move slide-in from dx px to the left."""
    return f"\\move({x + dx},{y},{x},{y},0,{ms(dur)})"


class Ass:
    def __init__(self, offset=0.0, clip_to=None):
        self.L, self.off, self.lim = [], offset, clip_to

    def d(self, layer, a, b, tags, body="", style="Fx"):
        a, b = a - self.off, b - self.off
        if self.lim is not None: b = min(b, self.lim)
        if b - a > 0.005 and b > 0:
            self.L.append(f"Dialogue: {layer},{at(a)},{at(b)},{style},,0,0,0,,{{{tags}}}{body}")

    def shape(self, layer, a, b, x, y, draw, col, extra="", alpha="00"):
        self.d(layer, a, b, f"\\an7\\pos({x},{y})\\bord0\\shad0\\1c{col}\\1a&H{alpha}&{extra}\\p1", draw)

    def text(self, layer, a, b, tags, s, font="Montserrat", size=40, col=WHITE, sp=0):
        self.d(layer, a, b, f"\\fn{font}\\fs{size}\\fsp{sp}\\1c{col}\\bord0\\shad0{tags}", s)

    def write(self, path):
        head = (f"[Script Info]\nScriptType: v4.00+\nPlayResX: {W}\nPlayResY: {H}\nWrapStyle: 2\nScaledBorderAndShadow: yes\n\n"
                "[V4+ Styles]\nFormat: Name, Fontname, Fontsize, PrimaryColour, SecondaryColour, OutlineColour, BackColour, "
                "Bold, Italic, Underline, StrikeOut, ScaleX, ScaleY, Spacing, Angle, BorderStyle, Outline, Shadow, Alignment, "
                "MarginL, MarginR, MarginV, Encoding\n"
                "Style: Fx,Montserrat,40,&H00FFFFFF,&H00FFFFFF,&H00000000,&H80000000,1,0,0,0,100,100,0,0,1,0,0,7,0,0,0,1\n\n"
                "[Events]\nFormat: Layer, Start, End, Style, Name, MarginL, MarginR, MarginV, Effect, Text\n")
        pathlib.Path(path).write_text(head + "\n".join(self.L) + "\n")


def clean(s):
    return re.sub(r"\s{2,}", " ", re.sub(r"[^\x20-\x7E\u2022]+", "", metadata._ov(s or ""))).strip()


# ---------------------------------------------------------------- facts (title / commentary / job only)
SIX_RX = r"\b(six|sixes|maximum|into the (crowd|stands|roof|tents)|out of the (ground|park)|over the roof)\b"
SIX_NEG = r"\b(needs?|needed|for) (a )?six\b|\bnot a six\b|\bjust short\b|\bno six\b|\bsix (runs|balls|overs|wickets) (to|needed|left)"
OUT_RX = r"\b(bowled him|clean bowled|bowled|lbw|stumped|run out|caught|he'?s out|that'?s out|gone|wicket|edged and taken|taken)\b"
OUT_NEG = r"\b(dropped|drop|put down|missed|not out|reprieve|overturned|no ball|no-ball|survives|safe|close call)\b"


def facts(m, ov):
    txt = (m.get("text") or "").lower()
    typ = m.get("type", "shot")
    hint = re.sub(r"\\u0026|&amp;", "&", m.get("title_hint") or "")
    ctx = metadata.parse_source_title(hint)
    if m.get("teams"): ctx["teams"] = list(m["teams"])[:2]
    p = clean(m.get("player") or ctx.get("player") or "").upper()
    teams = [t.upper() for t in (ctx.get("teams") or [])][:2]
    ev = ""
    k = ov.get("kicker", "")
    if teams and k.upper().startswith(" VS ".join(teams)):
        ev = k[len(" VS ".join(teams)):].strip(" |")
    elif not teams: ev = k
    else: ev = k.split("|")[-1].strip() if "|" in k else ""
    if not teams and m.get("match"):
        mt = re.split(r"\s+(?:vs?\.?|v)\s+", m["match"], flags=re.I)
        if len(mt) == 2: teams = [metadata.TEAM.get(x.strip().lower(), x.strip()).upper() for x in mt]
    six = bool(m.get("six")) or (typ == "six" and re.search(SIX_RX, txt) and not re.search(SIX_NEG, txt))
    out = bool(m.get("out")) or (typ in ("wicket", "catch") and re.search(OUT_RX, txt) and not re.search(OUT_NEG, txt))
    sm = re.search(r"\b(\d{1,3})(\*?)\s*\(\s*(\d{1,3})\s*\)", hint) or re.search(r"\b(\d{1,3})(\*?)\s*off\s*(\d{1,3})\b", hint, re.I)
    strip = ""
    if sm and 0 < int(sm.group(3)) <= 400:
        r_, st_, b_ = int(sm.group(1)), sm.group(2), int(sm.group(3))
        strip = f"{r_}{st_} ({b_})  \u2022  SR {round(r_ * 100 / b_)}"
    else:
        fm = re.search(r"(?<![\d/])(\d{1,2})/(\d{1,3})(?![\d/])", hint)
        if fm and int(fm.group(1)) <= 10: strip = f"{fm.group(1)}/{fm.group(2)}"
    if strip and p: strip = f"{p.split()[-1]}  {strip}"
    strip = "  \u2022  ".join(clean(x).upper() for x in strip.split("\u2022"))
    return dict(player=p, teams=teams, event=clean(ev).upper(), six=bool(six), out=bool(out),
                distance=m.get("distance"), dismissal=clean(m.get("dismissal") or "").upper(),
                out_player=clean(m.get("out_player") or "").upper(), venue=clean(m.get("venue") or "").upper(),
                bowler=clean(m.get("bowler") or "").upper(), states=m.get("score_states") or [],
                six_sub=clean(m.get("six_sub") or "").upper(), strip=strip.strip())


# ---------------------------------------------------------------- footage analysis (numpy only, cheap)
AW, AH, AFPS = 384, 216, 10


def analyse(src, a, b, vw, vh):
    """Gray 384x216 frames at 10 fps over [a, b] -> broadcast shot cuts, per-shot speed, look signature and
    an action centre (motion + edge energy with a centre prior) at the start and end of each shot."""
    ch = int(vh * CROP_H) if vw * 16 > vh * 9 + 2 else vh
    raw = run_bin(["ffmpeg", "-v", "error", "-ss", f"{a:.3f}", "-t", f"{b - a:.3f}", "-i", src, "-an", "-vf",
               f"crop=iw:{ch}:0:0,fps={AFPS},scale={AW}:{AH}:flags=area,format=gray", "-f", "rawvideo", "-"])
    nfr = len(raw) // (AW * AH)
    F = np.frombuffer(raw[: nfr * AW * AH], np.uint8).reshape(-1, AH, AW).astype(np.float32)
    n = len(F)
    if n < 4: return [dict(t0=a, t1=b, speed=1.0, sig=None, c0=0.5, c1=0.5)]
    d = np.abs(np.diff(F, axis=0))
    dm = d.mean(axis=(1, 2))
    hist = np.stack([np.histogram(f, 16, (0, 256))[0] for f in F]).astype(np.float32) / (AW * AH)
    hd = np.abs(np.diff(hist, axis=0)).sum(1)
    med = np.median(dm) + 1e-3
    cuts = []
    for i in range(len(dm)):
        lo, hi = max(0, i - 5), min(len(dm), i + 6)
        loc = np.median(np.r_[dm[lo:i], dm[i + 1:hi]]) if hi - lo > 1 else med
        if (dm[i] > max(14.0, 3.0 * loc) and hd[i] > 0.25) or hd[i] > 0.55:
            t = a + (i + 1) / AFPS
            if not cuts or t - cuts[-1] > 0.6: cuts.append(t)
    bounds = [a] + cuts + [a + n / AFPS]
    shots = []
    cw = AW * (ch * 9 / 16) / vw                                   # 9:16 crop width in analysis px
    xs = np.arange(AW)
    for t0, t1 in zip(bounds, bounds[1:]):
        i0, i1 = int(round((t0 - a) * AFPS)), int(round((t1 - a) * AFPS))
        i1 = min(i1, n)
        if i1 - i0 < 1: continue
        seg_d = d[i0:max(i0 + 1, i1 - 1)] if i1 - 1 > i0 else d[max(0, i0 - 1):i0 + 1]
        speed = float(np.median(seg_d.mean(axis=(1, 2)))) if len(seg_d) else 0.0
        sig = F[i0:i1].mean(0)[::12, ::12].ravel()
        sig = (sig - sig.mean()) / (sig.std() + 1e-3)

        def centre(j0, j1):
            j1 = max(j1, j0 + 1)
            mot = d[max(0, j0):min(len(d), j1)].mean(axis=(0, 1)) if j0 < len(d) else np.zeros(AW)
            fr = F[j0:j1].mean(0)
            edge = np.abs(np.diff(fr, axis=1)).mean(0); edge = np.r_[edge, edge[-1]]
            e = mot / (mot.mean() + 1e-3) + 0.35 * edge / (edge.mean() + 1e-3)
            k = int(cw); cs = np.convolve(e, np.ones(k) / k, "valid")      # window score for each left edge
            cx = (np.arange(len(cs)) + k / 2) / AW
            sc = cs / (cs.mean() + 1e-6) - 1.6 * np.abs(cx - 0.5)
            c = float(cx[int(sc.argmax())])
            return float(np.clip(0.5 + (c - 0.5) * 0.85, 0.30, 0.70))       # damped toward the centre
        L = i1 - i0
        q = max(1, L * 2 // 5)
        c0, c1 = centre(i0, i0 + q), centre(i1 - q, i1)
        if abs(c1 - c0) < 0.035 or (t1 - t0) < 1.2: c0 = c1 = (c0 + c1) / 2
        shots.append(dict(t0=t0, t1=t1, speed=speed, sig=sig, c0=c0, c1=c1))
    return shots


def sim(a, b):
    if a is None or b is None: return 0.0
    return float(np.dot(a, b) / len(a))


def pick_window(m, shots, dur):
    """Footage window around the impact: start on the cut that opens the build-up, end after reaction +
    replays, before the next live delivery when one is detected. -> (S, E, replay_shots)"""
    I = float(m["impact"]); typ = m.get("type", "shot")
    contain = lambda t: next((s for s in shots if s["t0"] <= t < s["t1"]), shots[0] if t < shots[0]["t0"] else shots[-1])
    if m.get("exact") and m.get("start") is not None and m.get("end") is not None:
        S, E = float(m["start"]), float(m["end"])
    else:
        s0 = contain(I - PRE)
        S = s0["t0"] if I - s0["t0"] <= PRE + 5 else I - PRE
        if I - S < 4.5: S = max(0.0, I - PRE)
        E = I + POST.get(typ, 21)
        nb = [s["t1"] for s in shots if E - 4 <= s["t1"] <= E + 3]
        if nb: E = min(nb, key=lambda x: abs(x - E))
    S = max(0.0, S); E = min(dur - 0.05, E)
    deliv = contain(I - 1.5)
    base = np.median([s["speed"] for s in shots if s["t1"] <= I + 0.5] or [deliv["speed"]]) + 1e-3
    replays = []
    for s in shots:
        if s["t0"] < I + 3 or s["t0"] >= E or s is deliv: continue
        look = sim(s["sig"], deliv["sig"])
        r = s["speed"] / base
        if look > 0.75 and r < 0.6 and s["t1"] - s["t0"] >= 1.5:
            replays.append(s)
        elif not m.get("exact") and look > 0.8 and r >= 0.8 and s["t0"] > I + 8 and s["t1"] - s["t0"] >= 2.5 \
                and s["t0"] - S >= LEN[0] - END - 6:
            E = s["t0"]; break                                     # next live delivery: stop before it
    lo_f, hi_f = LEN[0] - END, LEN[1] - END
    if E - S > hi_f: E = S + hi_f
    if E - S < lo_f and not m.get("exact"):                         # too short: stretch both ways within source
        need = lo_f - (E - S)
        E = min(dur - 0.05, E + need * 0.7); S = max(0.0, S - (lo_f - (E - S)))
        E = min(dur - 0.05, S + max(E - S, min(lo_f, dur - S)))
    replays = [s for s in replays if s["t0"] < E]
    return S, E, replays


def crop_expr(shots, S, E, vw, vh):
    """Piecewise crop-x expression over output time: per shot an eased (smoothstep) pan c0 -> c1."""
    ch = int(vh * CROP_H) // 2 * 2
    cw = int(ch * 9 / 16) // 2 * 2
    px = lambda c: int(min(max(c * vw - cw / 2, 0), vw - cw))
    parts, prev = [], None
    for s in shots:
        if s["t1"] <= S or s["t0"] >= E: continue
        t0, t1 = max(s["t0"], S) - S, min(s["t1"], E) - S
        x0, x1 = px(s["c0"]), px(s["c1"])
        if x0 == x1: e = str(x0)
        else:
            dd = max(0.4, t1 - t0)
            p = f"min(max((t-{t0:.3f})/{dd:.3f}\\,0)\\,1)"
            e = f"{x0}+({x1 - x0})*(3*pow({p}\\,2)-2*pow({p}\\,3))"
        parts.append((t1, e))
        prev = x1
    if not parts: return f"{px(0.5)}", cw, ch, px(0.5)
    expr = parts[-1][1]
    for t1, e in reversed(parts[:-1]):
        expr = f"if(lt(t\\,{t1:.3f})\\,{e}\\,{expr})"
    return expr, cw, ch, prev


# ---------------------------------------------------------------- graphics
def build_body(F, ov, foot, total, imp, replays_out, end_reaction):
    """Every graphic over the footage part (0..foot). Times in output seconds."""
    A = Ass()
    # constant: progress bar + corner tag
    A.shape(1, 0, foot, 0, 0, rect(W, 9), WHITE, alpha="C0")
    A.shape(2, 0, foot, 0, 0, rect(W, 9), SAFF, f"\\clip(0,0,0,9)\\t(0,{ms(foot)},\\clip(0,0,{int(W * foot / total)},9))")
    A.shape(3, 2.45, foot - 0.05, 60, 156, rect(8, 34), SAFF, "\\fad(300,200)")
    A.text(3, 2.45, foot - 0.05, "\\an4\\pos(80,173)\\fad(300,200)\\1a&H30&\\shad2\\4a&H80&", "@CricKaand", size=30, sp=1)

    # intro: match bar wipe + name letter reveal
    out_t = 2.0
    teams = F["teams"]
    label = "  vs  ".join(teams) if len(teams) == 2 else ""
    if F["event"]: label = (label + "   \u2022   " + F["event"]) if label else F["event"]
    bx, by, bh = 60, 196, 84
    if label:
        lsz = fit(label, "Montserrat", 44, SAFE_RIGHT - bx - 140, 3)
        lw = tw(label, "Montserrat", lsz, 3)
        chip2 = len(teams) == 2
        bw = int(26 + lw + 46 + (34 if chip2 else 0))
        cl = lambda t0, t1: wipe(bx, by, bw, bh, t0, t1, out_t)
        A.shape(4, 0, 2.3, bx, by, rect(bw, bh), SAFF, cl(0.0, 0.22))
        A.shape(5, 0, 2.3, bx, by, rect(bw - 10, bh), NAVY, cl(0.10, 0.40))
        if teams and teams[0] == "IND":
            for k, c in enumerate((SAFF, WHITE, GREEN)):
                A.shape(6, 0.30, 2.3, bx, by + k * bh // 3, rect(14, bh // 3 + 1), c, cl(0.10, 0.40))
        elif teams:
            A.shape(6, 0.30, 2.3, bx, by, rect(14, bh), TEAM_COL.get(teams[0], WHITE), cl(0.10, 0.40))
        if chip2:
            A.shape(6, 0.30, 2.3, bx + bw - 34, by, rect(24, bh), TEAM_COL.get(teams[1], WHITE), cl(0.10, 0.40))
        A.text(7, 0.25, 2.3, f"\\an4\\pos({bx + 34},{by + bh // 2 + 1})" + cl(0.25, 0.60), label, size=lsz, sp=3)
    name = F["player"] or (" VS ".join(teams) if len(teams) == 2 else "")
    if name:
        nsz = fit(name, "Anton", 150, SAFE_RIGHT - 60 - 20, 4, lo=70)
        nw = tw(name, "Anton", nsz, 4)
        x0, ny = 60, 470
        for k, ch in enumerate(name):
            if ch == " ": continue
            xk = x0 + tw(name[:k], "Anton", nsz, 4)
            t0 = 0.38 + k * 0.035
            A.text(8, t0, 2.3, f"\\an1\\move({xk:.0f},{ny + 50},{xk:.0f},{ny},0,220)\\fad(140,0)"
                   f"\\t({ms(out_t - t0 + 0.05)},{ms(out_t - t0 + 0.3)},\\1a&HFF&\\4a&HFF&)\\shad4\\4c{BLACK}\\4a&H70&",
                   ch, font="Anton", size=nsz, sp=4)
        uy = ny + 14
        A.shape(8, 0.80, 2.3, x0, uy, rect(int(nw), 10), SAFF,
                f"\\clip({x0},{uy},{x0},{uy + 10})\\t(0,300,\\accel0.5\\clip({x0},{uy},{x0 + int(nw)},{uy + 10}))"
                f"\\t({ms(out_t - 0.8)},{ms(out_t - 0.55)},\\clip({x0 + int(nw)},{uy},{x0 + int(nw)},{uy + 10}))")
        if F["venue"]:
            A.text(8, 1.0, 2.3, f"\\an7\\pos({x0},{uy + 26})\\fad(200,250)\\shad2\\4a&H60&", F["venue"],
                   size=fit(F["venue"], "Montserrat", 32, 860, 3), sp=3, col=GREY)

    # lower third: name + match line; score panel only with real ball-by-ball states
    lx, ly, lh = 60, 1398, 112
    surname = (F["player"].split() or [""])[-1]
    sub = f"v {F['bowler']}" if F["bowler"] else ("  vs  ".join(teams) if len(teams) == 2 else F["event"])
    states = [s for s in F["states"] if len(s) == 3]
    has_score = bool(states)
    lt_a = 2.4
    if has_score: lt_b = foot - 0.2
    else: lt_b = min(foot - 0.2, lt_a + 6.5, imp - 0.3 if imp - 0.3 > lt_a + 2.5 else 99)
    if F["out"]: lt_b = min(lt_b, imp)
    nsz2 = fit(surname, "Bebas Neue", 70, 420, 2, lo=40) if surname else 70
    npw = int(max(tw(surname, "Bebas Neue", nsz2, 2), tw(sub, "Montserrat", 26, 1)) + 44)
    spx, spw = lx + 14 + npw, 214

    def lt_frame(a, b, accent, anim=True, score_panel=True):
        mv = (lambda x, y: slide(x, y)) if anim else (lambda x, y: f"\\pos({x},{y})")
        outro = f"\\t({ms(b - a - 0.25)},{ms(b - a)},\\1a&HFF&)" if anim else ""
        for k, c in enumerate((SAFF, WHITE, GREEN)):
            A.d(11, a, b, f"\\an7{mv(lx, ly + k * lh // 3)}\\bord0\\shad0\\1c{c}{outro}\\p1", rect(14, lh // 3 + 1))
        A.d(10, a, b, f"\\an7{mv(lx + 14, ly)}\\bord0\\shad3\\4c{BLACK}\\4a&H90&\\1c{NAVY}\\1a&H10&\\fad(0,250)\\p1", rect(npw, lh))
        if score_panel:
            A.d(10, a, b, f"\\an7{mv(spx, ly)}\\bord0\\shad3\\4c{BLACK}\\4a&H90&\\1c{accent}\\fad(0,250)\\p1", rect(spw, lh))
        return mv

    if surname and lt_b - lt_a > 2.0 and lx + 14 + npw + (spw if has_score else 0) < SAFE_RIGHT:
        mv = lt_frame(lt_a, lt_b, YEL, score_panel=has_score)
        A.text(12, lt_a, lt_b, f"\\an7{mv(lx + 36, ly + 8)}\\fad(0,250)", surname, font="Bebas Neue", size=nsz2, sp=2)
        if sub: A.text(12, lt_a, lt_b, f"\\an7{mv(lx + 38, ly + 72)}\\fad(0,250)", sub, size=26, sp=1, col=GREY)
        if has_score:
            clip = f"\\clip({spx},{ly},{spx + spw},{ly + lh})"
            rcx, bcx, cy = spx + 82, spx + 166, ly + lh // 2 + 2
            st = sorted((max(lt_a, float(t)), int(r), int(b)) for t, r, b in states)
            for k, (t0, r, bl) in enumerate(st):
                t1 = st[k + 1][0] if k + 1 < len(st) else lt_b
                for (x, s_, fnt, sz) in ((rcx, str(r), "Anton", 92), (bcx, f"({bl})", "Montserrat", 44)):
                    tg = f"\\an5\\pos({x},{cy})\\fad(250,0)" if k == 0 else f"\\an5\\move({x},{cy + 70},{x},{cy},0,170)"
                    A.text(13, t0, t1, tg + clip, s_, font=fnt, size=sz, col=BLACK)
                    if k + 1 < len(st):
                        A.text(13, t1, t1 + 0.17, f"\\an5\\move({x},{cy},{x},{cy - 70},0,170)" + clip, s_, font=fnt, size=sz, col=BLACK)
                if k and r != st[k - 1][1]:
                    A.shape(14, t0, t0 + 0.35, spx, ly, rect(spw, lh), WHITE, "\\fad(0,300)", alpha="70")

    # SIX pop + optional distance meter
    if F["six"]:
        t0, t1 = imp + 0.6, imp + 2.05
        sw, sh, cy = 600, 230, 860
        sx = 540 - sw // 2
        A.shape(20, t0, t1, sx, cy - sh // 2, para(sw, sh, 60), SAFF,
                f"\\clip({sx},0,{sx},{H})\\t(0,180,\\accel0.6\\clip({sx},0,{sx + sw},{H}))"
                f"\\t({ms(t1 - t0 - 0.22)},{ms(t1 - t0)},\\clip({sx + sw},0,{sx + sw},{H}))\\shad6\\4c{BLACK}\\4a&H80&")
        A.shape(21, t0 + 0.05, t1, sx + 30, cy + sh // 2 - 16, rect(sw - 120, 8), NAVY, "\\fad(120,150)")
        A.text(22, t0 + 0.04, t1, f"\\an5\\pos(540,{cy - 6})\\fscx30\\fscy30\\t(0,140,\\accel0.7\\fscx118\\fscy118)"
               f"\\t(140,280,\\fscx100\\fscy100)\\fad(60,180)\\t({ms(t1 - t0 - 0.25)},{ms(t1 - t0)},\\fscx88\\fscy88)"
               f"\\shad5\\4c{NAVY}\\4a&H40&", "SIX", font="Anton", size=250, sp=12)
        if F["six_sub"]:
            A.d(22, t0 + 0.22, t1, f"\\an8\\fnMontserrat\\fs40\\fsp4\\1c{WHITE}\\bord0\\shad3\\4c{BLACK}\\4a&H50&"
                f"\\move(540,{cy + sh // 2 + 40},540,{cy + sh // 2 + 18},0,220)\\fad(200,180)", F["six_sub"])
        try: dist = int(round(float(F["distance"] or 0)))
        except (TypeError, ValueError): dist = 0
        if 40 <= dist <= 130:
            mx, my, mw, mh = 540 - 260, 1080, 520, 170
            m0, m1 = t0 + 0.30, t0 + 2.6
            A.shape(23, m0, m1, mx, my, rrect(mw, mh, 18), NAVY, f"\\fad(180,180)\\1a&H18&\\shad4\\4c{BLACK}\\4a&H80&")
            A.text(24, m0, m1, f"\\an7\\pos({mx + 34},{my + 22})\\fad(180,180)", "SIX DISTANCE", size=28, sp=3, col=GREY)
            bar_x, bar_y, bar_w = mx + 34, my + mh - 34, mw - 68
            A.shape(24, m0, m1, bar_x, bar_y, rect(bar_w, 12), WHITE, "\\fad(180,180)", alpha="B0")
            ca, cd = m0 + 0.10, 0.95
            fill = int(bar_w * min(1.0, dist / 100))
            A.shape(25, ca, m1, bar_x, bar_y, rect(bar_w, 12), YEL,
                    f"\\clip({bar_x},{bar_y},{bar_x},{bar_y + 12})\\t(0,{ms(cd)},0.4,\\clip({bar_x},{bar_y},{bar_x + fill},{bar_y + 12}))\\fad(0,180)")
            nfr = int(cd * 15)
            for k in range(nfr + 1):
                a_ = ca + k / 15; b_ = ca + (k + 1) / 15 if k < nfr else m1
                v = int(round(dist * (1 - (1 - k / nfr) ** 2.4)))
                tg = f"\\an9\\pos({mx + mw - 34},{my + 6})" + ("\\fad(0,180)\\t(0,120,\\fscx112\\fscy112)\\t(120,260,\\fscx100\\fscy100)" if k == nfr else "")
                A.text(24, a_, b_, tg, f"{v}{{\\fs56}} M", font="Anton", size=104, col=YEL)

    # OUT stamp + dismissal lower-third (only with a known dismissal)
    if F["out"]:
        oy, ow, oh = 700, 440, 210
        o0, o1 = imp + 0.1, imp + 1.55
        A.d(30, o0, o1, f"\\an5\\move(1500,{oy},540,{oy},0,200)\\frz-7\\1c{RED}\\bord8\\3c{WHITE}\\shad6\\4c{BLACK}\\4a&H70&"
            f"\\t(200,290,\\fscx110\\fscy110)\\t(290,400,\\fscx100\\fscy100)\\fad(0,200)\\p1", rrect(ow, oh, 22))
        A.text(31, o0, o1, f"\\an5\\move(1500,{oy + 4},540,{oy + 4},0,200)\\frz-7\\t(200,290,\\fscx110\\fscy110)"
               f"\\t(290,400,\\fscx100\\fscy100)\\fad(0,200)", "OUT", font="Anton", size=190, sp=14)
        who = (F["out_player"] or "").split()[-1:] or []
        if F["dismissal"] and who:
            d0, d1 = imp, min(foot - 0.1, imp + 5.0)
            dw = int(max(tw(who[0], "Bebas Neue", 70, 2), tw(F["dismissal"], "Montserrat", 26, 1)) + 44)
            if lx + 14 + dw < SAFE_RIGHT:
                for k, c in enumerate((SAFF, WHITE, GREEN)):
                    A.d(11, d0, d1, f"\\an7\\pos({lx},{ly + k * lh // 3})\\bord0\\shad0\\1c{c}\\fad(150,200)\\p1", rect(14, lh // 3 + 1))
                A.d(10, d0, d1, f"\\an7\\pos({lx + 14},{ly})\\bord0\\shad3\\4c{BLACK}\\4a&H90&\\1c{RED}\\fad(150,200)\\p1", rect(dw, lh))
                A.text(12, d0, d1, f"\\an7\\pos({lx + 36},{ly + 8})\\fad(150,200)", who[0], font="Bebas Neue", size=70, sp=2)
                A.text(12, d0, d1, f"\\an7\\pos({lx + 38},{ly + 72})\\fad(150,200)", F["dismissal"], size=26, sp=1)

    # REPLAY chips
    for r0, r1 in replays_out:
        r0, r1 = r0 + 0.05, min(r1 - 0.05, r0 + 3.0)
        if r1 - r0 < 0.8: continue
        A.shape(15, r0, r1, 60, 214, rect(170, 48), RED, "\\clip(60,214,60,262)\\t(0,200,\\clip(60,214,230,262))\\fad(0,150)")
        A.text(16, r0 + 0.1, r1, "\\an4\\pos(78,239)\\fad(150,150)", "REPLAY", size=30, sp=4)

    # fact strip: innings numbers from the official title, over the reaction
    if F["strip"]:
        f0 = max(imp + 3.0, end_reaction - 4.5); f1 = min(foot - 0.1, f0 + 4.0)
        fsz = fit(F["strip"], "Montserrat", 34, SAFE_RIGHT - lx - 60, 2)
        fw = int(tw(F["strip"], "Montserrat", fsz, 2) + 50)
        if f1 - f0 > 1.5:
            A.shape(15, f0, f1, lx, ly - 70, rect(fw, 58), WHITE,
                    f"\\clip({lx},{ly - 70},{lx},{ly - 12})\\t(0,240,\\clip({lx},{ly - 70},{lx + fw},{ly - 12}))\\fad(0,150)")
            A.text(16, f0 + 0.12, f1, f"\\an4\\pos({lx + 25},{ly - 40})\\fad(150,150)", F["strip"], size=fsz, sp=2, col=NAVY)
    return A


def build_end(foot, total, button):
    """End card (0..END), progress bar continuing from where the body left it."""
    A = Ass()
    e = total - foot
    x0 = int(W * foot / total)
    A.shape(1, 0, e, 0, 0, rect(W, 9), WHITE, alpha="C0")
    A.shape(2, 0, e, 0, 0, rect(W, 9), SAFF, f"\\clip(0,0,{x0},9)\\t(0,{ms(e)},\\clip(0,0,{W},9))")
    fk, fsz = "FOLLOW KARO", 132
    fx = 540 - tw(fk, "Anton", fsz, 6) / 2
    for k, ch in enumerate(fk):
        if ch == " ": continue
        xk = fx + tw(fk[:k], "Anton", fsz, 6) + tw(ch, "Anton", fsz, 6) / 2
        t0 = 0.05 + k * 0.03
        A.text(40, t0, e, f"\\an2\\pos({xk:.0f},820)\\fscx0\\fscy0\\t(0,150,\\fscx120\\fscy120)\\t(150,260,\\fscx100\\fscy100)"
               f"\\shad4\\4c{BLACK}\\4a&H60&", ch, font="Anton", size=fsz, sp=6)
    A.shape(40, 0.35, e, 400, 836, rect(280, 8), SAFF, "\\clip(400,836,400,844)\\t(0,250,\\clip(400,836,680,844))")
    A.text(40, 0.30, e, "\\an8\\move(540,960,540,880,0,300)\\fad(200,0)\\shad3\\4a&H60&", "@CricKaand", size=74, sp=2, col=YEL)
    bsz = fit(button, "Montserrat", 52, 440, 5)
    pop = "\\fscx0\\fscy0\\t(0,160,\\fscx114\\fscy114)\\t(160,280,\\fscx100\\fscy100)\\t(820,900,\\fscx94\\fscy94)\\t(900,1000,\\fscx100\\fscy100)"
    A.d(41, 0.55, e, f"\\an5\\pos(540,1100)\\bord0\\shad6\\4c{BLACK}\\4a&H70&\\1c{RED}{pop}\\p1", rrect(540, 128, 64))
    A.d(42, 0.55, e, f"\\an5\\pos(540,1102)\\fnMontserrat\\fs{bsz}\\fsp5\\1c{WHITE}\\bord0\\shad0{pop}", button)
    A.d(43, 1.33, e, f"\\an5\\pos(660,1118)\\bord0\\shad0\\1c{WHITE}\\1a&H40&\\fscx20\\fscy20\\t(0,350,\\fscx160\\fscy160\\1a&HFF&)\\p1", CIRCLE)
    return A


# ---------------------------------------------------------------- audio
def loudnorm(inp, out):
    """Two-pass EBU R128 to -14 LUFS / -1.5 dBTP."""
    tgt = "I=-14:TP=-1.5:LRA=11"
    r = subprocess.run(["ffmpeg", "-hide_banner", "-i", str(inp), "-af", f"loudnorm={tgt}:print_format=json", "-f", "null", "-"],
                       capture_output=True, text=True)
    js = r.stderr[r.stderr.rfind("{"): r.stderr.rfind("}") + 1]
    try:
        j = json.loads(js)
        af = (f"loudnorm={tgt}:measured_I={j['input_i']}:measured_TP={j['input_tp']}:measured_LRA={j['input_lra']}"
              f":measured_thresh={j['input_thresh']}:offset={j['target_offset']}:linear=true")
    except Exception:
        af = f"loudnorm={tgt}"
    run(["ffmpeg", "-y", "-v", "error", "-i", inp, "-af", af + f",aresample={SR}", "-ar", str(SR), "-c:a", "pcm_s16le", out])


def build_audio(src, S, foot, total, dur, F, imp, tmp):
    a1 = min(dur, S + total + 0.5)
    run(["ffmpeg", "-y", "-v", "error", "-ss", f"{S:.3f}", "-t", f"{a1 - S:.3f}", "-i", src, "-vn", "-ac", "2", "-ar", str(SR),
         str(tmp / "src.wav")])
    _, a = wavfile.read(str(tmp / "src.wav")); a = a.astype(np.float32) / 32768.0
    if a.ndim == 1: a = np.stack([a, a], 1)
    N = int(math.ceil(total * SR)); mix = np.zeros((N, 2), np.float32)
    nf = int(foot * SR)
    body = a[:nf]; mix[:len(body)] += body
    tail = a[nf:N]
    if len(tail):                                              # muffled crowd under the end card
        tail = sfx.lp(tail, 900) * 0.6 * np.linspace(1, 0, len(tail))[:, None]
        mix[nf:nf + len(tail)] += tail
    k = int(0.04 * SR)
    if len(body) > k: mix[nf - k:nf] *= np.linspace(1, 0.6, k)[:, None]

    def put(t, x, g):
        i = int(max(0, t) * SR); x = x[: max(0, N - i)] * g
        mix[i:i + len(x)] += x[:, None]
    put(0.0, sfx.whoosh(0.5), 0.22)
    if F["six"]: put(imp + 0.56, sfx.whoosh(0.32), 0.18)
    if F["out"]: put(imp + 0.08, sfx.boom(0.9, 70, 38, 0.30), 1.0)
    put(foot - 0.12, sfx.whoosh(0.45), 0.20)
    put(foot + 0.55, sfx.tick(1800, 0.05), 0.35)
    wavfile.write(str(tmp / "mix.wav"), SR, (np.clip(mix, -1, 1) * 32767).astype(np.int16))
    loudnorm(tmp / "mix.wav", tmp / "final.wav")


# ---------------------------------------------------------------- main
def render(src, moment, out_path, tmp, ov=None):
    """-> dict(path, yt_path, duration, impact_out, footage, shots, longest_shot, window)"""
    tmp = pathlib.Path(tmp); tmp.mkdir(parents=True, exist_ok=True)
    vw, vh, dur = probe(src)
    ov = ov or metadata.overlay(moment)
    F = facts(moment, ov)
    I = float(moment["impact"])
    land = vw * 16 > vh * 9 + 2
    a0, a1 = max(0.0, I - 16), min(dur, I + 36)
    shots = analyse(src, a0, a1, vw, vh) if land else [dict(t0=a0, t1=a1, speed=1, sig=None, c0=0.5, c1=0.5)]
    S, E, reps = pick_window(moment, shots, dur)
    n_body = max(1, int(round((E - S) * FPS))); foot = n_body / FPS
    n_end = int(round(END * FPS)); total = foot + n_end / FPS
    imp = I - S
    reps_out = [(s["t0"] - S, s["t1"] - S) for s in reps]
    used = [s for s in shots if s["t1"] > S and s["t0"] < E]
    end_reaction = min(foot, max([s["t1"] - S for s in used if s["t0"] - S < imp + 12] or [foot]))
    if land:
        expr, cw, ch, last_x = crop_expr(shots, S, E, vw, vh)
        crop = f"crop={cw}:{ch}:'{expr}':0"
        crop_end = f"crop={cw}:{ch}:{last_x}:0"
    else:
        crop = crop_end = f"scale={W}:{H}:force_original_aspect_ratio=increase,crop={W}:{H}"
    body = build_body(F, ov, foot, total, imp, reps_out, end_reaction)
    body.write(tmp / "body.ass")
    fd = f"fontsdir={FONTS}"
    vf = (f"{crop},scale={W}:{H}:flags=lanczos,unsharp=5:5:0.5:5:5:0.0,setsar=1,fps={FPS},{GRADE},vignette=PI/7,"
          f"fade=in:st=0:d=0.12,ass={tmp / 'body.ass'}:{fd}")
    run(["ffmpeg", "-y", "-v", "error", "-ss", f"{S:.3f}", "-t", f"{foot + 0.4:.3f}", "-i", src, "-an", "-vf", vf,
         "-frames:v", n_body, *X264, "-f", "mpegts", tmp / "body.ts"])
    # end card background: the moment's continuing footage, blurred and dimmed (frozen if the source ends)
    es = min(E, max(0.0, dur - END - 0.1))
    evf = (f"{crop_end},scale={W}:{H},setsar=1,fps={FPS},tpad=stop_mode=clone:stop_duration={END},boxblur=28:2,"
           f"eq=brightness=-0.30:saturation=0.55,{GRADE},vignette=PI/7,fade=out:st={n_end / FPS - 0.25:.3f}:d=0.25")
    build_audio(src, S, foot, total, dur, F, imp, tmp)
    outs = {}
    for plat, button in (("main", "FOLLOW"), ("yt", "SUBSCRIBE")):
        build_end(foot, total, button).write(tmp / f"end_{plat}.ass")
        run(["ffmpeg", "-y", "-v", "error", "-ss", f"{es:.3f}", "-t", f"{END + 0.3:.3f}", "-i", src, "-an",
             "-vf", evf + f",ass={tmp / f'end_{plat}.ass'}:{fd}", "-frames:v", n_end, *X264, "-f", "mpegts", tmp / f"end_{plat}.ts"])
        (tmp / f"list_{plat}.txt").write_text(f"file '{tmp / 'body.ts'}'\nfile '{tmp / f'end_{plat}.ts'}'\n")
        o = tmp / f"final_{plat}.mp4"
        run(["ffmpeg", "-y", "-v", "error", "-f", "concat", "-safe", "0", "-i", tmp / f"list_{plat}.txt", "-i", tmp / "final.wav",
             "-map", "0:v", "-map", "1:a", "-c:v", "copy", "-c:a", "aac", "-b:a", "192k", "-ar", str(SR),
             "-movflags", "+faststart", "-t", f"{total:.3f}", o])
        outs[plat] = o
    out_path = pathlib.Path(out_path); out_path.parent.mkdir(parents=True, exist_ok=True)
    yt_path = out_path.with_name(out_path.stem + "_yt.mp4")
    shutil.copy(outs["main"], out_path); shutil.copy(outs["yt"], yt_path)
    lens = [min(s["t1"], E) - max(s["t0"], S) for s in used]
    return dict(path=str(out_path), yt_path=str(yt_path), duration=round(total, 2), impact_out=imp, footage=round(foot, 2),
                shots=len(used), longest_shot=round(max(lens or [foot]), 2), window=(round(S, 2), round(E, 2)),
                replays=len(reps), facts={k: v for k, v in F.items() if k != "states"})
