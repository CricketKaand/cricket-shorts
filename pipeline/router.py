"""Pick the template that fits a moment, with rotation so the channel never looks mass-produced.
Rules: template must list the moment type; never the same template 3 times in a row;
recently used templates get lower weight; heavy templates (text-behind) at most 1 in 4."""
import random
from .templates import T

HEAVY = {"pro_v2"}


def pick(moment, history, rnd=None, force=None):
    rnd = rnd or random.Random()
    if force and force in T:
        return force
    typ = moment.get("type", "shot")
    window = moment["end"] - moment["start"]
    cands = [k for k, v in T.items() if typ in v["types"]] or [k for k, v in T.items() if "shot" in v["types"]]
    if moment.get("equation") is None:
        cands = [k for k in cands if not T[k]["equation"]] or cands
    w = {}
    recent = history[-6:]
    for k in cands:
        lo, hi = T[k]["len"]
        score = 1.0
        if window < lo * 0.6:
            score *= 0.3                      # not enough footage for this structure
        score /= (1 + 2 * recent.count(k))    # rotate
        if len(history) >= 2 and history[-1] == k and history[-2] == k:
            score = 0.0                       # never 3 in a row
        if k in HEAVY and any(h in HEAVY for h in history[-3:]):
            score *= 0.1
        w[k] = score
    if sum(w.values()) == 0:
        return rnd.choice(cands)
    keys = list(w)
    return rnd.choices(keys, weights=[w[k] for k in keys])[0]
