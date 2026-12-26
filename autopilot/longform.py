"""Long 16:9 videos (1920x1080, 4-8 min): 'Top N' countdowns built from data/facts.json.

Real BCCI match photos of each item's own player (caption-verified), same natural voice as the Shorts, stat-graphics look (autopilot/gfx.py).
Topics: data/long_topics.json (hand-made lists) + automatic format lists. A topic is not
repeated within REPEAT_DAYS; facts in it are re-used (long videos are compilations).
"""
import datetime as dt
import json, os, zlib
from . import config as C
from .util import log, jload, jsave

TOPICS = os.path.join(C.ROOT, "data", "long_topics.json")
USED = os.path.join(C.STATE_DIR, "long_used.json")
REPEAT_DAYS = 21
MIN_ITEMS, MAX_ITEMS = 7, 10         # 8 items ~4 min of voice; pauses stretch it to >= 4:15
FMT_HI = {"ODI": "वनडे", "TEST": "टेस्ट", "T20": "टी20"}
FMT_EN = {"ODI": "ODI", "TEST": "TEST", "T20": "T20I"}


def _facts():
    return {f["id"]: f for f in jload(C.FACTS, {}).get("facts", [])}


def topics():
    fx = _facts()
    out = [t for t in jload(TOPICS, {}).get("topics", []) if sum(1 for i in t["facts"] if i in fx) >= MIN_ITEMS]
    for fmt in ("ODI", "TEST", "T20"):
        ids = [f["id"] for f in fx.values() if f.get("format") == fmt]
        if len(ids) >= MIN_ITEMS:
            out.append({"id": f"auto-{fmt.lower()}", "title": f"India ke {{n}} sabse bade {FMT_EN[fmt]} kaand | Top {{n}}",
                        "head": f"TOP {{n}} {FMT_EN[fmt]} KAAND", "intro": f"भारतीय {FMT_HI[fmt]} क्रिकेट के {{n}} सबसे बड़े कारनामे. नंबर एक तक रुकना.",
                        "facts": ids, "shuffle": True})
    # owner 4 Dec 2026: pool must never run dry -> 2 mixed countdowns with a new id every ISO week
    # (fresh topic ids weekly; facts re-shuffled by the seed, so the list differs from earlier weeks)
    if len(fx) >= MIN_ITEMS * 2:
        y, w, _ = C.now_ist().date().isocalendar()
        for k, (t, h) in enumerate((("India ke {n} sabse bade cricket kaand | Top {n}", "TOP {n} INDIA KAAND"),
                                    ("Team India ke {n} records jo aaj bhi zinda hain | Top {n}", "TOP {n} RECORDS"))):
            out.append({"id": f"auto-mix{k + 1}-{y}w{w:02d}", "title": t, "head": h,
                        "intro": "टीम इंडिया के {n} सबसे बड़े कारनामे, एक के बाद एक. नंबर एक तक रुकना.",
                        "facts": sorted(fx), "shuffle": True})
    return out


def pick_topic(today=None, exclude=()):
    """Least recently used topic. Topics in `exclude` (e.g. gated earlier in this run) are skipped."""
    today = today or C.now_ist().date()
    used = jload(USED, {})
    ts = [t for t in topics() if t["id"] not in set(exclude)]
    fresh = [t for t in ts if t["id"] not in used or
             (today - dt.date.fromisoformat(used[t["id"]]["date"])).days >= REPEAT_DAYS]
    pool = fresh or sorted(ts, key=lambda t: used.get(t["id"], {}).get("date", ""))
    pool.sort(key=lambda t: used.get(t["id"], {}).get("date", ""))
    return pool[0] if pool else None


def _item_scenes(f):
    """A fact's scenes without its own CTA, hook turned into a stat-style opener."""
    sc = [dict(s) for s in f["scenes"] if s.get("type") != "cta"]
    pl = (f.get("players") or [None])[0]
    for s in sc:
        s.pop("caption", None); s.pop("cap", None)
        if pl and s.get("type") in ("hook", "stat") and not s.get("player"):
            s["player"] = pl                 # owner 24 Dec 2026: this item's OWN player's match photo behind it
    return sc


TOP_REPEAT_DAYS = 90      # owner 24 Dec 2026: same #1 (183 Lord's) on several long videos -> never again within 90 days
ITEM_REPEAT_DAYS = 30


def _fact_history(today):
    """fact id -> (days since it was #1 in a long video, days since it was in one at all)."""
    top, item = {}, {}
    for u in jload(USED, {}).values():
        if not u.get("video_id") or not u.get("date"):
            continue
        age = (today - dt.date.fromisoformat(u["date"])).days
        for fid in u.get("facts", []):
            item[fid] = min(item.get(fid, 9999), age)
        if u.get("top"):
            top[u["top"]] = min(top.get(u["top"], 9999), age)
    return top, item


