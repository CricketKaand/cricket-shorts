"""Auto-retry (owner 20 Dec 2026: "koi kaam kisi wajah se ruk jata hai to wo baad me karne ke liye schedule kar lo").

Runs every 2 hours (autopilot-retry.yml). For each autopilot workflow: if its newest run today (IST) failed or was
cancelled/timed out, and nothing succeeded after it, it is dispatched again (live, not dry-run). At most
MAX_RETRY retries per workflow per IST day; after the last one fails a single Telegram alert goes out.
Caps, kill switch and the 2-source rule still apply inside every retried run.
State: autopilot/state/retry.json {date: {workflow: n}}
"""
import datetime as dt
import os
from . import config as C
from .util import log, jload, jsave, summary
from .selfcheck import gh

STATE = os.path.join(C.STATE_DIR, "retry.json")
MAX_RETRY = 2
BAD = {"failure", "timed_out", "startup_failure", "cancelled"}
# workflow file -> dispatch inputs for a LIVE re-run
WF = {
    "autopilot-facts.yml": {"dry_run": "false"},
    "autopilot-morning.yml": {"dry_run": "false"},
    "autopilot-long.yml": {"dry_run": "false", "slot": "am"},
    "autopilot-nomiss.yml": {"dry_run": "false"},
    "autopilot-match.yml": {"dry_run": "false"},
    "autopilot-live.yml": {"dry_run": "false"},
    "autopilot-factfinder.yml": {},
    "autopilot-cutouts.yml": {},
}


def main():
    from . import tg
    today = C.now_ist().date().isoformat()
    st = jload(STATE, {})
    st = {today: st.get(today, {})}                       # keep only today
    done = st[today]
    start_utc = dt.datetime.fromisoformat(today + "T00:00:00+05:30").astimezone(dt.timezone.utc)
    acted = []
    for wf, inputs in WF.items():
        try:
            runs = gh(f"actions/workflows/{wf}/runs?per_page=10&created=>={start_utc.strftime('%Y-%m-%dT%H:%M:%SZ')}")
        except Exception as e:
            log("runs read failed", wf, type(e).__name__); continue
        runs = [r for r in runs.get("workflow_runs", []) if r.get("status") == "completed"]
        if not runs:
            continue
        last = runs[0]                                      # newest first
        if last.get("conclusion") not in BAD:
            continue
        n = done.get(wf, 0)
        if n >= MAX_RETRY:
            tg.alert(f"retry-gaveup-{wf}-{today}", f"{wf}: {MAX_RETRY} baar retry ke baad bhi fail: {last.get('html_url')}", once=True)
            continue
        ins = dict(inputs)
        try:
            gh(f"actions/workflows/{wf}/dispatches", "POST", {"ref": "main", "inputs": ins})
            done[wf] = n + 1
            acted.append(f"{wf} retry {n + 1}/{MAX_RETRY} (failed run {last.get('html_url')})")
            log("retry dispatched:", wf, n + 1)
        except Exception as e:
            log("dispatch failed", wf, type(e).__name__, e)
    jsave(STATE, st)
    summary("retry: " + ("; ".join(acted) if acted else "nothing failed"))


if __name__ == "__main__":
    main()
