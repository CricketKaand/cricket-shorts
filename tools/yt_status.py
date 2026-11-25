"""Print status of given video ids on the Cricket Kaand channel (uploadStatus, privacy, rejection/failure reason). Usage: python tools/yt_status.py ID [ID...]"""
import sys, json
sys.path.insert(0, "tools")
from yt_upload import token, api, CHANNEL
tok = token()
ch = api(tok, "channels?part=id,snippet&mine=true")["items"]
assert len(ch) == 1 and ch[0]["id"] == CHANNEL, "wrong channel"
r = api(tok, "videos?part=status,snippet,contentDetails&id=" + ",".join(sys.argv[1:]))
found = {v["id"]: v for v in r.get("items", [])}
for i in sys.argv[1:]:
    v = found.get(i)
    if not v: print(i, "NOT FOUND (deleted or removed)"); continue
    print(i, v["snippet"]["title"], "|", json.dumps(v["status"]))
