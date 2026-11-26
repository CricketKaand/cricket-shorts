"""Copyright guard (daily). Checks every video the autopilot uploaded (state/uploads.json +
data/morning_queue.json) through videos.list:
  - uploadStatus rejected/failed (reason copyright, claim, trademark, legal, termsOfUse ...)
  - contentDetails.regionRestriction.blocked (often a Content ID claim)
  - video missing (removed) more than 2 h after upload
On any problem: config/autoupload -> "off", state/runtime.json photos_source -> "commons",
one Telegram alert per problem. Nothing else is changed; existing videos are never edited.
"""
import datetime as dt
import json
from . import config as C
from . import tg
from .util import log, jload, jsave, summary
from .yt import Channel

BAD_REASONS = {"copyright", "claim", "trademark", "legal", "termsOfUse", "inappropriate"}


def our_ids():
    ids = {}
    for u in jload(C.UPLOADS_LOG, []):
        if u.get("video_id"):
            ids[u["video_id"]] = u.get("uploaded_at", "")
    from .factspec import MORNING_Q
    for d, s in jload(MORNING_Q, {}).get("slots", {}).items():
        if s.get("video_id"):
            ids.setdefault(s["video_id"], s.get("uploaded_at", ""))
    return ids


def check(ch=None):
    ids = our_ids()
    if not ids:
        log("guard: no autopilot uploads yet"); return []
    ch = ch or Channel.open()
    found, problems = {}, []
    keys = list(ids)
    for i in range(0, len(keys), 50):
        r = ch.api("videos?part=status,contentDetails,snippet&id=" + ",".join(keys[i:i + 50]))
        for it in r.get("items", []):
            found[it["id"]] = it
    now = C.now_ist()
    for vid, up in ids.items():
        it = found.get(vid)
        if not it:
            try:
                age = now - dt.datetime.fromisoformat(up)
            except Exception:
                age = dt.timedelta(days=1)
            if age > dt.timedelta(hours=2):
                problems.append((vid, "video missing / removed"))
            continue
        st = it.get("status", {})
        if st.get("uploadStatus") in ("rejected", "failed"):
            reason = st.get("rejectionReason") or st.get("failureReason") or "?"
            if reason in BAD_REASONS or st.get("uploadStatus") == "rejected":
                problems.append((vid, f"upload {st.get('uploadStatus')}: {reason}"))
        rr = it.get("contentDetails", {}).get("regionRestriction", {})
        if rr.get("blocked"):
            problems.append((vid, f"region blocked in {len(rr['blocked'])} countries (likely claim)"))
    summary(f"guard: checked {len(ids)} videos, problems: {len(problems)}")
    return problems


def act(problems, dry=False):
    if not problems:
        return False
    for vid, why in problems:
        log("GUARD PROBLEM", vid, why)
    if dry:
        log("guard dry-run: would switch autoupload off + commons"); return True
    with open(C.KILL_SWITCH_FILE, "w") as f:
        f.write("off\n")
    rt = jload(C.RUNTIME, {}); rt.update({"photos_source": "commons", "guard_tripped": C.now_ist().isoformat(timespec="minutes"),
                                          "guard_reasons": [f"{v}: {w}" for v, w in problems]})
    jsave(C.RUNTIME, rt)
    for vid, why in problems:
        tg.alert(f"guard-{vid}-{why[:20]}", f"copyright guard: {why} — https://youtube.com/shorts/{vid}\n"
                 "Auto-upload OFF kar diya, photos ab sirf Wikimedia Commons. Check karke config/autoupload ko 'on' karo.")
    return True
