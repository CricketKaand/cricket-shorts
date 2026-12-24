"""Cricket Kaand autopilot entry point.

  python -m autopilot.run plan <mode>     stdlib-only pre-check; writes step output need=0/1
  python -m autopilot.run morning         fill the 7-day 10:00 IST scheduled queue (08:00 IST cron)
  python -m autopilot.run morning-direct  only if publishAt failed earlier: upload today's slot at 10:00
  python -m autopilot.run facts           17:00 IST classic-record Short (+ catch-up recap first)
  python -m autopilot.run match           recap a finished match / Test stumps (match-window crons)
  python -m autopilot.run nomiss          20:00 IST: if nothing went public today, upload a fact
  python -m autopilot.run live            match preview / innings-break Short (autopilot/live.py)
  python -m autopilot.run guard           daily copyright guard
  python -m autopilot.run selftest        checks everything except uploading
  python -m autopilot.run fixtures        refresh data/fixtures.json
Add --dry-run (or env AP_DRY_RUN=1) to render without uploading, Telegram or state changes.
"""
import datetime as dt
import json, os, sys, traceback
from . import config as C
from .util import log, jload, jsave, gh_out, summary

PLAN = "/tmp/ap_plan.json"


def dry():
    return os.environ.get("AP_DRY_RUN") == "1"


# ------------------------------------------------------------------ helpers
def fixtures_fresh(max_h=12):
    from . import match as M
    d = jload(C.FIXTURES, {})
    try:
        age = C.now_ist() - dt.datetime.fromisoformat(d["updated"])
        if age < dt.timedelta(hours=max_h):
            return
    except Exception:
        pass
    M.refresh_fixtures()


def _patch_render():
    """Runtime guard (render.py itself stays unchanged): pop-in animations can ask for a
    0 px font on their first frame; clamp every fitted font to >= 12 px."""
    from . import render
    if getattr(render.Renderer.fit, "_ap_safe", False):
        return
    orig = render.Renderer.fit
    def fit(self, role, txt, size, maxw=render.MAXW):
        return orig(self, role, txt, max(12, int(size)), max(40, int(maxw)))
    fit._ap_safe = True
    render.Renderer.fit = fit


def build(spec):
    from . import make, photo_sources
    _patch_render()
    photo_sources.install_credit_override()
    if not spec.get("photos"):
        spec["photos"] = photo_sources.gather(spec)
    fit_duration(spec)
    built = make.build(spec)
    log("built", built["mp4"], built["duration"], "s |", built["meta"]["title"])
    summary(f"- built `{spec['id']}` {built['duration']} s, style {built['style'].get('theme')}/{built['style'].get('caption')}, "
            f"fx {built['photo_fx']}, photos {len(built['photos'])}: **{built['meta']['title']}**")
    return built


def fit_duration(spec, ideal=39.0):
    """Quick TTS pass to aim for the 38-42 s sweet spot: slower voice + longer pauses for short
    scripts (make.build already speeds up scripts that run long)."""
    from . import audio
    try:
        sp = spec.get("voice_speed", C.VOICE_SPEED)
        wavs = audio.tts([sc["say"] for sc in spec["scenes"]], os.path.join(C.OUT, spec["id"], "tts_probe"), speed=sp)
        t = audio.build_timeline(wavs)["total"]
        n = len(spec["scenes"])
        if t < ideal - 3:
            extra = min(0.5, (ideal - t) / max(1, n - 1) * 0.5)           # half the gap from pauses
            spec["gaps"] = [round(C.LINE_GAP + extra, 2)] * (n - 1) + [C.LINE_GAP]
            t2 = t + extra * (n - 1)
            if t2 < ideal - 2:                                             # rest from a calmer voice
                spec["voice_speed"] = round(max(C.VOICE_SPEED * 0.97, sp * t2 / (ideal - 1)), 3)   # keep edge-tts energetic
        log("duration probe", round(t, 1), "s -> speed", spec.get("voice_speed", sp), "gaps", spec.get("gaps"))
    except Exception as e:
        log("duration probe skipped", type(e).__name__, e)


