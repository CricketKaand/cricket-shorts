"""Upload one rendered short to YouTube Shorts, Instagram Reels and Facebook Reels.
Each platform runs only if its secrets exist; missing ones are reported, never crash the others.

Env: JOB_ID, INDEX, PLATFORMS (yt,ig,fb), WORKER_URL, ADMIN_KEY
  YouTube : YT_CLIENT_ID, YT_CLIENT_SECRET, YT_REFRESH_TOKEN
  Meta    : META_PAGE_TOKEN (long-lived Page token), FB_PAGE_ID, IG_USER_ID
"""
import json, os, pathlib, subprocess, sys, time, urllib.parse, urllib.request
sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent.parent))
from pipeline.run_job import api, tg

E = os.environ.get
G = "https://graph.facebook.com/v21.0"


def http(url, data=None, headers=None, method=None):
    body = urllib.parse.urlencode(data).encode() if isinstance(data, dict) else data
    req = urllib.request.Request(url, data=body, headers=headers or {}, method=method)
    with urllib.request.urlopen(req, timeout=300) as r:
        raw = r.read(); return json.loads(raw) if raw else {}, r.headers


# ---------------------------------------------------------------- claim / strike guard
CLAIM_REASONS = ("claim", "copyright", "trademark", "legal")


def claim_verdict(item):
    """videos.list item -> reason string when YouTube rejected or region-blocked the upload, else None."""
    if not item: return None
    st = item.get("status") or {}
    if st.get("uploadStatus") == "rejected" and (st.get("rejectionReason") or "").lower() in CLAIM_REASONS:
        return f"rejected ({st.get('rejectionReason')})"
    rr = (item.get("contentDetails") or {}).get("regionRestriction") or {}
    if rr.get("blocked"):
        return "blocked in " + ("India" if "IN" in rr["blocked"] else f"{len(rr['blocked'])} countries")
    if "allowed" in rr and "IN" not in (rr.get("allowed") or []):
        return "blocked in India"
    return None


def set_thumb(at, vid, thumb):
    if not (thumb and os.path.exists(thumb)): return
    try:
        http(f"https://www.googleapis.com/upload/youtube/v3/thumbnails/set?videoId={vid}", open(thumb, "rb").read(),
             {"Authorization": f"Bearer {at}", "Content-Type": "image/jpeg"}, "POST")
    except Exception as e: print("thumb skip", e, getattr(e, "read", lambda: b"")()[:200])


def yt_after_upload(at, vid, thumb=None, tries=9, wait=30):
    """Poll the fresh upload (1 quota unit each). Shorts accept a custom cover only once
    processingDetails.processingStatus == succeeded (Data API, 3 Nov 2026), so the cover goes on then;
    Content ID usually acts in the same window. Returns a claim reason or None."""
    thumbed = False
    for i in range(tries):
        try:
            res, _ = http(f"https://www.googleapis.com/youtube/v3/videos?part=status,contentDetails,processingDetails&id={vid}",
                          headers={"Authorization": f"Bearer {at}"})
            item = (res.get("items") or [None])[0]
            v = claim_verdict(item)
            if v: return v
            ps = ((item or {}).get("processingDetails") or {}).get("processingStatus")
            if ps == "succeeded" and not thumbed:
                set_thumb(at, vid, thumb); thumbed = True
            if ps == "failed": return None
            if thumbed and (item.get("status") or {}).get("uploadStatus") == "processed" and i >= 2: return None
        except Exception as e:
            print("post-upload check skip", e)
        time.sleep(wait)
    if not thumbed: set_thumb(at, vid, thumb)   # last try; harmless if YouTube still ignores it
    return None


def report_claim(job, meta, vid, reason):
    j = job.get("job") or {}
    api("/api/blocked", {"vid": vid, "reason": reason, "src_id": j.get("src_id") or j.get("source", ""),
                         "url": j.get("src_page") or j.get("source", ""), "owner": j.get("src_owner", ""),
                         "title": j.get("title_hint") or meta.get("title", ""), "job": job.get("id")})


