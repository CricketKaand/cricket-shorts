# Synthesises SFX + music bed (numpy, own work), sidechain-ducks music under voice, 2-pass loudnorm to -14 LUFS / -1 dBTP.
import numpy as np, json, subprocess, wave, re
from scipy.signal import lfilter, butter, sosfilt
SR = 48000; rng = np.random.default_rng(7)
T = json.load(open('/tmp/v3/timing.json')); TOTAL = T['total']
EV = json.load(open('/tmp/v3/events.json'))
def tax(d): return np.arange(int(d * SR)) / SR
def lp(x, fc, o=2): return sosfilt(butter(o, min(fc, SR / 2 - 100), 'low', fs=SR, output='sos'), x)
def bp(x, lo, hi): return sosfilt(butter(2, [lo, hi], 'band', fs=SR, output='sos'), x)
def glide(f0, f1, d): f = np.geomspace(f0, f1, int(d * SR)); return np.sin(2 * np.pi * np.cumsum(f) / SR)
def norm(x, db): return x / (np.max(np.abs(x)) + 1e-9) * 10 ** (db / 20)
def whoosh(d=0.45):
    n = rng.standard_normal(int(d * SR)); k = np.linspace(0, 1, len(n)); out = np.zeros_like(n)
    for b in range(12):   # swept band in blocks
        a, z = b * len(n) // 12, (b + 1) * len(n) // 12; fc = 300 + 4200 * np.sin(np.pi * (b + .5) / 12) ** 1.5
        out[a:z] = bp(n, fc * 0.5, fc)[a:z]
    return out * np.sin(np.pi * k) ** 2
def riser(d=1.5):
    n = rng.standard_normal(int(d * SR)); k = np.linspace(0, 1, len(n)); out = np.zeros_like(n)
    for b in range(15):
        a, z = b * len(n) // 15, (b + 1) * len(n) // 15; fc = 400 * 20 ** ((b + .5) / 15)
        out[a:z] = bp(n, fc * 0.6, min(fc * 1.4, 20000))[a:z]
    x = out * k ** 2 + 0.25 * glide(220, 440, d) * k ** 1.5; x[-96:] *= np.linspace(1, 0, 96); return x
def impact(d=0.9):
    t = tax(d); body = np.sin(2 * np.pi * 60 * t) * np.exp(-t * 6) + 0.6 * np.sin(2 * np.pi * 120 * t) * np.exp(-t * 10)
    c = rng.standard_normal(len(t)) * np.exp(-t * 90); c = c - lp(c, 2000)
    return np.tanh(1.8 * (body + 0.8 * c))
def subdrop(d=1.1): t = tax(d); return glide(150, 38, d) * np.exp(-t * 2.5)
def tick(d=0.03): t = tax(d); return np.sin(2 * np.pi * 3200 * t) * np.exp(-t * 220)
def ding(f=1318.5, d=0.9): t = tax(d); return sum(a * np.sin(2 * np.pi * f * r * t) * np.exp(-t / k) for r, a, k in [(1, 1, .35), (2, .35, .2), (3, .15, .12)])
def pop(d=0.12): t = tax(d); f = 900 * np.exp(-t * 28) + 380; return np.sin(2 * np.pi * np.cumsum(f) / SR) * np.exp(-t * 38)
def hit(d=0.35):   # wicket knock: mid click + low thud
    t = tax(d); return np.tanh(2 * (np.sin(2 * np.pi * 180 * t) * np.exp(-t * 18) + 0.7 * rng.standard_normal(len(t)) * np.exp(-t * 60)))
LV = {'whoosh': -16, 'riser': -16, 'impact': -5, 'subdrop': -9, 'tick': -22, 'ding': -18, 'pop': -18, 'hit': -10}
GEN = {'whoosh': whoosh, 'riser': riser, 'impact': impact, 'subdrop': subdrop, 'tick': tick, 'ding': ding, 'pop': pop, 'hit': hit}
N = int(TOTAL * SR) + SR; sfx = np.zeros(N)
cache = {}
for name, t in EV:
    if name not in cache: cache[name] = norm(GEN[name](), LV[name])
    x = cache[name]; a = int(t * SR); b = min(N, a + len(x)); sfx[a:b] += x[:b - a]
# ---- music bed: 100 BPM, minor pads + kick + hats + bass (own synthesis) ----
# music recipe rotates per video: render.py may write /tmp/v3/style.json {"music": <kit.style_kit.MUSIC key>}
bpm, chords = 100, [(57, 60, 64), (53, 57, 60), (48, 52, 55), (55, 59, 62)]   # default Am F C G
try:
    import os, sys; sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
    from kit.style_kit import MUSIC
    _m = MUSIC[json.load(open('/tmp/v3/style.json'))['music']]; bpm, chords = _m['bpm'], [tuple(c) for c in _m['chords']]
except Exception:
    pass