def public_today(ch):
    """Videos that are public with publish time today (IST)."""
    today = C.now_ist().date()
    rec = ch.recent(15)
    ids = ",".join(v["id"] for v in rec)
    if not ids:
        return []
    r = ch.api(f"videos?part=status,snippet&id={ids}")
    out = []
    for it in r.get("items", []):
        if it["status"].get("privacyStatus") != "public":
            continue
        pub = dt.datetime.fromisoformat(it["snippet"]["publishedAt"].replace("Z", "+00:00")).astimezone(C.IST).date()
        if pub == today:
            out.append(it["id"])
    return out


def do_recap(found, ch=None):
    from . import match as M, publish as P
    spec, m, kind, day = found
    built = build(spec)
    if dry():
        log("dry-run recap built:", built["meta"]["title"]); return None
    vid, _ = P.upload(spec, built, "recap", ch=ch)
    M.mark_done(m, kind, day, vid)
    return vid


def catch_up_recap(ch=None):
    """Any finished India match not yet recapped (cheap check) -> recap now."""
    from . import match as M
    try:
        found = M.find_recap()
    except Exception as e:
        log("catch-up check failed", type(e).__name__, e); return None
    if found:
        log("catch-up recap needed:", found[0]["id"])
        try:
            return do_recap(found, ch)
        except Exception as e:
            from . import tg
            tg.alert(f"recap-fail-{found[0]['id']}", f"recap {found[0]['id']} failed: {type(e).__name__}: {str(e)[:200]}", once=True)
            log(traceback.format_exc())
    return None


def match_reserve():
    """Shorts kept free for match content today: limited-overs = innings break + result (2), Test = stumps/result (1)."""
    from . import match as M
    now = dt.datetime.now(dt.timezone.utc); today = C.now_ist().date()
    try:
        for m in M.fixtures():
            st = dt.datetime.fromtimestamp(m["start"] / 1000, dt.timezone.utc)
            en = dt.datetime.fromtimestamp(max(m["end"], m["start"]) / 1000, dt.timezone.utc)
            if st.astimezone(C.IST).date() == today or st <= now <= en + dt.timedelta(hours=6):
                return 1 if m["format"] == "TEST" else 2
    except Exception as e:
        log("match_reserve check failed", type(e).__name__)
    return 0


def match_today():
    """India match starting today (IST) or in progress: a recap may need one Short slot."""
    from . import match as M
    now = dt.datetime.now(dt.timezone.utc); today = C.now_ist().date()
    try:
        for m in M.fixtures():
            st = dt.datetime.fromtimestamp(m["start"] / 1000, dt.timezone.utc)
            en = dt.datetime.fromtimestamp(max(m["end"], m["start"]) / 1000, dt.timezone.utc)
            if st.astimezone(C.IST).date() == today or st <= now <= en + dt.timedelta(hours=6):
                return True
    except Exception as e:
        log("match_today check failed", type(e).__name__)
    return False


def slot_name():
    """facts13 / facts17 / facts21 from the IST hour the run started."""
    h = C.now_ist().hour
    return "facts" + str(min((13, 15, 17, 21), key=lambda x: abs(x - h)))


def ranked_facts():
    """Unused facts first; when the bank is exhausted, least recently used (factspec.rotation_exclude)."""
    from . import factspec as F
    news = F.news_text(); squad = F.current_squad()
    ranked = F.rank(C.now_ist().date(), F.used_ids(), news, squad)
    if ranked:
        return ranked
    from . import tg
    if getattr(C, "NO_REUSE", False):          # owner 4 Dec 2026: no repeats; skip the slot instead
        tg.alert("facts-out-" + C.now_ist().strftime("%Y-%m-%d"), "facts.json ke naye facts khatam: fact Short skip (repeat nahi karte). Naye facts add karo.")
        return []
    tg.alert("facts-reuse-" + C.now_ist().strftime("%Y-%m"), "facts.json ke saare facts use ho gaye: ab purane facts rotation me dobara (naye facts add karo).")
    return F.rank(C.now_ist().date(), F.rotation_exclude(), news, squad)


