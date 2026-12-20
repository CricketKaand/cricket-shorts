"""Daily self-check, 22:00 IST (owner 4 Dec 2026): the pipeline runs on GitHub Actions alone, no Hark tasks needed.

  python -m autopilot.selfcheck            (workflow autopilot-selfcheck.yml)

1. YouTube refresh token works and belongs to Cricket Kaand (else Telegram: token dead -> re-auth needed).
2. Today's uploads (IST, by upload time, same count the caps use): target 5 Shorts + 1 long.
   Short of target -> dispatches autopilot-facts / autopilot-long (live) once each, caps still apply there.
3. Every autopilot cron workflow is enabled (re-enables a disabled one) and ran in the last 26 h.
4. Fact bank / long topic pool runway (Telegram when < 7 days of fresh facts left).
Writes GitHub outputs need_shorts / need_long. Telegram only when something is wrong.
"""
import datetime as dt
import json, os, sys, urllib.request
from . import config as C
from .util import log, gh_out, summary

TARGET_SHORTS, TARGET_LONG = 5, 1          # owner 20 Dec 2026: more Shorts, 1 long
import datetime as _dt
if _dt.datetime.utcnow().date().isoformat() <= "2026-12-18":
    TARGET_SHORTS = 2                      # fact cap till 18 Dec (owner 4 Dec 2026: no repeats)
CRON_WF = ["autopilot-morning.yml", "autopilot-facts.yml", "autopilot-long.yml", "autopilot-nomiss.yml",
           "autopilot-guard.yml", "autopilot-match.yml", "omni-prerender.yml", "autopilot-selfcheck.yml",
           "keepalive.yml", "autopilot-live.yml", "autopilot-retry.yml", "autopilot-factfinder.yml"]
DAILY = {"autopilot-morning.yml", "autopilot-facts.yml", "autopilot-long.yml", "autopilot-nomiss.yml",
         "autopilot-guard.yml"}


def gh(path, method="GET", body=None):
    tok = os.environ.get("GH_TOKEN") or os.environ.get("GITHUB_TOKEN")
    repo = os.environ.get("GITHUB_REPOSITORY", "CricketKaand/cricket-shorts")
    req = urllib.request.Request(f"https://api.github.com/repos/{repo}/{path}", method=method,
                                 data=json.dumps(body).encode() if body is not None else None,
                                 headers={"Authorization": f"Bearer {tok}", "Accept": "application/vnd.github+json"})
    with urllib.request.urlopen(req, timeout=30) as r:
        raw = r.read()
        return json.loads(raw) if raw else {}


def main():
    from . import publish as P, tg, factspec as F, longform as L
    probs = []
    today = C.now_ist().date().isoformat()

    # 1. token
    ch = None
    try:
        ch = P.open_channel()
        log("YT token OK, channel", ch.ch["id"])
    except Exception as e:
        probs.append(f"YouTube token/channel FAIL: {type(e).__name__}: {str(e)[:160]} -> naya refresh token chahiye (secret YT_REFRESH_TOKEN)")

    # 2. uploads today
    s_today, l_today = P.kind_count_today(False), P.kind_count_today(True)
    on_channel = None
    if ch:
        try:
            on_channel = len(ch.uploads_today(ch.recent(30)))
        except Exception as e:
            log("channel uploads read failed", type(e).__name__)
    msg = f"uploads today: {s_today} Shorts, {l_today} long (channel says {on_channel}); target {TARGET_SHORTS}+{TARGET_LONG}"
    log(msg); summary("- " + msg)
    need_s = max(0, TARGET_SHORTS - s_today); need_l = max(0, TARGET_LONG - l_today)
    killed = P.kill_switch()
    if killed:
        log("kill switch on: no top-up dispatch"); need_s = need_l = 0
    if not ch:
        need_s = need_l = 0
    gh_out("need_shorts", str(need_s)); gh_out("need_long", str(need_l))
    done_slots = {u.get("slot") for u in P.log_uploads() if u.get("uploaded_at", "")[:10] == today and u.get("video_id")}
    gh_out("long_slot", "am" if "long-am" not in done_slots else "pm")
    if C.now_ist().hour < 21:              # manual/early run: day not over, no upload alarm
        log("before 21:00 IST: upload shortfall not alarmed"); need_s = need_l = 0
    if need_s or need_l:
        probs.append(f"aaj sirf {s_today} Shorts + {l_today} long gaye -> top-up chalu (facts x{min(need_s, 1)}, long x{min(need_l, 1)})")

    # 3. workflows enabled + recent runs
    try:
        wfs = {os.path.basename(w["path"]): w for w in gh("actions/workflows?per_page=100")["workflows"]}
        for name in CRON_WF:
            w = wfs.get(name)
            if not w:
                continue
            if w["state"] != "active":
                try:
                    gh(f"actions/workflows/{w['id']}/enable", "PUT")
                    probs.append(f"workflow {name} {w['state']} tha -> enable kar diya")
                except Exception as e:
                    probs.append(f"workflow {name} {w['state']}, enable fail {type(e).__name__}")
            if name in DAILY:
                runs = gh(f"actions/workflows/{w['id']}/runs?per_page=5&event=schedule").get("workflow_runs", [])
                last = max((r["created_at"] for r in runs), default="")
                if not last or dt.datetime.fromisoformat(last.replace("Z", "+00:00")) < dt.datetime.now(dt.timezone.utc) - dt.timedelta(hours=26):
                    probs.append(f"{name}: 26 ghante se koi scheduled run nahi (last {last or 'never'})")
                bad = [r for r in runs[:2] if r.get("conclusion") == "failure"]
                if bad:
                    probs.append(f"{name}: last run failed {bad[0]['html_url']}")
    except Exception as e:
        log("workflow check failed", type(e).__name__, e)

    # 4. content runway
    lu = F.last_used(); unused = [f["id"] for f in F.facts() if f["id"] not in lu]
    runway = len(unused) / TARGET_SHORTS
    log(f"fact bank: {len(F.facts())} facts, {len(unused)} never used (~{runway:.1f} days fresh), then LRU rotation; "
        f"long topics: {len(L.topics())}")
    if runway < 7:
        tg.alert(f"facts-runway-{C.now_ist().strftime('%Y-%W')}",
                 f"fact bank: sirf {len(unused)} naye facts bache (~{runway:.0f} din). Uske baad purane facts rotation me (LRU) dobara aayenge. data/facts.json me naye facts add karo.")

    if probs:
        for p_ in probs:
            log("PROBLEM:", p_)
        tg.alert(f"selfcheck-{today}-{C.now_ist().hour}", "self-check:\n- " + "\n- ".join(probs), once=True)
        summary("**self-check problems:**\n" + "\n".join("- " + p for p in probs))
    else:
        summary("self-check: all OK")
    if ch is None:
        sys.exit(1)


if __name__ == "__main__":
    main()
