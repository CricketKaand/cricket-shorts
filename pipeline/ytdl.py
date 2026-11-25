"""Server-side download chain for YouTube / Instagram / X / Facebook links (all free, no cookies, no login).

Order (first that gives a playable mp4 wins):
  A  yt-dlp (latest) + bgutil PO-token provider (HTTP server on 127.0.0.1:4416, started by the workflow),
     several player clients
  A2 same, through Tor with South-Asia exit nodes (only when YouTube says geo-blocked / bot check and tor is up)
  B  public cobalt instances that need no auth (API v10/v11: POST / {url, videoQuality})
  C  Invidious / Piped instances with proxied streams
  D  free India HTTP proxies (proxyscrape list) for geo-locked videos
Raises DownloadError(reason) with a short Hinglish reason when every route fails.

CLI probe (no render, no upload):  python -m pipeline.ytdl --probe URL [URL..]
"""
import json, os, re, shutil, socket, subprocess, sys, time, urllib.request, urllib.parse

UA = "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/131.0 Safari/537.36"
COBALT = [x for x in os.environ.get("COBALT_EXTRA", "").split(",") if x] + [
    "https://rue-cobalt.xenon.zone", "https://cobaltapi.cjs.nz", "https://downloadapi.stuff.solutions",
    "https://cobalt-api.kwiatekmiki.com", "https://api.cobalt.tools"]
INVIDIOUS = ["https://inv.nadeko.net", "https://invidious.nerdvpn.de", "https://yewtu.be", "https://inv.tux.pizza",
             "https://invidious.privacyredirect.com", "https://iv.melmac.space", "https://yt.artemislena.eu",
             "https://invidious.materialio.us", "https://invidious.protokolla.fi"]
PIPED = ["https://pipedapi.kavin.rocks", "https://api.piped.private.coffee", "https://pipedapi.adminforge.de",
         "https://pipedapi.nosebs.ru", "https://piped-api.privacy.com.de", "https://pipedapi.leptons.xyz"]
SOUTH_ASIA = "{in},{bd},{pk},{lk},{np}"


class DownloadError(RuntimeError):
    pass


def _vid(url):
    m = re.search(r"(?:v=|youtu\.be/|shorts/|embed/|live/)([\w-]{11})", url)
    return m.group(1) if m else None


def _ok(path, min_bytes=300_000):
    if not path or not os.path.exists(path) or os.path.getsize(path) < min_bytes: return False
    r = subprocess.run(["ffprobe", "-v", "error", "-select_streams", "v:0", "-show_entries", "stream=codec_name",
                        "-of", "csv=p=0", path], capture_output=True, text=True)
    return bool(r.stdout.strip())


def _why(err):
    e = err.lower()
    if "your country" in e or "geo" in e and "restrict" in e or "not available in your" in e: return "geo"
    if "confirm you" in e or "not a bot" in e or "sign in to confirm" in e or "429" in e: return "bot"
    if "private video" in e or "video unavailable" in e or "has been removed" in e or "members-only" in e: return "gone"
    if "age" in e and ("confirm your age" in e or "inappropriate" in e): return "age"
    return "other"


def _pot_up():
    try:
        socket.create_connection(("127.0.0.1", 4416), timeout=2).close(); return True
    except OSError:
        return False


def _tor_up():
    try:
        socket.create_connection(("127.0.0.1", 9050), timeout=2).close(); return True
    except OSError:
        return False


def _ytdlp(url, base, extra, log, subs=True, timeout=900):
    cmd = ["yt-dlp", "-f", "bv*[height<=1080][ext=mp4]+ba[ext=m4a]/bv*[height<=1080]+ba/b[height<=1080]/b",
           "--merge-output-format", "mp4", "--retries", "3", "--fragment-retries", "5", "--no-playlist",
           "--socket-timeout", "30", "-o", base + ".%(ext)s"]
    if subs: cmd += ["--write-auto-subs", "--write-subs", "--sub-langs", "en.*,hi.*", "--convert-subs", "srt"]
    try:
        p = subprocess.run(cmd + extra + [url], capture_output=True, text=True, timeout=timeout)
    except subprocess.TimeoutExpired:
        return None, "timeout"
    out = (p.stdout[-1500:] + p.stderr[-2500:])
    if p.returncode == 0 and _ok(base + ".mp4"): return base + ".mp4", ""
    errs = [l for l in out.splitlines() if "ERROR" in l or "WARNING" in l and ("pot" in l.lower() or "bot" in l.lower())]
    log("   yt-dlp fail:", (errs[-1] if errs else out[-300:]).strip()[:300])
    return None, out