beat = 60 / bpm; NM = N; N = N + 4 * SR; mus = np.zeros(N)
mf = lambda m: 440 * 2 ** ((m - 69) / 12)
bar = 4 * beat; nb = int(TOTAL / bar) + 2
def add(buf, at, x, gain=1.0):
    # Clip a segment to the buffer. The last bar can start past the end for slow
    # music tempos, so a plain slice assignment would broadcast-fail.
    if at < 0 or at >= len(buf): return
    e = min(len(buf), at + len(x))
    if e > at: buf[at:e] += gain * x[:e - at]
for b in range(nb):
    ch = chords[b % 4]; a = int(b * bar * SR); L = int(bar * SR); t = np.arange(L) / SR
    pad = sum(np.sin(2 * np.pi * mf(m) * t) + 0.3 * np.sin(2 * np.pi * mf(m) * 2.003 * t) for m in ch)
    pad *= np.minimum(1, t / 0.3) * np.minimum(1, (bar - t) / 0.3)
    bass = np.sin(2 * np.pi * mf(ch[0] - 24) * t) * (0.6 + 0.4 * np.sign(np.sin(2 * np.pi * t / beat)))
    seg = 0.12 * pad + 0.35 * bass
    add(mus, a, seg)
    for q in range(4):
        ka = a + int(q * beat * SR); kt = tax(0.3); kick = np.sin(2 * np.pi * np.cumsum(np.geomspace(120, 45, len(kt))) / SR) * np.exp(-kt * 12)
        add(mus, ka, kick, 0.9)
        for h in (0.5,):
            ha = ka + int(h * beat * SR); hn = rng.standard_normal(int(0.05 * SR)); hn = (hn - lp(hn, 7000)) * np.exp(-tax(0.05) * 80)
            add(mus, ha, hn, 0.25)
N = NM; mus = lp(mus[:N], 9000); mus = norm(mus, -6)
fo = int(1.5 * SR); mus[int(TOTAL * SR) - fo:int(TOTAL * SR)] *= np.linspace(1, 0.2, fo)
def wav(p, x):
    x = np.clip(x, -1, 1); w = wave.open(p, 'wb'); w.setnchannels(1); w.setsampwidth(2); w.setframerate(SR)
    w.writeframes((x * 32767).astype('<i2').tobytes()); w.close()
wav('/tmp/v3/sfx.wav', sfx[:int(TOTAL * SR)]); wav('/tmp/v3/music.wav', mus[:int(TOTAL * SR)])
fc = ("[0:a]highpass=f=80,acompressor=threshold=-20dB:ratio=3:attack=5:release=80,asplit=2[v][vkey];"
      "[1:a]volume=-15dB,equalizer=f=2500:t=q:w=1.2:g=-3[m];"
      "[m][vkey]sidechaincompress=threshold=0.02:ratio=10:attack=20:release=450:makeup=1[mduck];"
      "[2:a]volume=-3dB[s];[v][mduck][s]amix=inputs=3:normalize=0,alimiter=limit=0.89[mix]")
subprocess.run(['ffmpeg', '-y', '-loglevel', 'error', '-i', '/tmp/v3/voice.wav', '-i', '/tmp/v3/music.wav', '-i', '/tmp/v3/sfx.wav',
                '-filter_complex', fc, '-map', '[mix]', '-ar', '48000', '/tmp/v3/premaster.wav'], check=True)
r = subprocess.run(['ffmpeg', '-i', '/tmp/v3/premaster.wav', '-af', 'loudnorm=I=-14:TP=-1:LRA=8:print_format=json', '-f', 'null', '-'], capture_output=True, text=True)
m = json.loads(re.search(r'\{[^{}]*\}', r.stderr[r.stderr.rfind('[Parsed_loudnorm'):]).group(0))
af = (f"loudnorm=I=-14:TP=-1:LRA=8:measured_I={m['input_i']}:measured_TP={m['input_tp']}:measured_LRA={m['input_lra']}"
      f":measured_thresh={m['input_thresh']}:offset={m['target_offset']}:linear=true")
subprocess.run(['ffmpeg', '-y', '-loglevel', 'error', '-i', '/tmp/v3/premaster.wav', '-af', af, '-ar', '48000', '-ac', '2', '/tmp/v3/master.wav'], check=True)
print('pass1', m['input_i'], m['input_tp'])
# trim residual offset (linear loudnorm can land ~0.5 LU low); only if true peak stays <= -1 dBTP
r = subprocess.run(['ffmpeg', '-i', '/tmp/v3/master.wav', '-af', 'ebur128=peak=true', '-f', 'null', '-'], capture_output=True, text=True).stderr
I = float(re.findall(r'I:\s+(-?[\d.]+) LUFS', r)[-1]); TP = float(re.findall(r'Peak:\s+(-?[\d.]+) dBFS', r)[-1])
g = min(-14 - I, -1 - TP)
subprocess.run(['ffmpeg', '-y', '-loglevel', 'error', '-i', '/tmp/v3/master.wav', '-af', f'volume={g:.2f}dB', '/tmp/v3/master_final.wav'], check=True)
print('master I', I, 'TP', TP, 'gain', round(g, 2))