def fact_upload(slot):
    from . import factspec as F, publish as P
    today = C.now_ist().date().isoformat()
    if not dry() and today <= getattr(C, "FACT_CAP_UNTIL", ""):   # stretch the fact bank (owner 4 Dec 2026)
        from .util import jload
        n = sum(1 for v in jload(C.USED, {}).values() if v.get("date") == today)
        if n >= C.FACT_DAILY_CAP:
            log(f"fact cap: {n} fact Shorts today >= {C.FACT_DAILY_CAP} (until {C.FACT_CAP_UNTIL}), skip"); return None
    ch = None if dry() else P.open_channel()
    ranked = ranked_facts()
    if not ranked:
        from . import tg
        tg.alert("facts-empty", "facts.json me unused fact nahi bacha. Naye facts add karo.")
        return None
    from .yt import GateError
    errors = []
    for f, ann in ranked[:3]:                  # content gate failed -> next ranked fact (max 3 per run)
        spec = F.to_spec(f, anniversary=ann)
        built = build(spec)
        try:
            P.check_content(spec, built, "facts")
            break
        except GateError as e:
            log("GATE (next fact):", f["id"], e); errors.append(f"{f['id']}: {e}")
            summary(f"- gate `{f['id']}`: {e} -> next fact")
    else:
        raise GateError("facts: every fact tried failed the gate: " + "; ".join(errors))
    if dry():
        log("dry-run fact built:", built["meta"]["title"]); return None
    if slot == "facts":
        slot = slot_name()
    vid, _ = P.upload(spec, built, slot, ch=ch, reserve=match_reserve())
    return vid


def _slot_dt(h, m):
    n = C.now_ist()
    return dt.datetime(n.year, n.month, n.day, h, m, tzinfo=C.IST)


def mode_long():
    """Long 16:9 countdown video. AP_LONG_SLOT=am|pm (default from the hour). publishAt = 08:30 / 19:30 IST
    when that is still >= 20 min ahead after rendering, else public right away."""
    from . import longform as L, publish as P, tg
    from .yt import GateError
    slot = os.environ.get("AP_LONG_SLOT") or ("am" if C.now_ist().hour < 13 else "pm")
    today = C.now_ist().date().isoformat()
    if not dry() and any(u.get("slot") == "long-" + slot and u.get("video_id") and u.get("uploaded_at", "")[:10] == today
                         for u in P.log_uploads()):
        from .yt import SkipGate
        raise SkipGate(f"long-{slot} already uploaded today")
    tried, errors = [], []
    for attempt in range(3):                   # content gate failed -> rotate to the next topic (max 3 per run)
        topic = L.pick_topic(exclude=tried)
        if not topic:
            break
        tried.append(topic["id"])
        spec = L.build_spec(topic)
        log("long topic", topic["id"], "items", len(spec["facts"]))
        built = L.build(spec)
        summary(f"- long `{spec['id']}` {built['duration']} s, voice {built['voice']}: **{built['meta']['title']}**")
        try:
            P.check_content(spec, built, "long-" + slot)
            break
        except GateError as e:
            log("GATE (rotating topic):", topic["id"], e); errors.append(f"{topic['id']}: {e}")
            summary(f"- gate `{topic['id']}`: {e} -> next topic")
            if not dry():
                L.mark_used(topic["id"], None)   # push it to the back of the rotation
            built = None
    else:
        built = None
    if not tried:
        tg.alert("long-no-topic", "long video: koi topic nahi (facts.json / long_topics.json)"); return None
    if built is None:
        raise GateError("long: every topic tried failed the gate: " + "; ".join(errors))
    if dry():
        log("dry-run long built:", built["meta"]["title"], built["duration"]); return None
    pa = os.environ.get("AP_PUBLISH_AT")
    pa = dt.datetime.fromisoformat(pa) if pa else _slot_dt(8, 30) if slot == "am" else _slot_dt(19, 30)
    if pa < C.now_ist() + dt.timedelta(minutes=20):
        pa = None
    vid, entry = P.upload(spec, built, "long-" + slot, publish_at=pa)
    L.mark_used(topic["id"], vid, spec)
    return vid


