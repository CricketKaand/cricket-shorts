"""Telegram: one short message per upload + alerts on failures. Nothing else.
Env: TG_BOT_TOKEN, TG_CHAT_ID. Missing token -> silently skipped (local runs)."""
import json, os, urllib.parse, urllib.request
from . import config as C
from .util import log, jload, jsave

def send(text):
    tok = os.environ.get("TG_BOT_TOKEN")
    chat = os.environ.get("TG_CHAT_ID") or C.TG_CHAT_DEFAULT
    if not tok:
        log("telegram skipped (no token):", text[:120]); return False
    if os.environ.get("AP_DRY_RUN") == "1":
        log("telegram suppressed in dry-run:", text[:120]); return False
    body = urllib.parse.urlencode({"chat_id": chat, "text": text[:3900], "disable_web_page_preview": "false"}).encode()
    try:
        with urllib.request.urlopen(f"https://api.telegram.org/bot{tok}/sendMessage", body, timeout=20) as r:
            return json.loads(r.read()).get("ok", False)
    except Exception as e:
        log("telegram failed:", type(e).__name__); return False

def uploaded(title, video_id, long=False, when=None):
    url = f"https://youtu.be/{video_id}" if long else f"https://youtube.com/shorts/{video_id}"
    return send(f"✅ {'LONG ' if long else ''}{title} {url}" + (f" (publish {when})" if when else ""))

def alert(key, text, once=True):
    """Failure alert. With once=True the same key alerts only once (state/alerts.json)."""
    seen = jload(C.ALERTS, {})
    if once and key in seen:
        log("alert already sent:", key); return False
    ok = send("⚠️ Cricket Kaand autopilot: " + text)
    if ok and once:
        seen[key] = C.now_ist().isoformat(timespec="minutes"); jsave(C.ALERTS, seen)
    return ok
