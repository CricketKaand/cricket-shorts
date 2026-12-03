"""OmniVoice (k2-fsa, pip omnivoice==0.2.1) narrator voice, used via autopilot/voice_switch.py
(LONG_TTS / SHORTS_TTS = omnivoice); edge-tts hi-IN-MadhurNeural stays the default/fallback.
Which narrator: voice/narrators.json ('default' entry -> encrypted ref file + its exact ref_text).
The reference wav is only ever in the repo encrypted (AES-256, pbkdf2); the workflow decrypts it to $RUNNER_TEMP with the VOICE_KEY secret at runtime.

CLI (run as a subprocess so the caller can enforce a hard timeout):
    python -m autopilot.tts_omni --lines lines.json --out DIR --ref REF.wav [--steps 32]
lines.json = ["line 1", "line 2", ...]. Writes DIR/line{i}.wav (24 kHz mono) + DIR/omni_stats.json.
"""
import argparse, json, os, re, sys, time

NARRATORS = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "voice", "narrators.json")


def narrator(name=None):
    """Active narrator entry {enc, ref_text}: env NARRATOR, else voice/narrators.json 'default'."""
    cfg = json.load(open(NARRATORS, encoding="utf-8"))
    name = name or os.environ.get("NARRATOR") or cfg["default"]
    e = dict(cfg["narrators"][name]); e["name"] = name
    return e

# Latin words that can show up in Hinglish say-lines -> Devanagari (OmniVoice reads Devanagari best).
_WORDS = {
    "odi": "वनडे", "odis": "वनडे", "t20": "टी-ट्वेंटी", "t20i": "टी-ट्वेंटी", "t20is": "टी-ट्वेंटी", "test": "टेस्ट",
    "ipl": "आईपीएल", "icc": "आईसीसी", "bcci": "बीसीसीआई", "drs": "डीआरएस", "wtc": "डब्ल्यूटीसी",
    "india": "इंडिया", "team": "टीम", "cricket": "क्रिकेट", "kaand": "कांड", "record": "रिकॉर्ड", "records": "रिकॉर्ड्स",
    "world": "वर्ल्ड", "cup": "कप", "top": "टॉप", "number": "नंबर", "one": "वन", "subscribe": "सब्सक्राइब",
    "comment": "कमेंट", "video": "वीडियो", "century": "सेंचुरी", "wicket": "विकेट", "wickets": "विकेट",
    "run": "रन", "runs": "रन", "six": "सिक्स", "sixes": "सिक्सेस", "four": "फ़ोर", "over": "ओवर", "overs": "ओवर",
    "not": "नॉट", "out": "आउट", "all": "ऑल", "hat-trick": "हैट्रिक", "vs": "वर्सेस", "and": "एंड",
}
_LETTERS = dict(zip("abcdefghijklmnopqrstuvwxyz",
                    "ए बी सी डी ई एफ़ जी एच आई जे के एल एम एन ओ पी क्यू आर एस टी यू वी डब्ल्यू एक्स वाई ज़ेड".split()))
_LAT = re.compile(r"[A-Za-z][A-Za-z0-9'\-]*")


def _latin(m):
    w = m.group(0); k = w.lower()
    if k in _WORDS:
        return _WORDS[k]
    if w.isupper() and len(w) <= 5:                       # acronym -> letter names
        return " ".join(_LETTERS.get(c, c) for c in k)
    return " ".join(_LETTERS.get(c, c) for c in k) if len(w) <= 2 else w   # leave longer unknown words as-is


def to_devanagari(text):
    """Hinglish say-line -> Devanagari script for OmniVoice: numbers spelled out in Hindi words,
    known Latin words/acronyms transliterated, stray template braces removed."""
    from .hindi import speak
    t = text.replace("{", "").replace("}", "")
    t = _LAT.sub(_latin, t)
    t = speak(t)
    t = re.sub(r"(\d)", lambda m: speak(m.group(1)), t)       # any digit glued to letters
    return re.sub(r"\s+", " ", t).strip()


def synth(lines, outdir, ref_wav, steps=32, log=print, names=None):
    """names: optional output file stems (cache keys); default line{i}. Model is loaded once per process."""
    import numpy as np, soundfile as sf, torch
    from omnivoice import OmniVoice
    torch.set_num_threads(max(1, os.cpu_count() or 1))
    try:
        torch.set_num_interop_threads(1)
    except RuntimeError:
        pass
    os.makedirs(outdir, exist_ok=True)
    t0 = time.time()
    model = OmniVoice.from_pretrained("k2-fsa/OmniVoice", device_map="cpu", dtype=torch.float32)
    prompt = model.create_voice_clone_prompt(ref_audio=ref_wav, ref_text=narrator()["ref_text"])
    t_load = time.time() - t0
    log(f"[omni] model+prompt ready in {t_load:.1f}s, {len(lines)} lines, steps={steps}")
    paths, audio_s = [None] * len(lines), 0.0
    texts = [to_devanagari(x) for x in lines]
    bs = max(1, int(os.environ.get("OMNI_BATCH", "1")))      # 1 = per line; batch 6 @16 steps was >8 min on a 4-vCPU runner (3 Dec)
    for b0 in range(0, len(texts), bs):
        chunk = texts[b0:b0 + bs]
        t1 = time.time()
        outs = model.generate(text=chunk, language="hi", voice_clone_prompt=prompt, num_step=steps)
        for j, o in enumerate(outs):
            i = b0 + j
            a = np.asarray(o, dtype=np.float32).reshape(-1)
            if a.size < 2400 or not np.isfinite(a).all():
                raise RuntimeError(f"omnivoice empty/invalid audio for line {i}")
            p = os.path.join(outdir, (names[i] if names else f"line{i}") + ".wav"); sf.write(p + ".tmp.wav", a, 24000)
            os.replace(p + ".tmp.wav", p); paths[i] = p
            audio_s += a.size / 24000
        log(f"[omni] lines {b0 + 1}-{b0 + len(chunk)}/{len(texts)} in {time.time() - t1:.1f}s (elapsed {time.time() - t0:.0f}s)")
    stats = {"batch": bs, "lines": len(lines), "load_s": round(t_load, 1), "total_s": round(time.time() - t0, 1),
             "audio_s": round(audio_s, 1), "steps": steps}
    json.dump(stats, open(os.path.join(outdir, "omni_stats.json"), "w"))
    log("[omni] done", json.dumps(stats))
    return paths


def main(argv=None):
    ap = argparse.ArgumentParser()
    ap.add_argument("--lines", required=True); ap.add_argument("--out", required=True)
    ap.add_argument("--ref", required=True); ap.add_argument("--steps", type=int, default=int(os.environ.get("OMNI_STEPS", "16")))
    ap.add_argument("--cache", action="store_true", help="name outputs by cache key (autopilot/omni_lines.py), skip existing")
    a = ap.parse_args(argv)
    lines = json.load(open(a.lines, encoding="utf-8"))
    pr = lambda *x: print(*x, flush=True)
    if a.cache:
        from .omni_lines import key
        os.environ["OMNI_STEPS"] = str(a.steps)
        names = [key(x, n_steps=a.steps) for x in lines]
        todo = [i for i, n in enumerate(names) if not os.path.exists(os.path.join(a.out, n + ".wav"))]
        pr(f"[omni] cache mode: {len(lines)} lines, {len(lines) - len(todo)} already there")
        if todo:
            synth([lines[i] for i in todo], a.out, a.ref, a.steps, log=pr, names=[names[i] for i in todo])
        return 0
    synth(lines, a.out, a.ref, a.steps, log=pr)


if __name__ == "__main__":
    sys.exit(main())
