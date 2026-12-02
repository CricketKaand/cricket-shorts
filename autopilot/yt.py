"""YouTube Data API for the Cricket Kaand channel ONLY.

Every write goes through `Channel.open()` which refuses to continue unless the
OAuth token belongs to CHANNEL_ID. Env: YT_CLIENT_ID, YT_CLIENT_SECRET, YT_REFRESH_TOKEN.
"""
import datetime as dt
import json, os, urllib.error, urllib.parse, urllib.request
from . import config as C
from .util import log


class GateError(RuntimeError):
    """A safety gate refused the upload (wrong channel, bad duration/title/sources...). The job fails + Telegram alert."""


class SkipGate(GateError):
    """Expected, not a failure: kill switch, dry-run, daily caps. Logged, job stays green."""


def _req(url, data=None, headers=None, method=None, timeout=180):
    r = urllib.request.Request(url, data=data, headers=headers or {}, method=method)
    with urllib.request.urlopen(r, timeout=timeout) as resp:
        return resp.status, dict(resp.headers), resp.read()


def access_token():
    body = urllib.parse.urlencode({
        "client_id": os.environ["YT_CLIENT_ID"], "client_secret": os.environ["YT_CLIENT_SECRET"],
        "refresh_token": os.environ["YT_REFRESH_TOKEN"], "grant_type": "refresh_token"}).encode()
    return json.loads(_req("https://oauth2.googleapis.com/token", body)[2])["access_token"]


class Channel:
    def __init__(self, tok, ch):
        self.tok, self.ch = tok, ch
        self.uploads_pl = ch["contentDetails"]["relatedPlaylists"]["uploads"]

    @classmethod
    def open(cls):
        tok = access_token()
        items = cls._api_static(tok, "channels?part=id,snippet,contentDetails,status&mine=true").get("items", [])
        if len(items) != 1 or items[0]["id"] != C.CHANNEL_ID:
            raise GateError(f"token channel {[i['id'] for i in items]} != Cricket Kaand {C.CHANNEL_ID}")
        if C.CHANNEL_NAME_MUST_CONTAIN not in items[0]["snippet"]["title"].lower():
            raise GateError(f"channel title {items[0]['snippet']['title']!r} does not look like Cricket Kaand")
        log("channel ok:", items[0]["snippet"]["title"])
        return cls(tok, items[0])

    @staticmethod
    def _api_static(tok, path):
        return json.loads(_req("https://www.googleapis.com/youtube/v3/" + path,
                               headers={"Authorization": f"Bearer {tok}"})[2])

    def api(self, path):
        return self._api_static(self.tok, path)

    def recent(self, n=50):
        """Latest uploads: [{id, title, published (IST datetime)}]."""
        out, page = [], ""
        while len(out) < n:
            r = self.api(f"playlistItems?part=snippet&maxResults=50&playlistId={self.uploads_pl}" + (f"&pageToken={page}" if page else ""))
            for it in r.get("items", []):
                s = it["snippet"]
                out.append({"id": s["resourceId"]["videoId"], "title": s["title"],
                            "published": dt.datetime.fromisoformat(s["publishedAt"].replace("Z", "+00:00")).astimezone(C.IST)})
            page = r.get("nextPageToken")
            if not page:
                break
        return out[:n]

    def uploads_today(self, recent=None):
        today = C.now_ist().date()
        return [v for v in (recent or self.recent(25)) if v["published"].date() == today]

    def upload(self, mp4, meta):
        """meta: title, description, tags[]. Returns video id."""
        body = {"snippet": {"title": meta["title"][:100], "description": meta["description"][:4900],
                            "tags": meta.get("tags", []), "categoryId": C.CATEGORY_ID,
                            "defaultLanguage": C.LANG, "defaultAudioLanguage": C.LANG},
                "status": {"privacyStatus": meta.get("privacy", "public"), "selfDeclaredMadeForKids": False,
                           "containsSyntheticMedia": False}}
        size = os.path.getsize(mp4)
        _, hd, _ = _req("https://www.googleapis.com/upload/youtube/v3/videos?uploadType=resumable&part=snippet,status",
                        json.dumps(body).encode(),
                        {"Authorization": f"Bearer {self.tok}", "Content-Type": "application/json; charset=UTF-8",
                         "X-Upload-Content-Type": "video/mp4", "X-Upload-Content-Length": str(size)}, "POST")
        loc = hd.get("Location") or hd.get("location")
        with open(mp4, "rb") as f:
            _, _, out = _req(loc, f.read(), {"Content-Type": "video/mp4"}, "PUT", timeout=900)
        return json.loads(out)["id"]

    def set_thumbnail(self, video_id, png):
        """Returns (ok, reason). Fails without custom-thumbnail rights (unverified channel / scope)."""
        try:
            with open(png, "rb") as f:
                _req(f"https://www.googleapis.com/upload/youtube/v3/thumbnails/set?videoId={video_id}&uploadType=media",
                     f.read(), {"Authorization": f"Bearer {self.tok}", "Content-Type": "image/png"}, "POST")
            return True, "ok"
        except urllib.error.HTTPError as e:
            try:
                msg = json.loads(e.read()).get("error", {}).get("message", "")
            except Exception:
                msg = ""
            return False, f"HTTP {e.code} {msg}"[:200]
