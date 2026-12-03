"""OmniVoice line cache + parallel plan (owner 4 Dec 2026: narrator voice in real videos, fast).

Every voice line is stored content-addressed:  $OMNI_LINE_CACHE/<key>.wav,
key = sha1(narrator | steps | text)[:20]. Who fills it (first hit wins in voice_switch):
  1. nightly pre-render  (.github/workflows/omni-prerender.yml, 01:00 IST) -> actions/cache "omni-lines-v1-<date>-<run>"
  2. the per-run GitHub matrix (plan job -> up to 15 tts jobs -> artifacts omni-wav-*)
  3. in-job OmniVoice synth of whatever is still missing (hard timeout)
  4. edge-tts hi-IN-MadhurNeural (last resort, Telegram alert)

CLI (stdlib only, runs before the render stack is installed):
  python -m autopilot.omni_lines plan <mode> [<mode> ...] --out DIR [--have CACHE] [--runners 15] [--min-per 2]
      modes: facts | nomiss | morning | long | prerender
      writes DIR/lines.json (all lines) and DIR/chunk<i>.json, GitHub outputs n, chunks (JSON list of indices)
"""
import argparse, datetime as dt, hashlib, json, os, sys
from . import config as C
from .util import log, gh_out, summary


def steps():
    return int(os.environ.get("OMNI_STEPS", "16"))


def narrator_name():
    cfg = json.load(open(os.path.join(C.ROOT, "voice", "narrators.json"), encoding="utf-8"))
    return os.environ.get("NARRATOR") or cfg["default"]


def key(text, narrator=None, n_steps=None):
    s = f"{narrator or narrator_name()}|{n_steps or steps()}|{text}"
    return hashlib.sha1(s.encode("utf-8")).hexdigest()[:20]


def cache_dir():
    return os.environ.get("OMNI_LINE_CACHE", "")


def cached(text, d=None):
    d = d or cache_dir()
    if not d:
        return None
    p = os.path.join(d, key(text) + ".wav")
    return p if os.path.exists(p) and os.path.getsize(p) > 4000 else None


# ------------------------------------------------------------------ which lines will the next runs speak?
def _say(spec):
    return [sc["say"] for sc in spec["scenes"]]


def _news():
    from . import factspec as F
    try:
        return F.news_text(), F.current_squad()
    except Exception as e:
        log("omni plan: news/squad failed", type(e).__name__); return "", set()


def _ranked(day, exclude, news, squad):
    from . import factspec as F
    r = F.rank(day, exclude, news, squad)
    if not r:                                   # bank exhausted: same rule as run.ranked_facts (no alert here)
        r = F.rank(day, F.rotation_exclude(day), news, squad)
    return r


def lines_facts(n=3, news=None, squad=None):
    """facts / nomiss: the top ranked fact + (n-1) gate backups."""
    from . import factspec as F
    if news is None:
        news, squad = _news()
    out = []
    for f, ann in _ranked(C.now_ist().date(), F.used_ids(), news, squad)[:n]:
        out += _say(F.to_spec(f, anniversary=ann))
    return out


def lines_morning(news=None, squad=None, max_days=None):
    from . import factspec as F, morning
    if news is None:
        news, squad = _news()
    q = morning.load()
    todo = missing = morning.missing_dates(q)
    b = max_days or 1              # morning.budget() is <= 1 in steady state (4 Shorts/day - 3 fact slots)
    if os.environ.get("AP_MORNING_MAX", "").isdigit():
        b = min(b, int(os.environ["AP_MORNING_MAX"]))
    exclude, out = set(F.rotation_exclude()), []
    for d in todo[:max(1, b)]:
        r = F.rank(d, exclude, news, squad)
        if not r:
            break
        for f, ann in r[:2]:                    # top pick + runner-up (news can shift the ranking between plan and run)
            out += _say(F.to_spec(f, anniversary=ann))
        exclude.add(r[0][0]["id"])
    log("omni plan morning: days", [d.isoformat() for d in missing[:max(1, b)]])
    return out