# ------------------------------------------------------------------ modes
def mode_plan(mode):
    from . import match as M, publish as P
    need, why = "0", ""
    try:
        if mode in ("match", "nomiss"):
            fixtures_fresh(12 if mode == "nomiss" else 24)
            found = M.find_recap()
            if found:
                json.dump({"recap": found[0], "match": found[1], "kind": found[2], "day": found[3]}, open(PLAN, "w"), ensure_ascii=False)
                need, why = "1", f"recap {found[0]['id']}"
            elif mode == "nomiss":
                if P.kill_switch() and not dry():
                    why = "autoupload off"
                else:
                    ch = P.open_channel()
                    pt = public_today(ch)
                    need, why = ("0", f"already public today: {pt}") if pt else ("1", "nothing public today")
            else:
                why = "no recap needed"
        elif mode in ("morning-direct",):
            from . import morning
            q = morning.load()
            today = C.now_ist().date().isoformat()
            need = "1" if q["mode"] == "direct" and not q["slots"].get(today, {}).get("video_id") else "0"
            why = f"queue mode {q['mode']}"
        else:
            if P.kill_switch() and not dry():
                why = "autoupload off"
            else:
                need, why = "1", mode
    except Exception as e:
        need, why = "0", f"plan error {type(e).__name__}: {e}"
        log(traceback.format_exc())
    log("plan", mode, "need", need, why)
    gh_out("need", need)
    summary(f"plan `{mode}`: need={need} ({why})")


def _plan_recap():
    p = jload(PLAN, None)
    if p and p.get("recap"):
        return p["recap"], p["match"], p["kind"], p["day"]
    return None


def mode_match():
    from . import match as M
    found = _plan_recap() or M.find_recap()
    if not found:
        log("nothing to recap"); return
    do_recap(found)


def mode_facts():
    fixtures_fresh(12)
    catch_up_recap()
    fact_upload("facts")


def mode_nomiss():
    from . import publish as P
    found = _plan_recap()
    if found:
        do_recap(found)
    if dry():
        fact_upload("nomiss"); return
    ch = P.open_channel()
    if public_today(ch):
        log("something already public today"); return
    fact_upload("nomiss")


def mode_morning(direct=False):
    from . import factspec as F, match as M, morning, publish as P
    fixtures_fresh(12)
    if not direct:
        catch_up_recap()
    ch = None if dry() else P.open_channel()
    n_today = 0 if dry() else P.kind_count_today(False)     # Shorts made today (long videos have their own cap)
    news = F.news_text(); squad = F.current_squad()
    def up(spec, built, pa):
        return P.upload(spec, built, "morning", publish_at=pa, ch=ch,
                        reserve=morning.RESERVE_FACTS if pa else 0)
    done = morning.fill(build, up, dry=dry(), direct_only=direct, news=news, squad=squad,
                        n_today=n_today, match_soon=False)   # recap replaces a fact Short (facts slots reserve on match days)
    log("morning done:", done)


def mode_guard():
    from . import guard
    probs = guard.check()
    guard.act(probs, dry=dry())


