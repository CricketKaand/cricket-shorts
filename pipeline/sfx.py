"""Synthesized, copyright-free SFX (whoosh, riser, boom, tick, heartbeat)."""
import numpy as np
from scipy.signal import butter, sosfilt

SR = 48000
rng = np.random.default_rng(3)


def lp(x, f): return sosfilt(butter(4, f, "low", fs=SR, output="sos"), x, axis=0).astype(np.float32)
def hp(x, f): return sosfilt(butter(2, f, "high", fs=SR, output="sos"), x, axis=0).astype(np.float32)
def bp(x, lo, hi): return sosfilt(butter(2, [lo, hi], "band", fs=SR, output="sos"), x, axis=0).astype(np.float32)


def whoosh(d=0.45, up=True):
    n = int(d * SR); x = rng.standard_normal(n).astype(np.float32)
    out = np.zeros(n, np.float32); blk = 1024
    for i in range(0, n, blk):
        k = i / n; fc = 300 + (3500 * k if up else 3500 * (1 - k))
        seg = x[max(0, i - 2048): i + blk]
        y = bp(seg, max(80, fc * 0.6), min(16000, fc * 1.6))
        out[i: i + blk] = y[-len(out[i: i + blk]):]
    return (out * np.sin(np.linspace(0, np.pi, n)) ** 1.5 * 0.9).astype(np.float32)


def riser(d=1.8):
    n = int(d * SR); t = np.arange(n) / SR
    f = 150 * (2 ** (t / d * 4.5)); ph = 2 * np.pi * np.cumsum(f) / SR
    tone = 0.25 * np.sin(ph) + 0.12 * np.sin(2 * ph)
    nz = hp(rng.standard_normal(n).astype(np.float32), 2500) * 0.25
    return ((tone + nz * (t / d)) * (t / d) ** 2.2).astype(np.float32)


def boom(d=1.6, f0=85, f1=36, g=1.0):
    n = int(d * SR); t = np.arange(n) / SR
    f = f1 + (f0 - f1) * np.exp(-t * 9); ph = 2 * np.pi * np.cumsum(f) / SR
    body = np.tanh(2.2 * np.sin(ph)) * np.exp(-t * 2.6)
    click = lp(rng.standard_normal(n).astype(np.float32), 4000) * np.exp(-t * 60) * 0.8
    tail = lp(rng.standard_normal(n).astype(np.float32), 300) * np.exp(-t * 3) * 0.5
    return ((body * 0.9 + click + tail) * g).astype(np.float32)


def tick(f=2200, d=0.05):
    n = int(d * SR); t = np.arange(n) / SR
    return (0.35 * np.sin(2 * np.pi * f * t) * np.exp(-t * 70)).astype(np.float32)


def heartbeat(d=2.0, bpm=110):
    n = int(d * SR); out = np.zeros(n, np.float32); per = 60 / bpm
    k = 0.0
    while k < d - 0.3:
        for off, g in ((0, 1.0), (0.18, 0.7)):
            b = boom(0.25, 60, 40, g * 0.6); i = int((k + off) * SR)
            out[i:i + len(b)] += b[: max(0, n - i)]
        k += per
    return out


def glitch(d=0.25):
    n = int(d * SR); x = rng.standard_normal(n).astype(np.float32)
    gate = (np.sin(np.arange(n) / SR * 2 * np.pi * 37) > 0).astype(np.float32)
    return (bp(x, 1500, 6000) * gate * 0.5).astype(np.float32)
