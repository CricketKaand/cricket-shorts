"""Daily performance snapshot for Cricket Kaand ONLY. Prints one JSON line prefixed DAILY_JSON=.
Covers: channel stats, last 7 days of uploads (views/likes/comments/status/duration/tags count),
today's (IST) upload count, and YouTube Analytics (CTR-ish metrics) if the token's scope allows.
Usage: python tools/yt_daily.py"""
import sys, json, datetime, urllib.error
sys.path.insert(0, "tools")
from yt_upload import token, api, req, CHANNEL, IST

tok = token()
ch = api(tok, "channels?part=id,snippet,statistics,contentDetails,status&mine=true")["items"]
assert len(ch) == 1 and ch[0]["id"] == CHANNEL, f"wrong channel {[c['id'] for c in ch]}"
c = ch[0]
out = {"channel": c["snippet"]["title"], "stats": c["statistics"], "status": c.get("status", {})}
uploads = c["contentDetails"]["relatedPlaylists"]["uploads"]
items = api(tok, f"playlistItems?part=snippet,status&maxResults=25&playlistId={uploads}").get("items", [])
now = datetime.datetime.now(IST); today = now.date(); cutoff = now - datetime.timedelta(days=7)
ids, pub = [], {}
for it in items:
    vid = it["snippet"]["resourceId"]["videoId"]
    p = datetime.datetime.fromisoformat(it["snippet"]["publishedAt"].replace("Z", "+00:00")).astimezone(IST)
    pub[vid] = p
    if p >= cutoff: ids.append(vid)
vids = []
if ids:
    r = api(tok, "videos?part=snippet,statistics,status,contentDetails&id=" + ",".join(ids))
    for v in r.get("items", []):
        s = v["statistics"]
        vids.append({"id": v["id"], "published_ist": pub[v["id"]].isoformat(timespec="minutes"),
                     "title": v["snippet"]["title"], "views": int(s.get("viewCount", 0)),
                     "likes": int(s.get("likeCount", 0)), "comments": int(s.get("commentCount", 0)),
                     "dur": v["contentDetails"]["duration"], "upload": v["status"].get("uploadStatus"),
                     "privacy": v["status"].get("privacyStatus"), "reject": v["status"].get("rejectionReason"),
                     "license": v["contentDetails"].get("licensedContent"),
                     "region": v["contentDetails"].get("regionRestriction"),
                     "ntags": len(v["snippet"].get("tags", [])), "desc_len": len(v["snippet"].get("description", ""))})
    missing = [i for i in ids if i not in {v["id"] for v in vids}]
    out["missing"] = missing
out["videos"] = vids
out["today_ist"] = str(today)
out["uploads_today"] = sum(1 for i in pub.values() if i.date() == today)
# Analytics (may 403 if scope lacks yt-analytics.readonly)
try:
    start = (today - datetime.timedelta(days=7)).isoformat()
    q = (f"reports?ids=channel==MINE&startDate={start}&endDate={today}&metrics=views,estimatedMinutesWatched,"
         "averageViewDuration,averageViewPercentage,subscribersGained,subscribersLost&dimensions=video&sort=-views&maxResults=10")
    _, _, b = req("https://youtubeanalytics.googleapis.com/v2/" + q, headers={"Authorization": f"Bearer {tok}"})
    out["analytics"] = json.loads(b)
except urllib.error.HTTPError as e:
    out["analytics_error"] = f"{e.code} {e.read()[:200].decode(errors='ignore')}"
print("DAILY_JSON=" + json.dumps(out, ensure_ascii=False))
