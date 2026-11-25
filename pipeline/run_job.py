"""GitHub Actions entry: get source -> find moments -> pick templates -> render -> metadata -> release + Telegram preview.

Env:
  JOB          JSON string: {"id":..., "source":"<url | tg:FILE_ID | release:TAG>", "srt":"<url|tg:..>",
                "player":..,"match":..,"teams":[..],"template":"auto|name","max":3,"moments":[...optional]}
  WORKER_URL, ADMIN_KEY   Cloudflare Worker (Telegram proxy, state, trends)
  GITHUB_REPOSITORY, GH_TOKEN  (provided by Actions)
"""
import json, os, re, pathlib, random, subprocess, sys, time, urllib.request, urllib.parse
sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent.parent))
from pipeline import moments as M, engine, router, metadata, filter as F

WORK = pathlib.Path(os.environ.get("WORKDIR", "/tmp/job")); WORK.mkdir(parents=True, exist_ok=True)
OUT = pathlib.Path(os.environ.get("OUT_DIR", "out")); OUT.mkdir(parents=True, exist_ok=True)
WURL = os.environ.get("WORKER_URL", "").rstrip("/"); KEY = os.environ.get("ADMIN_KEY", "")


def api(path, data=None, method=None):
    if not WURL: return None
    req = urllib.request.Request(WURL + path, data=json.dumps(data).encode() if data is not None else None,
                                 method=method or ("POST" if data is not None else "GET"),
                                 headers={"x-admin-key": KEY, "content-type": "application/json",
                                          "user-agent": "Mozilla/5.0 (X11; Linux x86_64) cricket-shorts/1.2"})
    try:
        return json.loads(urllib.request.urlopen(req, timeout=60).read() or b"null")
    except Exception as e:
        print("api fail", path, e); return None


QUIET = False


def tg(method, fields, files=None):
    """Telegram via Worker proxy (token lives only in the Worker). Autopilot jobs stay silent (user rule
    2026-11-16: no routine Telegram updates, only real breakages)."""
    if not WURL or QUIET: return
    cmd = ["curl", "-s", "-X", "POST", "-H", f"x-admin-key: {KEY}", f"{WURL}/api/tg/{method}"]
    for k, v in fields.items(): cmd += ["-F", f"{k}={v}"]
    for k, v in (files or {}).items(): cmd += ["-F", f"{k}=@{v}"]
    print(subprocess.run(cmd, capture_output=True, text=True).stdout[:300])


def fetch_tgbig(spec, dest):
    """Files over 20MB sent to the bot: download via MTProto (bot session, up to 2GB)."""
    import asyncio, json as _j
    out = subprocess.run(["curl", "-s", "--fail", "-H", f"x-admin-key: {KEY}", f"{WURL}/api/tgmt"],
                         capture_output=True, text=True, check=True).stdout
    c = _j.loads(out)
    _, chat, mid = spec.split(":")
    from pyrogram import Client
    async def go():
        async with Client("ck", api_id=int(c["api_id"]), api_hash=c["api_hash"], bot_token=c["bot_token"],
                          in_memory=True, no_updates=True) as app:
            m = await app.get_messages(int(chat), int(mid))
            return await app.download_media(m, file_name=dest)
    p = asyncio.run(go())
    if not p or not os.path.exists(p): raise RuntimeError("telegram big file download failed")
    return p


def fetch(spec, dest):
    if not spec: return None
    if spec.startswith("tgbig:"):
        return fetch_tgbig(spec, dest)
    if spec.startswith("tg:"):
        url = f"{WURL}/api/tgfile/{urllib.parse.quote(spec[3:])}"
        subprocess.run(["curl", "-sL", "--fail", "-H", f"x-admin-key: {KEY}", "-o", dest, url], check=True)
    elif spec.startswith("release:"):
        subprocess.run(["gh", "release", "download", spec[8:], "-D", str(WORK), "--clobber"], check=True)
        vids = sorted(WORK.glob("*.mp4")) + sorted(WORK.glob("*.mkv")) + sorted(WORK.glob("*.webm"))
        if dest.endswith(".srt"):
            s = sorted(WORK.glob("*.srt")); return str(s[0]) if s else None
        return str(vids[0])
    elif ".m3u8" in spec or "icc-cricket.com" in spec or "bcci.tv" in spec:
        # official board sites (BCCI on Mux HLS, ICC): no bot wall, full 1080p
        base = str(WORK / "src")
        for cmd in (["yt-dlp", "-f", "bv*[height<=1080]+ba/b[height<=1080]/b", "--merge-output-format", "mp4",
                     "--retries", "5", "-o", base + ".%(ext)s", spec],
                    ["ffmpeg", "-loglevel", "error", "-y", "-i", spec, "-c", "copy", base + ".mp4"]):
            if subprocess.run(cmd).returncode == 0 and os.path.exists(base + ".mp4"):
                return base + ".mp4"
        raise RuntimeError("download blocked")
    elif any(h in spec for h in ("youtube.com", "youtu.be", "instagram.com", "x.com", "twitter.com", "facebook.com")):
        base = str(WORK / "yt")
        cmd = ["yt-dlp", "-f", "bv*[height<=1080][ext=mp4]+ba[ext=m4a]/b[height<=1080]/b", "--merge-output-format", "mp4",
               "--write-auto-subs", "--write-subs", "--sub-langs", "en.*,hi.*", "--convert-subs", "srt",
               "--retries", "3", "-o", base + ".%(ext)s"]
        # datacenter IPs often get YouTube's bot check: retry with other player clients before giving up
        for extra in ([], ["--extractor-args", "youtube:player_client=tv,web_safari"],
                      ["--extractor-args", "youtube:player_client=mweb,android_vr"]):
            if subprocess.run(cmd + extra + [spec]).returncode == 0 and os.path.exists(base + ".mp4"):
                return base + ".mp4"
        raise RuntimeError("download blocked")
    else:
        subprocess.run(["curl", "-sL", "--fail", "-o", dest, spec], check=True)
    return dest