def build_spec(topic, n=None, today=None):
    fx = _facts()
    today = today or C.now_ist().date()
    ids = [i for i in topic["facts"] if i in fx]
    seed = zlib.crc32(f"{topic['id']}{today}".encode())
    if topic.get("shuffle"):
        ids = sorted(ids, key=lambda i: zlib.crc32(f"{seed}{i}".encode()))
    top_age, item_age = _fact_history(today)
    # fresh facts first (not in a long video for ITEM_REPEAT_DAYS), keep topic order inside each group
    ids = sorted(ids, key=lambda i: item_age.get(i, 9999) < ITEM_REPEAT_DAYS)
    n = n or min(MAX_ITEMS, len(ids))
    ids = ids[:n]
    # #1 slot = ids[0]: never a fact that was #1 within TOP_REPEAT_DAYS; choose the biggest fresh one
    recent_big = {fx[t]["thumb"]["big"] for t, a in top_age.items() if t in fx and a < TOP_REPEAT_DAYS}
    ok = [i for i in ids if top_age.get(i, 9999) >= TOP_REPEAT_DAYS and fx[i]["thumb"]["big"] not in recent_big]
    if not ok:                                   # same number on the thumbnail (e.g. three different "183"s) last
        ok = [i for i in ids if top_age.get(i, 9999) >= TOP_REPEAT_DAYS]
    if ok:
        first = ok[0]
        ids = [first] + [i for i in ids if i != first]
    order = list(reversed(ids))                      # countdown: #n ... #1
    head = topic["head"].format(n=n)
    title = topic["title"].format(n=n)
    scenes = [{"type": "title", "kicker": "CRICKET KAAND", "head": head, "big2": f"TOP {n}",
               "sub": "SIRF INDIA • SIRF RECORDS", "say": topic["intro"].format(n=n)}]
    chapters, sources, tags = [], [], []
    for k, fid in enumerate(order):
        f = fx[fid]; rank = n - k
        chapters.append((len(scenes), f"#{rank} {f['topic']}"))
        scenes.append({"type": "rank", "n": rank, "kicker": "NUMBER", "title": f["thumb"]["top"],
                       "sub": f"{f['thumb']['big']} • {f['date'][:4]}", "say": f"नंबर {rank}.", "gap": 0.5,
                       "player": (f.get("players") or [None])[0]})
        scenes += _item_scenes(f)
        sources += f["sources"][:2]; tags += f.get("tags", [])[:3]
    scenes.append({"type": "cta", "question": "AAPKA NUMBER 1?", "options": ["COMMENT KARO", "SUBSCRIBE"],
                   "footer": "CRICKET KAAND", "say": "इनमें से आपका नंबर वन कौन सा है? कमेंट में बताओ, और ऐसे और वीडियो के लिए क्रिकेट कांड को सब्सक्राइब करो."})
    chapters.append((len(scenes) - 1, "Aapka number 1?"))
    top = fx[order[-1]]
    return {"id": f"long-{topic['id']}-{(today or C.now_ist().date()).isoformat()}", "kind": "long", "topic_id": topic["id"],
            "title": title, "head": head, "scenes": scenes, "chapters": chapters,
            "sources": list(dict.fromkeys(sources)), "tags": list(dict.fromkeys(tags)),
            "badge": f"TOP {n}", "facts": order,
            "thumb": {"top": head, "big": top["thumb"]["big"], "bottom": f"#1 {top['thumb']['top']}"},
            "thumb_player": (top.get("players") or [None])[0]}


def _ts(s):
    s = int(s); return f"{s // 60}:{s % 60:02d}" if s < 3600 else f"{s // 3600}:{s % 3600 // 60:02d}:{s % 60:02d}"


def metadata(spec, timing):
    from .make import _clip_title
    fx = _facts()
    lines = [f"{spec['head'].title()} — Team India ke records, stat-graphics ke saath (Hindi).", "", "Chapters:"]
    starts = [0.0] + [s - 0.12 for s in timing["starts"][1:]]
    lines.append("0:00 Intro")
    for idx, name in spec["chapters"]:
        lines.append(f"{_ts(starts[idx])} {name}")
    lines += ["", "Is video mein:"]
    for fid in spec["facts"]:
        lines.append(f"• {fx[fid]['summary']}")
    from .make import seo_lines
    pls = list(dict.fromkeys(p for fid in spec["facts"] for p in (fx[fid].get("players") or [])[:1]))
    lines += [""] + seo_lines({"players": pls, "tags": spec["tags"]}, long=True)
    lines += ["", "Sources (har fact 2 source se check):"] + spec["sources"]
    lines += ["", "Graphics aur voice-over: Cricket Kaand (original stats video, koi match footage nahi).", "",
              "#TeamIndia #CricketKaand #IndianCricket"]
    desc = "\n".join(lines)
    if len(desc) > 4900:
        desc = desc[:4890] + "…"
    tags, total = [], 0
    for t in list(dict.fromkeys(spec["tags"] + C.BASE_TAGS + ["cricket records hindi", "top 10 cricket", "ck-" + spec["topic_id"]])):
        if total + len(t) + 3 > 480:
            break
        tags.append(t); total += len(t) + 3
    return {"title": _clip_title(spec["title"], C.LONG_TITLE_MAX), "description": desc, "tags": tags, "privacy": "public"}