def youtube(video, meta, thumb, job=None):
    if E("YT_CLIENT_ID") and E("YT_REFRESH_TOKEN"):
        tok, _ = http("https://oauth2.googleapis.com/token", dict(client_id=E("YT_CLIENT_ID"), client_secret=E("YT_CLIENT_SECRET"),
                      refresh_token=E("YT_REFRESH_TOKEN"), grant_type="refresh_token"))
        at = tok["access_token"]
    else:   # credentials live in the Worker; it hands out a short-lived access token only
        at = (api("/api/ytaccess") or {}).get("access_token")
        if not at: return "skip: YouTube connect nahi hua"
    body = json.dumps({"snippet": {"title": meta["title"], "description": meta["description"], "tags": meta["tags"],
                                   "categoryId": "17", "defaultLanguage": "hi"},
                       "status": {"privacyStatus": E("YT_PRIVACY", "public"), "selfDeclaredMadeForKids": False}}).encode()
    size = os.path.getsize(video)
    _, h = http("https://www.googleapis.com/upload/youtube/v3/videos?uploadType=resumable&part=snippet,status", body,
                {"Authorization": f"Bearer {at}", "Content-Type": "application/json; charset=UTF-8",
                 "X-Upload-Content-Length": str(size), "X-Upload-Content-Type": "video/mp4"}, "POST")
    res, _ = http(h["Location"], open(video, "rb").read(), {"Authorization": f"Bearer {at}", "Content-Type": "video/mp4"}, "PUT")
    vid = res["id"]
    try:   # pinned-style first comment (needs youtube.force-ssl scope)
        http("https://www.googleapis.com/youtube/v3/commentThreads?part=snippet",
             json.dumps({"snippet": {"videoId": vid, "topLevelComment": {"snippet": {"textOriginal": meta["comment"]}}}}).encode(),
             {"Authorization": f"Bearer {at}", "Content-Type": "application/json"}, "POST")
    except Exception as e: print("comment skip", e)
    reason = yt_after_upload(at, vid, thumb)
    if reason:
        report_claim(job or {}, meta, vid, reason)
        return f"https://youtube.com/shorts/{vid} (claim: {reason})"
    return f"https://youtube.com/shorts/{vid}"


def instagram(public_url, meta):
    if not (E("META_PAGE_TOKEN") and E("IG_USER_ID")): return "skip: Instagram connect nahi hua"
    tk = E("META_PAGE_TOKEN"); ig = E("IG_USER_ID")
    f = dict(media_type="REELS", video_url=public_url, caption=meta["caption"], share_to_feed="true", access_token=tk)
    if meta.get("cover_ms"): f["thumb_offset"] = str(int(meta["cover_ms"]))   # cover = the moment's peak frame
    c, _ = http(f"{G}/{ig}/media", f)
    for _ in range(60):
        st, _ = http(f"{G}/{c['id']}?fields=status_code&access_token={tk}")
        if st.get("status_code") == "FINISHED": break
        if st.get("status_code") == "ERROR": return "fail: IG processing error"
        time.sleep(10)
    p, _ = http(f"{G}/{ig}/media_publish", dict(creation_id=c["id"], access_token=tk))
    perm, _ = http(f"{G}/{p['id']}?fields=permalink&access_token={tk}")
    return perm.get("permalink", "posted")


def facebook(public_url, meta):
    if not (E("META_PAGE_TOKEN") and E("FB_PAGE_ID")): return "skip: Facebook connect nahi hua"
    tk = E("META_PAGE_TOKEN"); pg = E("FB_PAGE_ID")
    s, _ = http(f"{G}/{pg}/video_reels", dict(upload_phase="start", access_token=tk))
    vid = s["video_id"]
    http(s["upload_url"], b"", {"Authorization": f"OAuth {tk}", "file_url": public_url}, "POST")
    for _ in range(40):
        st, _ = http(f"{G}/{vid}?fields=status&access_token={tk}")
        if st.get("status", {}).get("uploading_phase", {}).get("status") == "complete": break
        time.sleep(8)
    http(f"{G}/{pg}/video_reels", dict(upload_phase="finish", video_id=vid, video_state="PUBLISHED",
                                       description=meta["caption"], access_token=tk))
    return f"https://facebook.com/reel/{vid}"


