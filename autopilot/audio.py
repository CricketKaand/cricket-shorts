"""Voice (Kokoro-82M, Apache-2.0) + timeline + final mix.

1. tts(lines)            -> one wav per line (Devanagari/Hinglish text, voice from config)
2. build_timeline(wavs)  -> trims silence, places lines with gaps, writes voice.wav + timing.json
3. mix(events, music)    -> runs tools/audio_mix.py (reused unchanged): synth music bed + SFX,
                            sidechain duck, loudnorm -14 LUFS. Output /tmp/v3/master_final.wav
"""
import json, os, subprocess
from . import config as C
from .util import log

_PIPE = None


def _pipeline():
    global _PIPE
    if _PIPE is None:
        from kokoro import KPipeline          # heavy import only when needed
        _PIPE = KPipeline(lang_code="h", repo_id=C.VOICE_REPO)
    return _PIPE


def tts(lines, outdir, voice=None, speed=None):
    """lines: list of strings to speak. Returns wav paths (24 kHz mono)."""
    import numpy as np, soundfile as sf
    os.makedirs(outdir, exist_ok=True)
    p = _pipeline(); paths = []
    for i, text in enumerate(lines):
        chunks = [a.numpy() if hasattr(a, "numpy") else a for _, _, a in p(text, voice=voice or C.VOICE, speed=speed or C.VOICE_SPEED)]
        if not chunks:
            raise RuntimeError(f"TTS produced no audio for line {i}")
        path = os.path.join(outdir, f"line{i}.wav")
        sf.write(path, np.concatenate(chunks), 24000); paths.append(path)
    return paths


def _dur(path):
    return float(subprocess.check_output(["ffprobe", "-v", "error", "-show_entries", "format=duration", "-of", "csv=p=0", path]))


def build_timeline(wavs, pitch_semitones=0.0, gaps=None):
    """Trim each line, optional pitch shift (keeps tempo), place on a timeline.
    gaps: optional per-line pause after the line (sec). Writes C.AUDIO_WORK/voice.wav + timing.json."""
    os.makedirs(C.AUDIO_WORK, exist_ok=True)
    trimmed = []
    for i, w in enumerate(wavs):
        out = os.path.join(C.AUDIO_WORK, f"vl{i}.wav")
        af = ("silenceremove=start_periods=1:start_threshold=-45dB:start_silence=0.02,"
              "areverse,silenceremove=start_periods=1:start_threshold=-45dB:start_silence=0.05,areverse")
        if abs(pitch_semitones) > 0.01:     # asetrate shifts pitch+tempo, atempo restores tempo
            r = 2 ** (pitch_semitones / 12)
            af += f",asetrate=24000*{r:.5f},aresample=24000,atempo={1 / r:.5f}"
        subprocess.run(["ffmpeg", "-y", "-loglevel", "error", "-i", w, "-af", af, "-ar", "48000", "-ac", "1", out], check=True)
        trimmed.append(out)
    durs = [_dur(f) for f in trimmed]
    starts, t = [], 0.05
    for i, d in enumerate(durs):
        starts.append(t); t += d + (gaps[i] if gaps and i < len(gaps) else C.LINE_GAP)
    total = t - (gaps[-1] if gaps else C.LINE_GAP) + C.OUTRO
    inputs, flt = [], []
    for i, f in enumerate(trimmed):
        inputs += ["-i", f]; ms = int(starts[i] * 1000)
        flt.append(f"[{i}:a]adelay={ms}|{ms}[a{i}]")
    flt.append("".join(f"[a{i}]" for i in range(len(trimmed))) + f"amix=inputs={len(trimmed)}:normalize=0,apad,atrim=0:{total}[out]")
    subprocess.run(["ffmpeg", "-y", "-loglevel", "error", *inputs, "-filter_complex", ";".join(flt),
                    "-map", "[out]", "-ar", "48000", "-ac", "1", os.path.join(C.AUDIO_WORK, "voice.wav")], check=True)
    timing = {"starts": starts, "durs": durs, "total": total}
    with open(os.path.join(C.AUDIO_WORK, "timing.json"), "w") as f:
        json.dump(timing, f)
    log("voice lines", [round(d, 2) for d in durs], "total", round(total, 2))
    return timing


def mix(events, music_key):
    """events: [(sfx_name, t)]. Uses tools/audio_mix.py unchanged (it reads /tmp/v3/*)."""
    with open(os.path.join(C.AUDIO_WORK, "events.json"), "w") as f:
        json.dump(events, f)
    with open(os.path.join(C.AUDIO_WORK, "style.json"), "w") as f:
        json.dump({"music": music_key}, f)
    subprocess.run(["python3", C.AUDIO_MIX], check=True, cwd=C.ROOT)
    return os.path.join(C.AUDIO_WORK, "master_final.wav")