def build(spec, outdir=None):
    from . import audio, gfx, thumb
    from kit.style_kit import pick_style
    outdir = outdir or os.path.join(C.OUT, spec["id"])
    os.makedirs(outdir, exist_ok=True)
    lines = [s["say"] for s in spec["scenes"]]
    gaps = [s.get("gap", 0.45) for s in spec["scenes"]]
    wavs = audio.tts(lines, os.path.join(outdir, "tts"))
    timing = audio.build_timeline(wavs, gaps=gaps)
    target = getattr(C, "LONG_TARGET_S", 250.0)
    if timing["total"] < target:                    # stretch pauses (max +1.6 s each) toward ~4:10; the last gap
        extra = min(1.6, (target - timing["total"]) / max(1, len(gaps) - 1) + 0.02)   # is not on the timeline
        gaps = [g + extra for g in gaps]
        timing = audio.build_timeline(wavs, gaps=gaps)
    elif timing["total"] > C.LONG_MAX_S - 5:        # slow voice (e.g. OmniVoice) running long: tighten pauses
        gaps = [max(0.25, g * 0.5) for g in gaps]
        timing = audio.build_timeline(wavs, gaps=gaps)
    log("long duration", round(timing["total"], 1), "s", "voice", audio.LAST_ENGINE)
    style = pick_style(spec["id"], today=C.now_ist().date().isoformat(), path=C.STYLE_HISTORY, record=True)
    look = gfx.pick_look(spec["id"])
    r = gfx.GfxRenderer(spec, timing, look, C.LONG_W, C.LONG_H, C.FPS)
    wav = audio.mix(r.events(), style["music"])
    mp4 = gfx.render_video(r, wav, os.path.join(outdir, f"{spec['id']}.mp4"))
    pal = gfx.get_palette(look["palette"])
    tcut = None
    if spec.get("thumb_player"):                  # owner 24 Dec 2026: thumbnail with the #1 player's photo
        try:
            from . import cutouts
            tcut = cutouts.for_spec({"players": [spec["thumb_player"]]})
        except Exception as e:
            log("long thumb photo skipped", type(e).__name__)
    png = thumb.make(spec["thumb"], pal, os.path.join(outdir, f"{spec['id']}_thumb.png"), cutout=tcut, key=spec["id"])
    spec["_thumb_style"] = thumb.LAST.get("style")
    meta = metadata(spec, timing)
    credits = []
    if r.used_photos or (tcut and tcut.get("kind") == "photo"):
        credits.append("Photo: BCCI (bcci.tv)")
    if tcut and tcut.get("kind") != "photo" and tcut.get("credit"):
        credits.append(tcut["credit"])
    if credits:
        meta["description"] = meta["description"].replace("\nGraphics aur voice-over", "\n" + "\n".join(credits) + "\n\nGraphics aur voice-over", 1)
    with open(os.path.join(outdir, "meta.json"), "w", encoding="utf-8") as f:
        json.dump(meta, f, ensure_ascii=False, indent=1)
    import subprocess
    subprocess.run(["ffmpeg", "-y", "-loglevel", "error", "-ss", "20", "-i", mp4, "-frames:v", "1", os.path.join(outdir, "frame20.png")], check=False)
    return {"mp4": mp4, "thumb": png, "meta": meta, "duration": round(timing["total"], 1), "voice": audio.LAST_ENGINE,
            "style": {"music": style["music"], **look}, "photo_fx": "gfx-long", "photos": [], "outdir": outdir}


def mark_used(topic_id, video_id, spec=None):
    u = jload(USED, {})
    e = {"date": C.now_ist().date().isoformat(), "video_id": video_id}
    if spec and video_id:
        e["facts"] = list(spec.get("facts", [])); e["top"] = (spec.get("facts") or [None])[-1]
        e["thumb_style"] = spec.get("_thumb_style")
    u[topic_id] = e; jsave(USED, u)
