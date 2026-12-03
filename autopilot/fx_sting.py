"""Brand intro sting (<0.5s): plug-in for gfx.GfxRenderer.frame_iter.
Variants rotate per video (wipe / slash / pulse); colours come from the video's palette,
the wordmark is always CRICKET KAAND so the brand stays consistent."""
import os, zlib
import numpy as np
from PIL import Image, ImageDraw, ImageFont
from . import config as C

DUR = 0.45
VARIANTS = ["wipe", "slash", "pulse"]
_cache = {}


def variant(vid):
    return VARIANTS[zlib.crc32(("sting" + vid).encode()) % len(VARIANTS)]


def _word(W, H, font_path, acc, text=(255, 255, 255)):
    key = (W, H, font_path, acc)
    if key not in _cache:
        try:
            f = ImageFont.truetype(font_path, int(W * 0.115))
        except Exception:
            f = ImageFont.load_default()
        im = Image.new("RGBA", (W, H), (0, 0, 0, 0)); d = ImageDraw.Draw(im)
        tw = d.textlength("CRICKET KAAND", font=f)
        d.text(((W - tw) / 2, H * 0.46), "CRICKET KAAND", font=f, fill=text + (255,), stroke_width=4, stroke_fill=(0, 0, 0, 255))
        _cache[key] = np.asarray(im).astype(np.float32)
    return _cache[key]


def apply(arr, t, vid, acc, font_path):
    """arr: HxWx3 uint8 frame. Returns frame with sting overlay for t < DUR, else unchanged."""
    if t >= DUR:
        return arr
    H, W = arr.shape[:2]
    p = t / DUR                       # 0..1
    v = variant(vid)
    out = arr.astype(np.float32)
    a = 1.0 - p                       # overall fade-out
    col = np.array(acc, np.float32)
    if v == "wipe":                   # accent bar sweeps left->right, revealing wordmark
        x = int(W * min(1, p * 2.2))
        m = np.zeros((H, W), np.float32); m[int(H * 0.44):int(H * 0.56), :x] = 1
    elif v == "slash":                # diagonal accent band
        yy, xx = np.mgrid[0:H, 0:W]
        c = (p * 2.4 - 0.7) * (W + H * 0.5)
        m = (np.abs((xx + yy * 0.5) - c) < W * 0.12).astype(np.float32)
    else:                             # pulse: accent flash from centre
        yy, xx = np.mgrid[0:H, 0:W]
        r = np.hypot(xx - W / 2, yy - H / 2) / np.hypot(W / 2, H / 2)
        m = np.clip(1 - np.abs(r - p * 1.1) * 6, 0, 1)
    m = (m * 0.75 * (1 if v != "wipe" else 1))[..., None]
    out = out * (1 - m * a) + col * m * a
    w = _word(W, H, font_path, tuple(acc))
    wa = (w[..., 3:4] / 255.0) * min(1.0, p * 4) * a * 1.4
    wa = np.clip(wa, 0, 1)
    out = out * (1 - wa) + w[..., :3] * wa
    return np.clip(out, 0, 255).astype(np.uint8)


if __name__ == "__main__":   # CI smoke test: 6s synthetic clip, checks sting frames differ from base
    import subprocess, sys
    W, H, fps = 1080, 1920, 30
    base = np.full((H, W, 3), (20, 20, 30), np.uint8)
    fp = os.path.join(C.FONT_DIR, "Anton-Regular.ttf")
    for vid in ["a", "b", "c", "d", "e", "f"]:
        diff = sum(int(np.abs(apply(base, i / fps, vid, (255, 176, 32), fp).astype(int) - base).sum() > 0) for i in range(int(DUR * fps)))
        assert diff >= 8, (vid, diff)
    p = subprocess.Popen(["ffmpeg", "-y", "-loglevel", "error", "-f", "rawvideo", "-pix_fmt", "rgb24", "-s", f"{W}x{H}", "-r", "30",
                          "-i", "-", "-t", "6", "-pix_fmt", "yuv420p", "/tmp/sting_test.mp4"], stdin=subprocess.PIPE)
    for i in range(6 * fps):
        p.stdin.write(apply(base, i / fps, "siraj", (255, 176, 32), fp).tobytes())
    p.stdin.close(); assert p.wait() == 0
    assert os.path.getsize("/tmp/sting_test.mp4") > 5000
    print("sting ok", {variant(x) for x in "abcdef"})