def _curl(url, dest, proxy=None, timeout=900, headers=None):
    cmd = ["curl", "-sL", "--fail", "--retry", "2", "-m", str(timeout), "-A", UA, "-o", dest]
    for h in headers or []: cmd += ["-H", h]
    if proxy: cmd += ["-x", proxy]
    return subprocess.run(cmd + [url]).returncode == 0 and _ok(dest)


def _post(url, data, timeout=40):
    req = urllib.request.Request(url, data=json.dumps(data).encode(), method="POST",
                                 headers={"accept": "application/json", "content-type": "application/json", "user-agent": UA})
    try:
        return json.loads(urllib.request.urlopen(req, timeout=timeout).read())
    except urllib.error.HTTPError as e:
        try: return json.loads(e.read())
        except Exception: return {"status": "error", "error": {"code": f"http {e.code}"}}
    except Exception as e:
        return {"status": "error", "error": {"code": str(e)[:80]}}


def _get(url, timeout=30):
    req = urllib.request.Request(url, headers={"user-agent": UA, "accept": "application/json"})
    try:
        return json.loads(urllib.request.urlopen(req, timeout=timeout).read())
    except Exception as e:
        return {"error": str(e)[:120]}


# ---------------------------------------------------------------- routes
def route_ytdlp(url, base, log):
    reasons = []
    pot = _pot_up()
    log(f" A: yt-dlp + PO token ({'bgutil server up' if pot else 'no bgutil server, script mode if available'})")
    clients = ["default", "web_safari,mweb,tv", "mweb", "tv,web_embedded", "web"]
    for c in clients:
        extra = [] if c == "default" else ["--extractor-args", f"youtube:player_client={c}"]
        p, err = _ytdlp(url, base, extra, log)
        if p: return p, f"yt-dlp({c})"
        reasons.append(_why(err))
        if reasons[-1] in ("gone", "geo"): break
    return None, reasons


def route_tor(url, base, log):
    if not _tor_up(): return None, ["no-tor"]
    log(" A2: yt-dlp + PO token via Tor (South Asia exits)")
    reasons = []
    for i in range(3):   # new circuit each try
        if i: _tor_newnym(); time.sleep(5)
        p, err = _ytdlp(url, base, ["--proxy", "socks5h://127.0.0.1:9050",
                                    "--extractor-args", "youtube:player_client=web_safari,mweb,tv"], log, subs=False, timeout=1200)
        if p: return p, "tor"
        reasons.append(_why(err))
    return None, reasons


def _tor_newnym():
    try:
        s = socket.create_connection(("127.0.0.1", 9051), timeout=3)
        s.sendall(b'AUTHENTICATE ""\r\nSIGNAL NEWNYM\r\nQUIT\r\n'); s.recv(200); s.close()
    except OSError:
        pass


def route_cobalt(url, base, log):
    log(" B: cobalt instances")
    reasons = []
    for api in COBALT:
        r = _post(api.rstrip("/") + "/", {"url": url, "videoQuality": "1080", "youtubeVideoCodec": "h264", "filenameStyle": "basic"})
        st = r.get("status")
        if st in ("tunnel", "redirect", "stream") and r.get("url"):
            if _curl(r["url"], base + ".mp4"): return base + ".mp4", "cobalt " + api
            reasons.append("cobalt-dl"); log("   ", api, "tunnel download failed")
        elif st == "local-processing" and r.get("tunnel"):
            t = r["tunnel"]
            if len(t) >= 2 and _curl(t[0], base + ".v") and subprocess.run(["curl", "-sL", "--fail", "-m", "900", "-A", UA, "-o", base + ".a", t[1]]).returncode == 0:
                subprocess.run(["ffmpeg", "-loglevel", "error", "-y", "-i", base + ".v", "-i", base + ".a", "-c", "copy", base + ".mp4"])
                if _ok(base + ".mp4"): return base + ".mp4", "cobalt " + api
        else:
            code = (r.get("error") or {}).get("code", st)
            log("   ", api, code); reasons.append(str(code))
    return None, reasons


