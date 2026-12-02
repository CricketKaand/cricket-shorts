"""Voice engine switch: LONG_TTS (mode "long") / SHORTS_TTS (every other render mode) = omnivoice.

When the switch is "omnivoice" and the narrator setup is ready (OMNI_PYTHON venv + decrypted OMNI_REF_WAV,
see .github/actions/omni-setup), audio.tts is wrapped so voice lines come from OmniVoice
(autopilot/tts_omni.py) in a subprocess with a hard timeout. Any failure or timeout -> the normal
audio.tts (edge-tts hi-IN-MadhurNeural, then Kokoro) for the rest of the run. Anything else -> no-op.

Timeouts (seconds, per new script): long OMNI_TIMEOUT_LONG (default 1500 = 25 min),
Shorts OMNI_TIMEOUT_SHORT (default 480 = 8 min). A re-request of the same lines at another speed
(make.build / fit_duration retries) re-uses the OmniVoice lines with an ffmpeg atempo change.
"""
import json, os, shutil, subprocess, sys, time
from . import config as C
from .util import log, summary

_STATE = {"disabled": False, "cache": {}, "tts_s": 0.0}


def _engine_for(mode):
    key = "LONG_TTS" if mode == "long" else "SHORTS_TTS"
    return key, (os.environ.get(key) or "").strip().lower()


def apply(mode):
    if mode in ("plan", "guard", "selftest", "fixtures"):
        return False
    key, eng = _engine_for(mode)
    if eng != "omnivoice":
        return False
    py, ref = os.environ.get("OMNI_PYTHON", ""), os.environ.get("OMNI_REF_WAV", "")
    if not (py and os.path.exists(py) and ref and os.path.exists(ref)):
        log(f"{key}=omnivoice but narrator setup missing -> Madhur"); summary(f"- {key}=omnivoice: setup missing, Madhur used")
        return False
    from . import audio
    if getattr(audio.tts, "_omni", False):
        return True
    orig = audio.tts
    timeout = float(os.environ.get("OMNI_TIMEOUT_LONG" if mode == "long" else "OMNI_TIMEOUT_SHORT",
                                   "1500" if mode == "long" else "480"))

    def tts(lines, outdir, voice=None, speed=None):
        if voice or _STATE["disabled"]:
            return orig(lines, outdir, voice, speed)
        try:
            base = _STATE["cache"].get(tuple(lines))
            if base is None:
                base = _synth(py, ref, list(lines), outdir + "_omni", timeout)
                _STATE["cache"][tuple(lines)] = base
            paths = _speed(base, outdir, (speed or C.VOICE_SPEED) / C.VOICE_SPEED)
            audio.LAST_ENGINE = "omnivoice:narrator"
            return paths
        except Exception as e:
            _STATE["disabled"] = True
            log("OmniVoice failed -> Madhur fallback:", type(e).__name__, str(e)[:200])
            summary(f"- OmniVoice failed ({type(e).__name__}: {str(e)[:120]}) -> edge-tts Madhur fallback")
            return orig(lines, outdir, voice, speed)

    tts._omni = True
    audio.tts = tts
    log(f"{key}=omnivoice: narrator voice on (timeout {timeout:.0f}s per script, Madhur fallback)")
    return True


def _synth(py, ref, lines, outdir, timeout):
    os.makedirs(outdir, exist_ok=True)
    lj = os.path.join(outdir, "lines.json")
    json.dump(lines, open(lj, "w", encoding="utf-8"), ensure_ascii=False)
    env = dict(os.environ)
    if os.environ.get("OMNI_HF_HOME"):
        env["HF_HOME"] = os.environ["OMNI_HF_HOME"]
    for k in ("YT_CLIENT_ID", "YT_CLIENT_SECRET", "YT_REFRESH_TOKEN", "TG_BOT_TOKEN", "TG_CHAT_ID", "VOICE_KEY", "GH_PAT"):
        env.pop(k, None)                      # the TTS child never needs any secret
    t0 = time.time()
    r = subprocess.run([py, "-m", "autopilot.tts_omni", "--lines", lj, "--out", outdir, "--ref", ref],
                       cwd=C.ROOT, env=env, timeout=timeout)
    dt_s = time.time() - t0
    if r.returncode != 0:
        raise RuntimeError(f"tts_omni exit {r.returncode} after {dt_s:.0f}s")
    paths = [os.path.join(outdir, f"line{i}.wav") for i in range(len(lines))]
    if not all(os.path.exists(p) and os.path.getsize(p) > 4000 for p in paths):
        raise RuntimeError("tts_omni missing line wavs")
    _STATE["tts_s"] += dt_s
    log(f"OmniVoice TTS {len(lines)} lines in {dt_s:.1f}s (run total {_STATE['tts_s']:.1f}s)")
    summary(f"- OmniVoice TTS: {len(lines)} lines in {dt_s:.0f} s")
    return paths


def _speed(base, outdir, factor):
    os.makedirs(outdir, exist_ok=True)
    out = []
    for i, src in enumerate(base):
        dst = os.path.join(outdir, f"line{i}.wav")
        if abs(factor - 1) < 0.01:
            shutil.copyfile(src, dst)
        else:
            f = max(0.6, min(1.6, factor))
            subprocess.run(["ffmpeg", "-y", "-loglevel", "error", "-i", src, "-af", f"atempo={f:.4f}", "-ar", "24000", "-ac", "1", dst], check=True)
        out.append(dst)
    return out
