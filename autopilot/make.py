"""Spec -> finished Short (mp4 + thumbnail + YouTube metadata). No LLM anywhere.

A *spec* is one video: either a fact from data/facts.json or a match recap built by
match.py. Shared fields: id, kind, title, summary, tags, hashtags, sources, badge,
thumb{top,big,bottom}, scenes[{type, say, cap, caption?, photo?, ...}], photos (file
titles for Commons, or already-fetched photo dicts).
"""
import re
import datetime as dt
import json, os, re, sys
from . import config as C
from .util import log, jload, jsave

sys.path.insert(0, C.ROOT)


# ------------------------------------------------------------------ metadata
def _clip_title(t, n=C.TITLE_MAX):
    t = re.sub(r"\s+", " ", t).strip()
    if len(t) <= n:
        return t
    cut = t[:n - 1].rsplit(" ", 1)[0].rstrip(",:;-")
    return cut + "…"


def seo_lines(spec, long=False):
    """Owner 26 Dec 2026: keywords in the description too (search). One natural sentence + one short keyword
    line built from the video's own tags and players; kept short (YouTube treats long keyword lists as spam)."""
    pl = [p for p in (spec.get("players") or []) if p]
    tags = [t for t in spec.get("tags", []) if t and not t.startswith("ck-") and not re.search(r"[\u0900-\u097F]", t)]
    kw = list(dict.fromkeys(tags + [f"{p} record" for p in pl[:2]] + [f"{p} stats hindi" for p in pl[:1]] +
                            (["top 10 cricket records hindi", "Team India records"] if long else ["cricket facts hindi", "Team India"])))[:10]
    who = ", ".join(pl[:3]) if pl else "Team India"
    line = (f"{who} ke is record ki poori kahani, aankdon ke saath: Indian cricket history, India cricket stats "
            f"aur Team India ke yaadgaar pal Hindi mein.")
    return [line, "", "Keywords: " + ", ".join(kw)]


def metadata(spec, photo_list):
    from .photos import credit_line
    tags_extra = spec.get("hashtags", [])
    hashtags = list(dict.fromkeys(C.BASE_HASHTAGS + tags_extra))[:5]
    hook = spec["scenes"][0].get("cap", "").replace("*", "")
    lines = [hook, "", spec["summary"].strip(), ""] + seo_lines(spec) + ["", "Sources:"] + spec["sources"][:3]
    cred = credit_line(photo_list)
    if cred:
        lines += ["", cred]
    lines += ["", "Graphics aur voice-over: Cricket Kaand (original stats video, koi match footage nahi).", "",
              " ".join(hashtags)]
    tags, total = [], 0
    for t in list(dict.fromkeys(spec.get("tags", []) + C.BASE_TAGS + [f"ck-{spec['id']}"])):
        if total + len(t) + 3 > 480:
            break
        tags.append(t); total += len(t) + 3
    return {"title": _clip_title(spec["title"]), "description": "\n".join(lines), "tags": tags, "privacy": "public"}


# ------------------------------------------------------------------ style picking
def pick_look(video_id, today):
    from kit.style_kit import pick_style
    from .render import pick_photo_fx
    style = pick_style(video_id, today=today, path=C.STYLE_HISTORY, record=True)
    fxh = jload(os.path.join(C.STATE_DIR, "fx_history.json"), [])
    prev = [h for h in fxh if h["video"] == video_id]
    fx = prev[-1]["photo_fx"] if prev else pick_photo_fx(fxh, f"{video_id}:{today}")
    if not prev:
        fxh.append({"date": today, "video": video_id, "photo_fx": fx}); jsave(os.path.join(C.STATE_DIR, "fx_history.json"), fxh[-200:])
    return style, fx


# ------------------------------------------------------------------ photos
def gather_photos(spec):
    """Resolve spec photos to downloaded, licence-checked files (max C.MAX_PHOTOS)."""
    from . import photos as P
    out = []
    for item in spec.get("photos", [])[:C.MAX_PHOTOS]:
        if isinstance(item, dict) and item.get("path"):
            out.append(item)
        elif isinstance(item, str):
            p = P.fetch(item)
            if p:
                out.append(p)
    # scenes pointing at a photo we could not get -> graphics only
    for sc in spec["scenes"]:
        if sc.get("photo") is not None and sc["photo"] >= len(out):
            sc.pop("photo")
    return out