def lines_long(n_topics=1):
    from . import longform as L
    out, tried = [], []
    for _ in range(n_topics):
        t = L.pick_topic(exclude=tried)
        if not t:
            break
        tried.append(t["id"])
        out += _say(L.build_spec(t))
    log("omni plan long topics", tried)
    return out


def lines_prerender():
    """Everything the day's scheduled runs are expected to speak: long am + pm topics, the 3 fact slots
    (+1 gate backup) and the next empty morning-queue day."""
    from . import factspec as F
    news, squad = _news()
    out = lines_long(2)
    exclude = set(F.used_ids())
    for f, ann in _ranked(C.now_ist().date(), exclude, news, squad)[:4]:
        out += _say(F.to_spec(f, anniversary=ann))
    out += lines_morning(news, squad, max_days=1)
    return out


def lines_squad():
    from . import squad as S
    fx = os.environ.get("AP_SQUAD_FIXTURE")
    found = S.jload(fx, None) if fx else (S.jload(S.OUT, None) or S.find())
    if found and not fx:
        json.dump(found, open(S.OUT, "w"), ensure_ascii=False)
    return _say(S.build_spec(found)) if found else []


def plan_lines(modes):
    out = []
    if set(modes) & {"facts", "nomiss", "morning", "prerender"}:
        try:                                    # same fixtures the run will see (current-squad ranking bonus)
            from .run import fixtures_fresh
            fixtures_fresh(12)
        except Exception as e:
            log("omni plan: fixtures refresh failed", type(e).__name__)
    for m in modes:
        try:
            out += {"facts": lines_facts, "nomiss": lambda: lines_facts(1), "morning": lines_morning,
                    "long": lines_long, "prerender": lines_prerender, "squad": lines_squad}[m]()
        except Exception as e:
            import traceback
            log("omni plan", m, "failed", type(e).__name__, e); log(traceback.format_exc())
    return list(dict.fromkeys(x for x in out if x and x.strip()))


def chunk(items, runners, min_per):
    if not items:
        return []
    k = max(1, min(runners, (len(items) + min_per - 1) // min_per))
    return [items[i::k] for i in range(k)]      # round-robin: long and short lines spread evenly


def main(argv=None):
    ap = argparse.ArgumentParser()
    ap.add_argument("cmd", choices=["plan"])
    ap.add_argument("modes", nargs="+")
    ap.add_argument("--out", required=True)
    ap.add_argument("--have", default="")
    ap.add_argument("--runners", type=int, default=int(os.environ.get("OMNI_RUNNERS", "15")))
    ap.add_argument("--min-per", type=int, default=int(os.environ.get("OMNI_MIN_PER", "2")))
    a = ap.parse_args(argv)
    os.makedirs(a.out, exist_ok=True)
    lines = plan_lines(a.modes)
    todo = [x for x in lines if not cached(x, a.have)] if a.have else lines
    chunks = chunk(todo, a.runners, a.min_per)
    json.dump(lines, open(os.path.join(a.out, "lines.json"), "w", encoding="utf-8"), ensure_ascii=False)
    for i, c in enumerate(chunks):
        json.dump(c, open(os.path.join(a.out, f"chunk{i}.json"), "w", encoding="utf-8"), ensure_ascii=False)
    log(f"omni plan {a.modes}: {len(lines)} lines, {len(lines) - len(todo)} already cached, "
        f"{len(todo)} to synth on {len(chunks)} runners (steps {steps()}, narrator {narrator_name()})")
    summary(f"- OmniVoice plan {'/'.join(a.modes)}: {len(lines)} lines, {len(lines) - len(todo)} pre-rendered, "
            f"{len(todo)} on {len(chunks)} matrix runners")
    gh_out("n", str(len(chunks)))
    gh_out("chunks", json.dumps(list(range(len(chunks)))))


if __name__ == "__main__":
    sys.exit(main())
