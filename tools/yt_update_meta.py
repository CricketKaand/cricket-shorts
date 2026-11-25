"""Improve SEO metadata of existing Cricket Kaand videos (channel-verified).
Usage: python tools/yt_update_meta.py meta/updates.json
JSON: [{"id": "...", "title": "(optional new title)", "add_tags": [...], "description": "(optional full new description)"}]
Keeps existing fields not given; sets categoryId 17 and defaultLanguage hi."""
import sys, json, urllib.error
sys.path.insert(0, "tools")
from yt_upload import token, api, req, CHANNEL

tok = token()
ch = api(tok, "channels?part=id&mine=true")["items"]
assert len(ch) == 1 and ch[0]["id"] == CHANNEL, "wrong channel"
for u in json.load(open(sys.argv[1])):
    v = api(tok, f"videos?part=snippet&id={u['id']}")["items"]
    if not v: print(u["id"], "NOT FOUND"); continue
    sn = v[0]["snippet"]
    assert sn["channelId"] == CHANNEL, "video not on Cricket Kaand"
    tags = list(dict.fromkeys(sn.get("tags", []) + u.get("add_tags", [])))
    while len(",".join(tags)) > 480: tags.pop()
    body = {"id": u["id"], "snippet": {"title": u.get("title", sn["title"])[:100], "categoryId": "17",
            "description": u.get("description", sn.get("description", "")), "tags": tags,
            "defaultLanguage": "hi", "defaultAudioLanguage": sn.get("defaultAudioLanguage", "hi")}}
    try:
        req("https://www.googleapis.com/youtube/v3/videos?part=snippet", json.dumps(body).encode(),
            {"Authorization": f"Bearer {tok}", "Content-Type": "application/json"}, "PUT")
        print(u["id"], "UPDATED", body["snippet"]["title"], len(tags), "tags")
    except urllib.error.HTTPError as e:
        print(u["id"], "FAILED", e.code, e.read()[:300].decode(errors="ignore"))
