"""Find the big moments in a highlights video automatically.
Signals: commentary transcript keywords (.srt, optional) + crowd/commentary loudness peaks.
Output: list of moments {start, end, impact, type, score, text} sorted by score."""
import re, subprocess, pathlib
import numpy as np

KW = [
    ("milestone", r"\b(hundred|century|ton|fifty|half[- ]century|milestone|double hundred|record)\b", 3.0),
    ("finish", r"\b(wins? it|won it|win the match|victory|finish(es|ed)? (it|off)|seal(s|ed) it)\b", 3.0),
    ("wicket", r"\b(bowled|lbw|stumped|run out|wicket|timber|cleaned (him )?up|knocked over|he'?s out|that'?s out)\b", 2.6),
    ("catch", r"\b(catch|caught|taken|grab(bed)?|stunner|screamer|blinder)\b", 2.4),
    ("six", r"\b(six|sixes|maximum|into the (crowd|stands|tents|roof)|out of the (ground|park)|huge hit)\b", 2.2),
    ("funny", r"\b(funny|comical|laugh|drama|chaos|unbelievable scenes|oh no)\b", 1.2),
    ("four", r"\b(four|boundary|races away|cracking shot)\b", 1.0),
    ("shot", r"\b(what a shot|glorious|sublime|magnificent|incredible|scoop|ramp|switch hit|helicopter)\b", 1.4),
]
PRE = {"six": 7, "four": 6, "wicket": 6, "catch": 6, "milestone": 9, "finish": 14, "funny": 5, "shot": 6}
POST = {"six": 9, "four": 6, "wicket": 8, "catch": 8, "milestone": 14, "finish": 12, "funny": 7, "shot": 7}


def _ts(x):
    h, m, r = x.replace(",", ".").split(":"); return int(h) * 3600 + int(m) * 60 + float(r)


def parse_srt(text):
    ev = []
    for b in re.split(r"\n\s*\n", text.strip()):
        l = [x for x in b.strip().splitlines() if x.strip()]
        for i, line in enumerate(l):
            if "-->" in line:
                a, b2 = [s.strip().split()[0] for s in line.split("-->")]
                ev.append((_ts(a), _ts(b2), " ".join(l[i + 1:]).strip()))
                break
    return ev


def loudness(src, rate=50):
    """RMS envelope, `rate` values per second."""
    pcm = subprocess.run(["ffmpeg", "-v", "error", "-i", src, "-ac", "1", "-ar", "8000", "-f", "s16le", "-"],
                         capture_output=True).stdout
    x = np.frombuffer(pcm, np.int16).astype(np.float32) / 32768
    hop = 8000 // rate
    n = len(x) // hop
    if n == 0:
        return np.zeros(1), rate
    env = np.sqrt((x[: n * hop].reshape(n, hop) ** 2).mean(1) + 1e-9)
    k = np.ones(rate // 5) / (rate // 5)
    return np.convolve(env, k, "same"), rate


def duration(src):
    r = subprocess.run(["ffprobe", "-v", "error", "-show_entries", "format=duration", "-of", "csv=p=0", src],
                       capture_output=True, text=True)
    return float(r.stdout.strip() or 0)


IMPACT = {"milestone": 1.0, "finish": 1.0, "wicket": 0.7, "catch": 0.6, "six": 0.5, "shot": 0.0, "four": -0.3, "funny": -0.6}


def find(src, srt_path=None, max_n=6, min_gap=30, title="", bias=None):
    """Rank = commentary keyword weight + crowd/commentary loudness spike (capped) + star player named in the
    commentary around the moment (or in the source title) + moment-type impact + learned bias from our own
    uploads' views (bias = {"type": {six: 1.1, ...}, "player": {kohli: 1.2}}; multipliers, 1.0 = neutral)."""
    from .filter import star_in
    bias = bias or {}
    tstar = star_in(title)
    dur = duration(src)
    env, rate = loudness(src)
    z = (env - np.median(env)) / (env.std() + 1e-6)
    cands = []
    ev = parse_srt(pathlib.Path(srt_path).read_text(errors="ignore")) if srt_path and pathlib.Path(srt_path).exists() else []
    for a, b, txt in ev:
        low = txt.lower()
        for typ, rx, w in KW:
            if re.search(rx, low):
                i0, i1 = int(max(0, a - 6) * rate), int(min(dur, a + 1) * rate)
                seg = z[i0:i1]
                imp = (i0 + int(seg.argmax())) / rate if len(seg) else a
                peak = float(seg.max()) if len(seg) else 0
                near_txt = " ".join(t3 for a3, b3, t3 in ev if abs(a3 - a) <= 12)
                star = star_in(near_txt) or tstar
                q = w + min(2.5, max(0, peak)) + IMPACT.get(typ, 0) + (0.6 if star_in(near_txt) else 0.3 if tstar else 0)
                q *= (bias.get("type") or {}).get(typ, 1.0) * ((bias.get("player") or {}).get(star, 1.0) if star else 1.0)
                cands.append(dict(type=typ, impact=imp, q=round(q, 2), text=txt, w=w, star=star))
                break
    # pure audio peaks (crowd roar) for videos without transcript or missed moments
    order = np.argsort(-z)
    for idx in order[:400]:
        t = idx / rate
        if z[idx] < 2.0:
            break
        if all(abs(t - c["impact"]) > min_gap for c in cands):
            cands.append(dict(type="shot", impact=t, q=round(min(3.0, float(z[idx]) * 0.6), 2), text="", w=0, star=tstar))
    cands.sort(key=lambda c: -c["q"])   # q = moment quality (keyword weight + crowd roar)
    out = []
    for c in cands:
        near = [o for o in out if abs(c["impact"] - o["impact"]) <= min_gap]
        for o in near:   # same moment described twice: keep the strongest label (six beats 'shot')
            if c["w"] > o["w"]:
                o["type"], o["w"] = c["type"], c["w"]
                o["text"] = (c["text"] + " / " + o["text"]).strip(" /")
        if not near:
            c["start"] = max(0.0, c["impact"] - PRE[c["type"]])
            c["end"] = min(dur, c["impact"] + POST[c["type"]])
            c["end"] = min(c["end"], c["start"] + 55)
            out.append(c)
        if len(out) >= max_n:
            break
    for o in out:
        o["start"] = max(0.0, o["impact"] - PRE[o["type"]])
        o["end"] = min(dur, o["impact"] + POST[o["type"]], o["start"] + 55)
        o.pop("w", None)
    return out


if __name__ == "__main__":
    import sys, json
    print(json.dumps(find(sys.argv[1], sys.argv[2] if len(sys.argv) > 2 else None), indent=1))