def mode_selftest():
    """Everything except uploading. Exit 1 on hard failures."""
    from . import factspec as F, hindi, match as M, names, gen_cron
    bad = []
    ok = lambda name, cond, info="": (log("SELFTEST", "OK " if cond else "FAIL", name, info), None if cond else bad.append(name))
    ok("hindi numbers", hindi.speak("278 गेंद, 1983") == "दो सौ अठहत्तर गेंद, उन्नीस सौ तिरासी")
    ok("names", names.person("Jasprit Bumrah") == "जसप्रीत बुमराह" and names.person("Zzz Qwerty") != "")
    fs = F.facts()
    ids = [f["id"] for f in fs]
    ok("facts count >= 30", len(fs) >= 30, len(fs))
    ok("facts unique ids", len(ids) == len(set(ids)))
    for f in fs:
        probs = []
        if len(f.get("sources", [])) < 2: probs.append("sources")
        if len(f.get("title", "")) > C.TITLE_MAX: probs.append("title>60")
        if not 5 <= len(f.get("scenes", [])) <= 8: probs.append("scenes")
        if f["scenes"][0].get("type") != "hook": probs.append("hook first")
        if any(not s.get("say") for s in f["scenes"]): probs.append("say")
        if probs:
            ok(f"fact {f['id']}", False, probs)
    try:
        d = M.refresh_fixtures()
        ok("fixtures", len(d.get("matches", [])) > 0, len(d.get("matches", [])))
        past = [m for m in M.fixtures() if m.get("state") == "Complete" or m["start"] < (dt.datetime.now(dt.timezone.utc) - dt.timedelta(days=6)).timestamp() * 1000]
        if past:
            m = past[-1]; card = M.scorecard(m["id"]); kind, _ = M.detect(m, card, {})
            ok("scorecard parse", bool(card["innings"]) and kind == "result", f"{m['id']} {kind}")
            ok("second source", M.confirm(m, card, "result") is not None, m["id"])
            spec = M.recap_spec(m, card, "result", None, "https://example.org")
            ok("recap spec", len(spec["scenes"]) >= 5 and len(spec["title"]) <= 70, spec["title"])
    except Exception as e:
        ok("match module", False, f"{type(e).__name__}: {e}")
    ok("cron lines", len(gen_cron.cron_lines(M.fixtures(), dt.datetime.now(dt.timezone.utc) + dt.timedelta(days=60))) > 0)
    ok("news feeds", len(F.news_text()) > 200)
    if os.environ.get("YT_REFRESH_TOKEN"):
        try:
            from . import publish as P
            ch = P.open_channel()
            ok("channel gate", ch.ch["id"] == C.CHANNEL_ID)
            ok("uploads today read", True, P.uploads_today_count(ch))
            ok("public today read", True, public_today(ch))
        except Exception as e:
            ok("channel gate", False, f"{type(e).__name__}: {e}")
    ok("telegram token present", bool(os.environ.get("TG_BOT_TOKEN")) or not os.environ.get("GITHUB_ACTIONS"))
    summary(f"selftest: {'all OK' if not bad else 'FAILED: ' + ', '.join(bad)}")
    if bad:
        sys.exit(1)


def main(argv):
    if "--dry-run" in argv:
        os.environ["AP_DRY_RUN"] = "1"; argv = [a for a in argv if a != "--dry-run"]
    if not argv:
        print(__doc__); return
    mode = argv[0]
    if mode != "plan":
        from . import voice_switch
        voice_switch.apply(mode)               # LONG_TTS / SHORTS_TTS = omnivoice -> narrator voice, else no-op
    log("mode", mode, "dry-run" if dry() else "LIVE", C.now_ist().isoformat(timespec="minutes"))
    try:
        if mode == "plan":
            return mode_plan(argv[1])
        fn = {"morning": mode_morning, "morning-direct": lambda: mode_morning(direct=True), "facts": mode_facts,
              "match": mode_match, "nomiss": mode_nomiss, "long": mode_long,
              "squad": lambda: __import__("autopilot.squad", fromlist=["x"]).run(),
              "live": lambda: __import__("autopilot.live", fromlist=["x"]).run(), "guard": mode_guard, "selftest": mode_selftest,
              "fixtures": lambda: __import__("autopilot.match", fromlist=["x"]).refresh_fixtures()}[mode]
        fn()
    except SystemExit:
        raise
    except Exception as e:
        from .yt import GateError, SkipGate
        if isinstance(e, SkipGate):            # kill switch / dry-run / caps: expected, job stays green
            log("SKIP:", e); summary(f"skipped upload: {e}")
            return
        if isinstance(e, GateError):           # content/channel gate: nothing went out -> red job + Telegram
            log("GATE:", e); summary(f"**gate stopped upload: {e}**")
            if not dry():
                from . import tg
                tg.alert(f"{mode}-gate-{C.now_ist().date()}", f"{mode}: upload rok di gayi (gate): {str(e)[:300]}")
            sys.exit(1)
        log(traceback.format_exc())
        if not dry():
            from . import tg
            tg.alert(f"{mode}-{type(e).__name__}-{C.now_ist().date()}", f"{mode} run failed: {type(e).__name__}: {str(e)[:300]}")
        sys.exit(1)


if __name__ == "__main__":
    main(sys.argv[1:])
