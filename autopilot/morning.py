"""Morning slot: rolling 7-day queue of classic-record Shorts, pre-uploaded as PRIVATE with
status.publishAt = 10:00 IST of each day (owner decision 26 Nov 2026, queue starts 27 Nov 2026).

State: data/morning_queue.json
  {"mode": "scheduled" | "direct", "slots": {"YYYY-MM-DD": {video_id, fact_id, topic, title, publish_at, uploaded_at}}}
Each run fills the nearest empty days first, at most MAX_PER_RUN, and leaves room in the
5/day cap for the 17:00 facts slot and (on match days) one recap. Steady state = 1 upload/day.
If YouTube does not accept publishAt, mode flips to "direct": the 10:00 IST run then uploads
that day's video publicly at 10:00 instead.
"""
import datetime as dt
import os
from . import config as C
from . import factspec as F
from . import tg
from .util import log, jload, jsave, summary

QUEUE = F.MORNING_Q
DAYS = 7
SLOT_H, SLOT_M = 10, 0
MAX_PER_RUN = 3
RESERVE_FACTS = 3          # 13:00 / 17:00 / 21:00 IST fact Shorts (owner 27 Nov)
LEAD_MIN = 20              # a slot closer than this is uploaded public right away


def load():
    q = jload(QUEUE, {})
    q.setdefault("mode", "scheduled"); q.setdefault("slots", {})
    return q


def slot_time(d):
    return dt.datetime(d.year, d.month, d.day, SLOT_H, SLOT_M, tzinfo=C.IST)


def missing_dates(q, now=None):
    """The next 7 publish days (today included while 10:00 IST is still ahead) without a video."""
    now = now or C.now_ist()
    days = [(now + dt.timedelta(days=i)).date() for i in range(DAYS + 1)]
    future = [d for d in days if slot_time(d) >= now - dt.timedelta(minutes=5)][:DAYS]
    return [d for d in future if not q["slots"].get(d.isoformat(), {}).get("video_id")]


def budget(n_today, match_soon):
    reserve = RESERVE_FACTS + (1 if match_soon else 0)
    return max(0, min(MAX_PER_RUN, C.MAX_SHORTS_PER_DAY - reserve - n_today))


def fill(build_fn, upload_fn, dry=False, direct_only=False, news=None, squad=None, n_today=0, match_soon=False):
    """build_fn(spec) -> built ; upload_fn(spec, built, publish_at) -> (video_id, entry)."""
    q = load(); now = C.now_ist()
    todo = missing_dates(q, now)
    if q["mode"] == "direct" or direct_only:
        todo = [d for d in todo if d == now.date()] if direct_only else []
        if q["mode"] == "direct" and not direct_only:
            log("morning: direct mode, the 10:00 run uploads today's slot"); return []
    if not todo:
        log("morning: queue full", sorted(k for k in q["slots"] if k >= now.date().isoformat())); return []
    b = 1 if dry else budget(n_today, match_soon)
    if os.environ.get("AP_MORNING_MAX", "").isdigit():
        b = min(b, int(os.environ["AP_MORNING_MAX"]))
    log(f"morning: {len(todo)} empty days {[d.isoformat() for d in todo]}, budget {b}")
    exclude = set(F.rotation_exclude())      # unused first; bank exhausted -> least recently used
    done = []
    for d in todo[:b]:
        ranked = F.rank(d, exclude, news, squad)
        if not ranked:
            tg.alert("morning-no-facts", "morning queue: facts.json has no unused facts left. Add more facts.")
            break
        f, ann = ranked[0]
        spec = F.to_spec(f, anniversary=ann)
        built = build_fn(spec)
        pa = slot_time(d)
        if q["mode"] == "direct" or pa < now + dt.timedelta(minutes=LEAD_MIN):
            pa = None
        if dry:
            log("morning dry-run built", d, f["id"], built["meta"]["title"]); done.append((d, f["id"], None)); break
        vid, entry = upload_fn(spec, built, pa)
        q = load()
        q["slots"][d.isoformat()] = {"video_id": vid, "fact_id": f["id"], "topic": f.get("topic", f["id"]),
                                     "title": built["meta"]["title"], "publish_at": entry.get("publish_at"),
                                     "uploaded_at": entry["uploaded_at"], "anniversary": ann}
        if pa and entry.get("schedule_failed"):
            q["mode"] = "direct"
        cutoff = (now - dt.timedelta(days=60)).date().isoformat()
        q["slots"] = {k: v for k, v in sorted(q["slots"].items()) if k >= cutoff}
        jsave(QUEUE, q)
        exclude.add(f["id"])
        if pa:
            tg.send(f"🗓 {d.strftime('%d %b')} 10:00 IST: {built['meta']['title']}")
        summary(f"- morning {d}: {built['meta']['title']} → {vid}")
        done.append((d, f["id"], vid))
        if q["mode"] == "direct":
            break
    return done
