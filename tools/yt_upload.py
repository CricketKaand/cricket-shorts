"""Upload one Short from the repo to the Cricket Kaand channel ONLY.
Usage: python tools/yt_upload.py queue/<name>.mp4 queue/<name>.json
Meta JSON: {title, description, tags[], privacy}. Env: YT_CLIENT_ID, YT_CLIENT_SECRET, YT_REFRESH_TOKEN.
Safety: aborts unless channels.list(mine) == Cricket Kaand id; aborts if >=5 uploads already today (IST)."""
import json, os, sys, datetime, urllib.request, urllib.parse

CHANNEL = "UCyRNiP_aQwCi_6WPwYZ4Ouw"   # Cricket Kaand. Never CrikYug.
DAILY_CAP = 5
IST = datetime.timezone(datetime.timedelta(hours=5, minutes=30))

def req(url, data=None, headers=None, method=None):
    r = urllib.request.Request(url, data=data, headers=headers or {}, method=method)
    with urllib.request.urlopen(r, timeout=120) as resp:
        return resp.status, dict(resp.headers), resp.read()

def token():
    body = urllib.parse.urlencode({"client_id": os.environ["YT_CLIENT_ID"], "client_secret": os.environ["YT_CLIENT_SECRET"],
                                   "refresh_token": os.environ["YT_REFRESH_TOKEN"], "grant_type": "refresh_token"}).encode()
    return json.loads(req("https://oauth2.googleapis.com/token", body)[2])["access_token"]

def api(tok, path):
    return json.loads(req("https://www.googleapis.com/youtube/v3/" + path, headers={"Authorization": f"Bearer {tok}"})[2])

def main(mp4, meta_path):
    meta = json.load(open(meta_path)); tok = token()
    ch = api(tok, "channels?part=id,snippet,contentDetails&mine=true")["items"]
    if len(ch) != 1 or ch[0]["id"] != CHANNEL:
        sys.exit(f"ABORT: token channel is {[c['id'] for c in ch]}, expected {CHANNEL}")
    print("channel ok:", ch[0]["snippet"]["title"])
    uploads = ch[0]["contentDetails"]["relatedPlaylists"]["uploads"]
    items = api(tok, f"playlistItems?part=snippet&maxResults=20&playlistId={uploads}").get("items", [])
    today = datetime.datetime.now(IST).date(); n = 0
    for it in items:
        pub = datetime.datetime.fromisoformat(it["snippet"]["publishedAt"].replace("Z", "+00:00")).astimezone(IST).date()
        print("recent:", pub, it["snippet"]["title"])
        n += pub == today
    if n >= DAILY_CAP: sys.exit(f"ABORT: already {n} uploads today (cap {DAILY_CAP})")
    body = {"snippet": {"title": meta["title"][:100], "description": meta["description"], "tags": meta.get("tags", []),
                        "categoryId": "17", "defaultLanguage": "hi", "defaultAudioLanguage": "hi"},
            "status": {"privacyStatus": meta.get("privacy", "public"), "selfDeclaredMadeForKids": False,
                       "containsSyntheticMedia": False}}
    size = os.path.getsize(mp4)
    _, hd, _ = req("https://www.googleapis.com/upload/youtube/v3/videos?uploadType=resumable&part=snippet,status",
                   json.dumps(body).encode(), {"Authorization": f"Bearer {tok}", "Content-Type": "application/json; charset=UTF-8",
                                               "X-Upload-Content-Type": "video/mp4", "X-Upload-Content-Length": str(size)}, "POST")
    loc = hd.get("Location") or hd.get("location")
    _, _, out = req(loc, open(mp4, "rb").read(), {"Content-Type": "video/mp4"}, "PUT")
    vid = json.loads(out)["id"]
    print(f"VIDEO_ID={vid}\nURL=https://youtube.com/shorts/{vid}")
    with open(os.environ.get("GITHUB_STEP_SUMMARY", "/dev/null"), "a") as f:
        f.write(f"Uploaded: https://youtube.com/shorts/{vid}\n")

if __name__ == "__main__":
    main(sys.argv[1], sys.argv[2])
