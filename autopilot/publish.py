"""Safety gates + upload (public now, or private with publishAt) + thumbnail + logs + Telegram.

Gates before every upload (any failure = no upload):
  1. kill switch: config/autoupload == "off"  or  env AUTOUPLOAD == "off" (repo variable)
  2. dry-run (AP_DRY_RUN=1)
  3. token channel == Cricket Kaand (yt.Channel.open, never CrikYug)
  4. daily cap: uploads made today (IST, by upload time) on the channel AND in our log < MAX_UPLOADS_PER_DAY - reserve
  5. spec has >= 2 source URLs, title <= 60 chars, duration 20-45 s
"""
import datetime as dt
import json, os, urllib.error
from . import config as C
from . import tg
from .util import log, jload, jsave, summary
from .yt import Channel, GateError, SkipGate, _req


def dry():
    return os.environ.get("AP_DRY_RUN") == "1"


def kill_switch():
    try:
        f = open(C.KILL_SWITCH_FILE).read().strip().lower()
    except FileNotFoundError:
        f = "on"
    return f == "off" or os.environ.get("AUTOUPLOAD", "").strip().lower() == "off"


def log_uploads():
    return jload(C.UPLOADS_LOG, [])


def uploads_today_count(ch=None):
    """Max of (channel uploads with upload time today IST) and (our log entries today)."""
    today = C.now_ist().date().isoformat()
    ours = sum(1 for u in log_uploads() if u.get("uploaded_at", "")[:10] == today and u.get("video_id"))
    theirs = 0
    if ch is not None:
        try:
            theirs = len(ch.uploads_today(ch.recent(30)))
        except Exception as e:
            log("recent uploads read failed", type(e).__name__)
    return max(ours, theirs)


def open_channel():
    return Channel.open()


def is_long(slot):
    return str(slot).startswith("long")


def kind_count_today(long):
    today = C.now_ist().date().isoformat()
    return sum(1 for u in log_uploads() if u.get("uploaded_at", "")[:10] == today and u.get("video_id")
               and is_long(u.get("slot", "")) == long)


def check_content(spec, built, slot=""):
    """Content gates only (no network): sources, title, duration. Raises GateError. Used before upload and in dry-runs."""
    if len([s for s in spec.get("sources", []) if s and s.startswith("http")]) < C.MIN_SOURCES:
        raise GateError("fewer than 2 source URLs")
    long = is_long(slot)
    if len(built["meta"]["title"]) > (C.LONG_TITLE_MAX if long else C.TITLE_MAX):
        raise GateError("title too long")
    lo, hi = (C.LONG_MIN_S, C.LONG_MAX_S) if long else (C.TARGET_MIN_S - 0.5, C.TARGET_MAX_S + 2)
    if not (lo <= built["duration"] <= hi):
        raise GateError(f"duration {built['duration']} s out of range {lo:.0f}-{hi:.0f} s")


def check_gates(spec, built, reserve=0, ch=None, slot="", kind_cap=True):
    if kill_switch():
        raise SkipGate("autoupload is OFF (config/autoupload or repo variable AUTOUPLOAD)")
    check_content(spec, built, slot)
    long = is_long(slot)
    if dry():
        raise SkipGate("dry-run")
    # per-kind caps (owner 27 Nov: 4 Shorts incl. recaps + 2 long = 6/day, YouTube quota)
    k = kind_count_today(long)
    cap = C.MAX_LONG_PER_DAY if long else C.MAX_SHORTS_PER_DAY
    if kind_cap and k + 1 > cap - (0 if long else reserve):     # kind_cap=False: breaking news (squad), total cap only
        raise SkipGate(f"{'long' if long else 'shorts'} cap: {k} today, cap {cap}, reserve {reserve}")
    ch = ch or open_channel()
    n = uploads_today_count(ch)
    if n + 1 > C.MAX_UPLOADS_PER_DAY:
        raise SkipGate(f"daily cap: {n} uploads today, cap {C.MAX_UPLOADS_PER_DAY}")
    return ch


