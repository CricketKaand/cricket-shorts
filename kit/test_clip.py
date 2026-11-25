"""8-second smoke test for the style kit (no footage, no real-player images).

    python -m kit.test_clip out.mp4 [transition=whip_pan] [caption=pop_bounce] ...

Picks a style WITHOUT recording it to history, renders 3 short beats
(hook stat -> name card -> punchline) joined by the style's transition, adds
numpy SFX on each cut, and muxes to an MP4 with ffmpeg.
"""
import sys, subprocess, wave, datetime as dt
import numpy as np
from PIL import ImageDraw
from kit.style_kit import pick_style, Look, W, H, FPS, out_back, clamp

out = sys.argv[1] if len(sys.argv) > 1 else "/tmp/kit_test.mp4"
style = pick_style("test_" + dt.datetime.now().isoformat(), record=False)
for kv in sys.argv[2:]:                  # manual overrides for checking one option
    k, v = kv.split("="); style[k] = v
look = Look(style, seed=1)
print("style", style)

DUR, CUT_LEN = 8.0, 0.24                 # cut window = ~7 frames
BEATS = [  # (start, big text, small label, caption text, caption kind)
    (0.0, "41", "SAAL KA INTEZAAR", "SIRF *2* SERIES JEET", "hook"),
    (2.7, "160", "SACHIN, HAMILTON 2009", "*SACHIN* KE 160", "name"),
    (5.4, "?", "CHRISTCHURCH SE FAISLA", "TEESRI JEET *AAYEGI?*", "punchline"),
]

def beat_frame(bi, t):
    st, big, lab, cap, kind = BEATS[bi]; lt = t - st
    img = look.background(t); d = ImageDraw.Draw(img); c = look.c
    k = out_back(lt / .35)
    if k > 0:
        f = look.font("head", max(10, int(300 * (0.7 + 0.3 * k))))
        d.text((W // 2, 820), big, font=f, fill=c["acc"], anchor="mm", stroke_width=6, stroke_fill=c["ink"])
    d.text((W // 2, 1020), lab, font=look.font("label", 64), fill=c["muted"] + (int(255 * clamp(lt / .3)),), anchor="mm")
    look.caption(img, cap, lt - 0.5, kind=kind, dur=1.8)
    d.text((W // 2, 1750), "CRICKET KAAND", font=look.font("label", 50), fill=(255, 255, 255, 150), anchor="mm")
    d.rectangle((0, H - 10, int(W * t / DUR), H), fill=c["acc"])
    return img

def frame(t):
    bi = max(i for i, b in enumerate(BEATS) if b[0] <= t)
    if bi + 1 < len(BEATS):
        nxt = BEATS[bi + 1][0]
        if t >= nxt - CUT_LEN / 2:     # inside cut window -> transition between beats
            p = (t - (nxt - CUT_LEN / 2)) / CUT_LEN
            return look.transition(beat_frame(bi, t), beat_frame(bi + 1, max(t, nxt)), p)
    return beat_frame(bi, t)

# ---- video ----
vid = "/tmp/kit_v.mp4"
p = subprocess.Popen(["ffmpeg", "-y", "-loglevel", "error", "-f", "rawvideo", "-pix_fmt", "rgb24", "-s", f"{W}x{H}", "-r", str(FPS),
                      "-i", "-", "-c:v", "libx264", "-preset", "veryfast", "-crf", "21", "-pix_fmt", "yuv420p", vid], stdin=subprocess.PIPE)
for i in range(int(DUR * FPS)):
    p.stdin.write(frame(i / FPS).convert("RGB").tobytes())
p.stdin.close(); p.wait()

# ---- SFX: one cue per cut, timed to land 2 frames before the cut centre ----
SR = 48000; rng = np.random.default_rng(3); sfx = np.zeros(int(DUR * SR))
def cue(name):
    t = np.arange(int(.4 * SR)) / SR
    if name in ("whoosh",):  x = rng.standard_normal(len(t)) * np.sin(np.pi * t / t[-1]) ** 2 * .25
    elif name == "tick":     x = np.sin(2 * np.pi * 3200 * t) * np.exp(-t * 200) * .3
    else:                    x = np.tanh(2 * np.sin(2 * np.pi * 70 * t) * np.exp(-t * 9)) * .5
    return x
for st, *_ in [(0.0,)] + BEATS[1:]:
    x = cue("impact" if st == 0 else look.cut_sfx()); a = int(max(0, st - 0.15) * SR)
    sfx[a:a + len(x)] += x[:len(sfx) - a]
w = wave.open("/tmp/kit_sfx.wav", "wb"); w.setnchannels(1); w.setsampwidth(2); w.setframerate(SR)
w.writeframes((np.clip(sfx, -1, 1) * 32767).astype("<i2").tobytes()); w.close()
subprocess.run(["ffmpeg", "-y", "-loglevel", "error", "-i", vid, "-i", "/tmp/kit_sfx.wav", "-c:v", "copy", "-c:a", "aac", "-shortest", out], check=True)
print("wrote", out)