def transcribe(src, dest):
    """Commentary to subtitles on CPU (free, offline) so moments like 'six', 'out', 'hundred' are found
    even when the source ships no captions (BCCI/ICC clips)."""
    try:
        import numpy as np
        from faster_whisper import WhisperModel
        raw = subprocess.run(["ffmpeg", "-loglevel", "error", "-i", src, "-f", "s16le", "-ac", "1", "-ar", "16000", "-"],
                             capture_output=True).stdout
        audio = np.frombuffer(raw, np.int16).astype(np.float32) / 32768
        model = WhisperModel("base.en", device="cpu", compute_type="int8", cpu_threads=os.cpu_count() or 2)
        segs, _ = model.transcribe(audio, vad_filter=True, beam_size=1, language="en")
        ts = lambda x: f"{int(x//3600):02}:{int(x%3600//60):02}:{x%60:06.3f}".replace(".", ",")
        out = [f"{i}\n{ts(sg.start)} --> {ts(sg.end)}\n{sg.text.strip()}\n" for i, sg in enumerate(segs, 1)]
        if not out: return None
        pathlib.Path(dest).write_text("\n".join(out)); return dest
    except Exception as e:
        print("transcribe fail", e); return None


HIGH = {"six", "wicket", "catch", "milestone", "finish"}
GATE = 3.5
TITLE_TYPE = [("milestone", r"century|hundred|\bton\b|fifty|half[- ]century|\b\d{2,3}\*?\b(?!\s*/)"),
              ("finish", r"winning|wins|won|last over|last ball|super over"), ("wicket", r"wicket|bowled|fifer|five[- ]for|\d/\d"),
              ("catch", r"catch|stunner|blinder"), ("six", r"\bsix|sixes|maximum")]


def dup_key(m, title):
    """Same player + same event (+ type when the player only comes from the title) = already posted."""
    c = metadata.parse_source_title(title)
    who = (m.get("star") or c.get("player") or c.get("vs") or "").lower().strip()
    ev = (c.get("event") or c.get("vs") or "").lower().strip()
    return f"{who}|{ev}|{m.get('type', '')}" if who else ""