# ------------------------------------------------------------------ build
def build(spec, outdir=None, procs=None):
    """Returns dict(mp4, thumb, meta, duration, style, photo_fx, photos)."""
    from . import audio, render, thumb
    from kit.style_kit import THEMES
    outdir = outdir or os.path.join(C.OUT, spec["id"])
    os.makedirs(outdir, exist_ok=True)
    today = C.now_ist().date().isoformat()
    spec = json.loads(json.dumps(spec))          # never mutate the bank entry
    photo_list = gather_photos(spec)
    style, fx = pick_look(spec["id"], today)
    log("style", style, "photo_fx", fx, "photos", len(photo_list))

    lines = [sc["say"] for sc in spec["scenes"]]
    speed = spec.get("voice_speed", C.VOICE_SPEED)
    for attempt in range(3):
        wavs = audio.tts(lines, os.path.join(outdir, "tts"), speed=speed)
        timing = audio.build_timeline(wavs, pitch_semitones=C.VOICE_PITCH, gaps=spec.get("gaps"))
        if timing["total"] <= C.TARGET_MAX_S or attempt == 2:
            break
        speed = round(speed * timing["total"] / (C.TARGET_MAX_S - 1.5), 3)
        log("too long", round(timing["total"], 1), "-> retry speed", speed)
    if not (C.TARGET_MIN_S - 3 <= timing["total"] <= C.TARGET_MAX_S + 2):
        raise RuntimeError(f"duration {timing['total']:.1f}s outside {C.TARGET_MIN_S}-{C.TARGET_MAX_S}s")

    if photo_list:          # old photo look (only when a photo source is switched on)
        seed = abs(hash(spec["id"])) % 10000
        r = render.Renderer(spec, timing, style, fx, photo_list, seed=seed)
        wav = audio.mix(r.events(), style["music"])
        mp4 = render.render_video(r, wav, os.path.join(outdir, f"{spec['id']}.mp4"), procs=procs)
        theme = THEMES[style["theme"]]
    else:                   # owner 27 Nov: no-photo stat-graphics style (autopilot/gfx.py)
        from . import gfx
        look = gfx.pick_look(spec["id"])
        r = gfx.GfxRenderer(spec, timing, look, C.W, C.H, C.FPS)
        wav = audio.mix(r.events(), style["music"])
        mp4 = gfx.render_video(r, wav, os.path.join(outdir, f"{spec['id']}.mp4"))
        theme = gfx.get_palette(look["palette"])
        fx = "gfx:" + "/".join(look.values())
    cut = None
    if not photo_list:
        try:
            from . import cutouts
            cut = cutouts.for_spec(spec)
        except Exception:
            cut = None
    png = thumb.make(spec["thumb"], theme, os.path.join(outdir, f"{spec['id']}_thumb.png"), cutout=cut, key=spec["id"])
    meta = metadata(spec, photo_list)
    if cut:                                    # CC BY / BY-SA credit for the cut-out (video + thumbnail)
        meta["description"] = meta["description"].replace("\n\nGraphics aur voice-over", "\n\n" + cut["credit"] + "\n\nGraphics aur voice-over", 1)
    with open(os.path.join(outdir, "meta.json"), "w", encoding="utf-8") as f:
        json.dump(meta, f, ensure_ascii=False, indent=1)
    # frame-0 still for review
    import subprocess
    subprocess.run(["ffmpeg", "-y", "-loglevel", "error", "-i", mp4, "-frames:v", "1", os.path.join(outdir, "frame0.png")], check=False)
    return {"mp4": mp4, "thumb": png, "meta": meta, "duration": round(timing["total"], 1), "voice": audio.LAST_ENGINE,
            "style": style, "photo_fx": fx, "photos": [p.get("title") for p in photo_list], "outdir": outdir}