def route_invidious(url, base, log):
    vid = _vid(url)
    if not vid: return None, ["not-youtube"]
    log(" C: Invidious / Piped proxied streams")
    reasons = []
    for h in INVIDIOUS:
        d = _get(f"{h}/api/v1/videos/{vid}?local=true")
        if not isinstance(d, dict) or d.get("error") or not d.get("formatStreams"):
            reasons.append("inv"); log("   ", h, str(d.get("error") if isinstance(d, dict) else "bad")[:80]); continue
        fs = sorted(d["formatStreams"], key=lambda f: int(re.sub(r"\D", "", f.get("resolution", "0") or "0") or 0), reverse=True)
        u = fs[0]["url"]; u = u if u.startswith("http") else h + u
        if _curl(u, base + ".mp4"): return base + ".mp4", "invidious " + h
    for h in PIPED:
        d = _get(f"{h}/streams/{vid}")
        if not isinstance(d, dict) or d.get("error") or not d.get("videoStreams"):
            reasons.append("piped"); log("   ", h, str((d or {}).get("error", "bad"))[:80]); continue
        vs = [v for v in d["videoStreams"] if (v.get("height") or 0) <= 1080 and "mp4" in (v.get("mimeType") or "")]
        vs.sort(key=lambda v: v.get("height") or 0, reverse=True)
        au = sorted([a for a in d.get("audioStreams", []) if "mp4" in (a.get("mimeType") or "")], key=lambda a: a.get("bitrate") or 0, reverse=True)
        if vs and not vs[0].get("videoOnly") and _curl(vs[0]["url"], base + ".mp4"): return base + ".mp4", "piped " + h
        if vs and au and _curl(vs[0]["url"], base + ".v.mp4") and _curl(au[0]["url"], base + ".a.m4a"):
            subprocess.run(["ffmpeg", "-loglevel", "error", "-y", "-i", base + ".v.mp4", "-i", base + ".a.m4a", "-c", "copy", base + ".mp4"])
            if _ok(base + ".mp4"): return base + ".mp4", "piped " + h
    return None, reasons


def route_inproxy(url, base, log, n=8):
    log(" D: free India proxies")
    try:
        txt = urllib.request.urlopen(urllib.request.Request(
            "https://api.proxyscrape.com/v4/free-proxy-list/get?request=display_proxies&country=in&protocol=http"
            "&proxy_format=protocolipport&format=text&timeout=4000", headers={"user-agent": UA}), timeout=30).read().decode()
    except Exception as e:
        return None, ["proxylist " + str(e)[:60]]
    proxies = [l.strip() for l in txt.splitlines() if l.strip().startswith("http")][:n]
    reasons = []
    for px in proxies:
        p, err = _ytdlp(url, base, ["--proxy", px, "--extractor-args", "youtube:player_client=web_safari,mweb,tv"], log, subs=False, timeout=300)
        if p: return p, "proxy " + px
        reasons.append(_why(err))
    return None, reasons or ["no-proxies"]


REASON_TXT = {"geo": "video sirf India region me khulti hai aur server bahar hai",
              "bot": "YouTube ne server ko bot samajh ke roka",
              "gone": "video private/hata di gayi hai", "age": "age-restricted video hai (login chahiye)"}


def download(url, workdir, log=print, routes=None):
    """Returns (path, route). Raises DownloadError(short Hinglish reason)."""
    base = os.path.join(str(workdir), "yt")
    yt = bool(_vid(url))
    chain = routes or ([route_ytdlp, route_tor, route_cobalt, route_invidious, route_inproxy] if yt else [route_ytdlp, route_cobalt])
    seen = []
    for r in chain:
        t0 = time.time()
        try:
            p, info = r(url, base, log)
        except Exception as e:
            p, info = None, ["crash " + str(e)[:80]]
        log(f"   -> {r.__name__}: {'OK ' + info if p else 'fail'} ({time.time() - t0:.0f}s)")
        if p: return p, info
        seen += info if isinstance(info, list) else [str(info)]
        if "gone" in seen: break
    why = next((REASON_TXT[k] for k in ("gone", "age", "geo", "bot") if k in seen), "saare free raaste band mile")
    raise DownloadError(why)


if __name__ == "__main__" and len(sys.argv) > 2 and sys.argv[1] == "--probe":
    import tempfile
    res = {}
    names = os.environ.get("PROBE_ROUTES", "route_ytdlp,route_tor,route_cobalt,route_invidious,route_inproxy").split(",")
    for u in sys.argv[2:]:
        for n in names:
            d = tempfile.mkdtemp()
            print(f"\n===== {u} :: {n}", flush=True)
            t0 = time.time()
            try:
                p, info = globals()[n](u, os.path.join(d, "yt"), lambda *a: print(*a, flush=True))
            except Exception as e:
                p, info = None, ["crash " + str(e)]
            mb = round(os.path.getsize(p) / 1e6, 1) if p else 0
            res[f"{u} :: {n}"] = {"ok": bool(p), "info": info, "mb": mb, "sec": round(time.time() - t0)}
            print("RESULT", json.dumps(res[f"{u} :: {n}"]), flush=True)
            shutil.rmtree(d, ignore_errors=True)
    print("\nSUMMARY " + json.dumps(res, indent=1))
    open(os.environ.get("PROBE_OUT", "probe.json"), "w").write(json.dumps(res, indent=1))