def _insert(ch, mp4, meta, publish_at=None):
    status = {"privacyStatus": "public", "selfDeclaredMadeForKids": False, "containsSyntheticMedia": False,
              "embeddable": True, "license": "youtube"}
    if publish_at:
        status["privacyStatus"] = "private"
        status["publishAt"] = publish_at.astimezone(dt.timezone.utc).strftime("%Y-%m-%dT%H:%M:%S.000Z")
    body = {"snippet": {"title": meta["title"][:100], "description": meta["description"][:4900], "tags": meta.get("tags", []),
                        "categoryId": C.CATEGORY_ID, "defaultLanguage": C.LANG, "defaultAudioLanguage": C.LANG},
            "status": status}
    size = os.path.getsize(mp4)
    _, hd, _ = _req("https://www.googleapis.com/upload/youtube/v3/videos?uploadType=resumable&part=snippet,status",
                    json.dumps(body).encode(),
                    {"Authorization": f"Bearer {ch.tok}", "Content-Type": "application/json; charset=UTF-8",
                     "X-Upload-Content-Type": "video/mp4", "X-Upload-Content-Length": str(size)}, "POST")
    loc = hd.get("Location") or hd.get("location")
    with open(mp4, "rb") as f:
        _, _, out = _req(loc, f.read(), {"Content-Type": "video/mp4"}, "PUT", timeout=900)
    return json.loads(out)


def set_thumb(ch, video_id, png):
    """Thumbnail as JPEG (<2 MB). Returns (ok, reason)."""
    from PIL import Image
    jpg = png.rsplit(".", 1)[0] + ".jpg"
    Image.open(png).convert("RGB").save(jpg, quality=90)
    try:
        with open(jpg, "rb") as f:
            _req(f"https://www.googleapis.com/upload/youtube/v3/thumbnails/set?videoId={video_id}&uploadType=media",
                 f.read(), {"Authorization": f"Bearer {ch.tok}", "Content-Type": "image/jpeg"}, "POST")
        return True, "ok"
    except urllib.error.HTTPError as e:
        try:
            msg = json.loads(e.read()).get("error", {}).get("message", "")
        except Exception:
            msg = ""
        return False, f"HTTP {e.code} {msg}"[:200]


def upload(spec, built, slot, publish_at=None, reserve=0, ch=None, kind_cap=True):
    """Upload one built Short. slot: facts|morning|recap|nomiss|squad-*. Returns video id or raises GateError."""
    ch = check_gates(spec, built, reserve, ch, slot, kind_cap=kind_cap)
    meta = built["meta"]
    try:
        res = _insert(ch, built["mp4"], meta, publish_at)
    except urllib.error.HTTPError as e:
        msg = e.read()[:300].decode("utf-8", "replace")
        raise RuntimeError(f"upload HTTP {e.code}: {msg}")
    vid = res["id"]
    got_pa = res.get("status", {}).get("publishAt")
    thumb_ok, why = set_thumb(ch, vid, built["thumb"])
    entry = {"video_id": vid, "id": spec["id"], "slot": slot, "title": meta["title"],
             "uploaded_at": C.now_ist().isoformat(timespec="minutes"),
             "publish_at": got_pa or (publish_at.isoformat() if publish_at else None),
             "privacy": res.get("status", {}).get("privacyStatus"), "thumb": "ok" if thumb_ok else why,
             "duration": built["duration"], "voice": built.get("voice"), "style": built.get("style"), "photo_fx": built.get("photo_fx"),
             "photos": built.get("photos"), "sources": spec.get("sources")}
    lg = log_uploads(); lg.append(entry); jsave(C.UPLOADS_LOG, lg[-500:])
    if spec.get("fact_id") or spec.get("kind") == "fact":
        used = jload(C.USED, {}); used[spec.get("fact_id", spec["id"])] = {"video_id": vid, "date": entry["uploaded_at"][:10], "slot": slot}
        jsave(C.USED, used)
    summary(f"Uploaded **{meta['title']}** https://youtube.com/shorts/{vid} (publishAt {entry['publish_at']}, thumb {entry['thumb']})")
    if publish_at and not got_pa:
        tg.alert(f"publishat-missing-{vid}", f"publishAt scheduling not accepted for {vid}; video is private. Morning slot switches to direct 10:00 upload.")
        entry["schedule_failed"] = True
    else:   # owner 27 Nov: one Telegram line per upload (scheduled ones too)
        tg.uploaded(meta["title"], vid, long=is_long(slot),
                    when=publish_at.astimezone(C.IST).strftime("%d %b %H:%M IST") if publish_at else None)
    if not thumb_ok:
        tg.alert("thumb-" + why[:40], f"thumbnail not set ({why}). Video is fine; custom thumbnails may need phone verification on the channel.")
    log("uploaded", vid, entry["publish_at"], "thumb", entry["thumb"])
    return vid, entry
