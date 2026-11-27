"""Tiny voice comparison: median F0 (autocorrelation), spectral centroid, voiced ratio per file."""
import subprocess, sys
import numpy as np

def load(p):
    raw = subprocess.run(["ffmpeg", "-loglevel", "error", "-i", p, "-t", "60", "-ac", "1", "-ar", "16000", "-f", "s16le", "-"], capture_output=True).stdout
    return np.frombuffer(raw, np.int16).astype(np.float32) / 32768

def stats(x, sr=16000):
    f0s, cents = [], []
    n = 640
    for i in range(0, len(x) - n, n // 2):
        fr = x[i:i + n] * np.hanning(n)
        if np.sqrt(np.mean(fr ** 2)) < 0.02:
            continue
        sp = np.abs(np.fft.rfft(fr)); fq = np.fft.rfftfreq(n, 1 / sr)
        cents.append(float((sp * fq).sum() / (sp.sum() + 1e-9)))
        ac = np.correlate(fr, fr, "full")[n - 1:]
        lo, hi = sr // 300, sr // 70
        k = lo + int(np.argmax(ac[lo:hi]))
        if ac[k] > 0.3 * ac[0]:
            f0s.append(sr / k)
    return (np.median(f0s) if f0s else 0, np.percentile(f0s, 90) - np.percentile(f0s, 10) if f0s else 0,
            np.median(cents) if cents else 0, len(x) / sr)

for p in sys.argv[1:]:
    if not p.endswith((".wav", ".mp3")):
        continue
    f0, rng, c, d = stats(load(p))
    print(f"VOICE {p.split('/')[-1]:32s} f0_med={f0:6.1f}Hz f0_range={rng:6.1f} centroid={c:6.0f}Hz dur={d:5.1f}s")