def main():
    jid, idx = E("JOB_ID"), int(E("INDEX", "0"))
    plats = (E("PLATFORMS") or "yt,ig,fb").split(",")
    job = api(f"/api/job/{jid}") or {}
    item = job["items"][idx]
    jb = job.get("job") or {}
    if jb.get("auto"):   # last safety gate: India senior men's team content only (user rule 2026-11-16)
        from pipeline.filter import india_men
        if not india_men(jb.get("title_hint", "")):
            print("skip: not India men", jb.get("title_hint")); return
    d = pathlib.Path("/tmp/pub"); d.mkdir(exist_ok=True)
    name = item["file"][:-4]
    subprocess.run(["gh", "release", "download", job["tag"], "-D", str(d), "-p", f"{name}*", "--clobber"], check=True)
    meta = json.loads((d / f"{name}.json").read_text())
    video, thumb = str(d / f"{name}.mp4"), str(d / f"{name}.jpg")
    yt_video = str(d / f"{name}_yt.mp4") if (d / f"{name}_yt.mp4").exists() else video   # end card says SUBSCRIBE
    public = f"{E('WORKER_URL').rstrip('/')}/f/{jid}/{item['file']}?k={job.get('pub', '')}"   # Worker streams the release asset
    res = {}
    for p, fn in (("yt", lambda: youtube(yt_video, meta, thumb, job)), ("ig", lambda: instagram(public, meta)),
                  ("fb", lambda: facebook(public, meta))):
        if p not in plats: continue
        try: res[p] = fn()
        except Exception as e:
            err = getattr(e, "read", lambda: b"")()[:300]; res[p] = f"fail: {e} {err}"
    api("/api/job", {"id": jid, "uploaded": idx, "links": res})
    # daily limit / token quota hit: keep the video and post it on that platform tomorrow
    LIMIT = ("quotaexceeded", "uploadlimitexceeded", "ratelimitexceeded", "rate limit", "limit reached",
             "application request limit", "(#4)", "(#32)", "(#9)", "too many")
    later = [k for k, v in res.items() if str(v).startswith("fail") and any(x in str(v).lower() for x in LIMIT)]
    if later:
        api("/api/requeue", {"job": jid, "index": idx, "platforms": ",".join(later)})
        for k in later: res[k] = "skip: aaj ki limit khatam, kal subah upload hoga"
    if all(str(v).startswith("skip") for v in res.values()):
        return   # no platform connected yet: stay quiet (status already shown with the preview)
    auth = [k for k, v in res.items() if str(v).startswith("fail") and any(x in str(v).lower() for x in ("invalid_grant", "unauthorized", "401", "token"))]
    if (job.get("job") or {}).get("auto") and not auth:
        return   # autopilot: silent unless a connection broke (user rule 2026-11-16)
    if auth:
        tg("sendMessage", {"text": "⚠️ " + ", ".join({"yt": "YouTube", "ig": "Instagram", "fb": "Facebook"}[k] for k in auth)
                           + " connection toot gaya, upload ruk gaya hai. Hark ko bolo, dobara jod dega."}); return
    names = {"yt": "YouTube", "ig": "Instagram", "fb": "Facebook"}
    lines = [f"{'⚠️' if 'claim:' in str(v) else '✅' if str(v).startswith('http') else ('⏭' if str(v).startswith('skip') else '❌')} {names[k]}: {v}" for k, v in res.items()]
    tg("sendMessage", {"text": f"📤 {meta['title']}\n" + "\n".join(lines) + "\n\n🧹 Ye video 24 ghante baad storage se delete ho jayega.",
                       "disable_web_page_preview": "true"})


if __name__ == "__main__":
    main()
