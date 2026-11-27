"""Photo source chain for one spec (new layer over photos.py, which stays unchanged).

Source modes (state/runtime.json "photos_source" wins, then env AP_PHOTOS_SOURCE, then
PHOTOS_SOURCE below):
  "bcci"         : bcci.tv official match gallery -> player's own verified post -> Commons
  "player_posts" : player's own verified post -> Commons
  "commons"      : Wikimedia Commons free licences only (forced by the copyright guard)

Description credits: BCCI -> "Photo: BCCI"; Commons -> author/licence line (CC BY needs it);
player posts -> no credit line (owner decision 26 Nov 2026).
"""
import os
from . import config as C
from . import photos as P
from .util import log, jload

PHOTOS_SOURCE = os.environ.get("AP_PHOTOS_SOURCE") or C.PHOTOS_SOURCE      # none (default) | bcci | player_posts | commons
CHAINS = {"bcci": ["bcci", "player_posts", "commons"], "player_posts": ["player_posts", "commons"], "commons": ["commons"], "none": []}


def mode():
    rt = jload(C.RUNTIME, {})
    if PHOTOS_SOURCE == "none":           # owner 27 Nov: stat-graphics only; guard can never turn photos back on
        return "none"
    m = rt.get("photos_source") or PHOTOS_SOURCE
    return m if m in CHAINS else "commons"


def gather(spec, n=None):
    """Resolve photos for a spec into downloaded dicts (with path). Max C.MAX_PHOTOS."""
    n = min(n or C.MAX_PHOTOS, C.MAX_PHOTOS)
    out = []
    chain = CHAINS[mode()]
    players = spec.get("players", [])
    for src in chain:
        if len(out) >= n:
            break
        try:
            if src == "bcci" and spec.get("match"):
                mm = spec["match"]
                got = P.bcci_match_photos(mm["team1"], mm["team2"], mm["desc"], mm["year"], n=n - len(out))
                log("photos bcci:", len(got)); out += got
            elif src == "player_posts" and players:
                from . import player_posts
                got = player_posts.photos_for(players, n=min(2, n - len(out)))
                log("photos player_posts:", len(got)); out += got
            elif src == "commons":
                for t in spec.get("commons", []):              # exact Commons file titles from facts.json
                    if len(out) >= n:
                        break
                    p = P.fetch(t)
                    if p:
                        p["source"] = "commons"; out.append(p)
                for name in players:
                    if len(out) >= n:
                        break
                    if any(p.get("player") == name for p in out):
                        continue
                    p = P.search(name)
                    if p:
                        p["source"] = "commons"; p["player"] = name; out.append(p)
                log("photos commons total now:", len(out))
        except Exception as e:
            log("photo source failed:", src, type(e).__name__, str(e)[:100])
    return out[:n]


def credit_line(photo_list):
    lines = []
    if any(p.get("source") == "bcci" for p in photo_list):
        lines.append("Photo: BCCI")
    for p in photo_list:
        if p.get("source") == "commons" or (p.get("source") is None and "commons" in str(p.get("page", ""))):
            lines.append(P.credit(p))
    return "\n".join(lines)


def install_credit_override():
    """make.metadata() calls photos.credit_line; point it at ours (no file edits)."""
    P.credit_line = credit_line