def main():
    global QUIET
    job = json.loads(os.environ["JOB"])
    QUIET = bool(job.get("auto"))
    jid = job.get("id") or time.strftime("j%m%d%H%M")
    api("/api/job", {"id": jid, "status": "rendering", "job": job})
    if job.get("auto") and not F.india_men(job.get("title_hint", "")):   # content rule: India senior men only
        api("/api/job", {"id": jid, "status": "skipped"})
        tg("sendMessage", {"text": f"⏭ {jid}: India men's team ka match nahi hai, skip.", "disable_notification": "true"}); return
    tg("sendChatAction", {"action": "upload_video"})
    try:
        src = fetch(job["source"], str(WORK / "src.mp4"))
        srt = fetch(job.get("srt"), str(WORK / "src.srt")) if job.get("srt") else None
        if not srt:
            cands = sorted(WORK.glob("*.srt")); srt = str(cands[0]) if cands else None
        if not srt and M.duration(src) <= 25 * 60:
            srt = transcribe(src, str(WORK / "asr.srt"))
    except Exception as e:
        if job.get("auto"):   # autopilot: note it quietly and move on to the next highlight
            api("/api/job", {"id": jid, "status": "skipped"})
            tg("sendMessage", {"text": f"⏭ Autopilot: ye highlight download nahi hua (YouTube block). Agla highlight try karunga.",
                               "disable_notification": "true"}); return
        tg("sendMessage", {"text": f"❌ Source video nahi mila ({jid}). YouTube ne block kiya ho toh video seedha bot ko bhejo (20MB tak) ya dusra link do."})
        raise
    events = M.parse_srt(pathlib.Path(srt).read_text(errors="ignore")) if srt else []
    perf = (api("/api/perf") or {}).get("bias", {})
    if job.get("auto"):   # quality gate: only clearly big, high-impact moments go out on autopilot
        th = job.get("title_hint", "")
        found = M.find(src, srt, max_n=6, title=th, bias=perf)
        moms = [m for m in found if m.get("text") and m.get("type") in HIGH and m.get("q", 0) >= GATE]
        if not moms and found and M.duration(src) <= 150 and F.famous(th):   # short official clip of one famous moment
            best = max(found, key=lambda m: m.get("q", 0))
            if best.get("q", 0) >= 2.0:
                best["type"] = next((t for t, rx in TITLE_TYPE if re.search(rx, th, re.I)), best["type"]); moms = [best]
        posted = (api("/api/posted") or {}).get("keys", [])
        moms = [m for m in moms if dup_key(m, th) not in posted][:int(job.get("max", 2))]
    else:
        moms = job.get("moments") or M.find(src, srt, max_n=int(job.get("max", 3)))
    if not moms:
        api("/api/job", {"id": jid, "status": "skipped"})
        tg("sendMessage", {"text": f"🤷 {jid}: koi bada moment nahi mila, skip." if job.get("auto") else f"🤷 {jid}: koi bada moment nahi mila. Time batao (jaise 7:12) toh wahi bana dunga.",
                           "disable_notification": "true" if job.get("auto") else "false"}); return
    hist = (api("/api/history") or {}).get("templates", [])
    if job.get("avoid"): hist += [job["avoid"]] * 2      # "naya style" button: never repeat that template
    trends = (api("/api/trends") or {}).get("terms", [])
    rnd = random.Random()
    results = []
    for i, m in enumerate(moms):
        if job.get("title_hint"): m["title_hint"] = job["title_hint"]
        if job.get("evergreen"): m["evergreen"] = True
        for k in ("player", "match", "teams", "kicker", "title", "score", "stats", "fix"):
            if job.get(k) and not m.get(k): m[k] = job[k]
        if not m.get("kicker") and job.get("match"): m["kicker"] = job["match"]
        tpl = router.pick(m, hist, rnd, force=None if job.get("template", "auto") == "auto" else job["template"])
        hist.append(tpl)
        name = f"{jid}_{i + 1}_{tpl}"
        t0 = time.time()
        try:
            r = engine.render(src, m, tpl, str(OUT / f"{name}.mp4"), events, seed=rnd.randint(1, 9999))
        except Exception as e:
            print("render fail", tpl, e)
            tpl = "cinematic"; name = f"{jid}_{i + 1}_{tpl}"
            r = engine.render(src, m, tpl, str(OUT / f"{name}.mp4"), events, seed=1)
        meta = metadata.make(m, trends, rnd)
        meta.update(template=tpl, moment=m, duration=r["duration"], file=f"{name}.mp4", thumb=f"{name}.jpg", cover_ms=r.get("cover_ms"),
                    render_sec=round(time.time() - t0))
        (OUT / f"{name}.json").write_text(json.dumps(meta, ensure_ascii=False, indent=1))
        results.append(meta)
    api("/api/history", {"templates": hist[-30:]})
    keys = [k for k in (dup_key(r["moment"], job.get("title_hint", "")) for r in results) if k]
    if keys: api("/api/posted", {"keys": keys})
    # store outputs as a GitHub release (free storage; Worker deletes it 24h after upload)
    tag = f"out-{jid}"
    files = [str(p) for p in sorted(OUT.glob(f"{jid}_*"))]
    subprocess.run(["gh", "release", "create", tag, *files, "--title", tag, "--notes", "auto render", "--prerelease"], check=True)
    api("/api/job", {"id": jid, "status": "rendered", "tag": tag, "items": [
        {"file": r["file"], "template": r["template"], "title": r["title"], "duration": r["duration"], "moment": r["moment"],
         "q": r["moment"].get("q", 0), "type": r["moment"].get("type"),
         "player": (r["moment"].get("star") or r.get("ctx", {}).get("player") or "").lower()} for r in results]})
    auto = bool(job.get("auto"))
    for n, r in enumerate(results):
        cap = f"🎬 {r['title']}\n⏱ {r['duration']}s · {r['template']} · {r['moment']['type']}\n\n{' '.join(r['hashtags'])}"
        f = {"caption": cap[:1000], "supports_streaming": "true", "disable_notification": "true" if auto else "false"}
        if auto:   # autopilot: status only, Worker uploads by itself
            f["caption"] = ("⚡ Auto · upload time table pe jayega\n" + cap)[:1000]
        else:
            f["reply_markup"] = json.dumps({"inline_keyboard": [[{"text": "✅ Upload", "callback_data": f"up|{jid}|{n}"},
                                   {"text": "🔁 Naya style", "callback_data": f"re|{jid}|{n}"},
                                   {"text": "❌ Hatao", "callback_data": f"rj|{jid}|{n}"}]]}, ensure_ascii=False)
        tg("sendVideo", f, {"video": str(OUT / r["file"]), "thumbnail": str(OUT / r["thumb"])})


if __name__ == "__main__":
    main()
