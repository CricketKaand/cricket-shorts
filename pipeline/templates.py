"""Template library. Each template is pure config; engine.py turns it into a video.

Keys:
  types       moment types this template fits (router uses it)
  len         (min, max) seconds of the final short
  hook        open on the payoff for ~1.3s with a hook line
  rewind      0.5s reverse + RGB split after the hook
  freeze      seconds of freeze-frame (zoom punch + shake) at impact, 0 = off
  slow        (factor, out_seconds) slow-motion right after impact, None = off
  smooth      optical-flow interpolation for slow-mo (nicer, slower)
  behind      big text behind the player during slow-mo (rembg, slowest)
  glitch      RGB split flicker at impact
  grade       teal_orange | punchy | bw_to_color | cold
  question    persistent top question card text (or None)
  equation    show live "x balls / y runs" bar (needs moment['equation'])
  endcard     stats | cta | loop
  captions    word-by-word yellow pill captions from the transcript
  bigtext     True = big impact word (from BIG by moment type)
  heartbeat   heartbeat SFX under the build-up

Every template also gets the channel's original layer (engine.py, v2 2026-11-15): a designed intro card with a
context hook, Hinglish analysis panels ("KYA HUA" / "KYUN KHAAS") written from the official title, a stats card
and a branded outro. Broadcast footage is cut into shots of <= MAX_RUN seconds with alternating reframes
(wide / slow push-in / sideways drift) and plain-speed footage is capped at FOOTAGE_MAX, total <= MAX_TOTAL.
No voiceover of any kind.
"""

CARD = {"intro": 1.0, "stats": 2.0, "outro": 1.0}   # seconds (clean look, user rule 2026-11-16)
# CLEAN (user, 2026-11-16: "hook k chakkr me video kharab mat kar do", "har bar motion graphics bharna jaruri
# nahi"): footage is the hero. No hook replay, rewind, glitch, flashes, big shouty words, text-behind-player or
# persistent question bar. Intro card ~1s only when there is real context, small fact panels only when a real
# fact exists (score, figures, milestone, match result words from the official title), stats card only with >= 2
# real facts, plain 1s end card. Reframes: straight crop + one gentle push-in (no drifts, no tilts).
CLEAN = True
# MOTION (user approved demo 2026-11-17 "Weldone" + "videos ko thoda bada bana liya karo taki sab achha se dikhe"):
# pipeline/motion.py renders every template as a 30-45 s footage-first short (full build-up + shot + reaction +
# broadcast replays, cut on the broadcast's own shot changes, eased 9:16 crop pan per shot) with broadcast-style
# motion graphics that appear only where a real fact fits. Template fx (hook/slow-mo/freeze) are ignored there.
# The CLEAN renderer below stays as the automatic fallback if the motion render fails.
MOTION = True
MAX_TOTAL = 45.0       # whole short (motion: 30-45 s, motion.LEN)
MAX_RUN = 8.5          # legacy clean renderer only
FOOTAGE_MAX = 14.0     # legacy clean renderer only

BIG = {
    "six": ["SIX!", "MAXIMUM!", "BOOM!", "GONE!"],
    "four": ["FOUR!", "CRACKED!", "SHOT!"],
    "wicket": ["OUT!", "BOWLED!", "TIMBER!", "GONE!"],
    "catch": ["CAUGHT!", "WHAT A CATCH", "SAFE HANDS"],
    "milestone": ["100!", "FIFTY!", "HISTORY!"],
    "finish": ["WON IT!", "FINISHED!", "CLUTCH!"],
    "funny": ["BRUH 💀", "KYA HUA?!", "LOL"],
    "shot": ["WHAT A SHOT", "CLASS!", "MAGIC!"],
}

HOOKS = {   # plain, honest labels (no clickbait)
    "six": ["SIX", "BADA SHOT"], "four": ["CHAUKA", "SHANDAAR SHOT"], "wicket": ["WICKET"], "catch": ["CATCH"],
    "milestone": ["SHANDAAR PARI"], "finish": ["MATCH KA AAKHRI PAL"], "funny": ["MAZEDAAR PAL"], "shot": ["SHANDAAR SHOT"],
}

T = {
    "pro_v2": dict(types=["six", "milestone", "shot"], len=(24, 35), hook=True, rewind=True, freeze=0.5,
                   slow=(0.3, 2.5), smooth=True, behind=True, glitch=False, grade="teal_orange",
                   question=None, equation=False, endcard="stats", captions=True, bigtext=True, heartbeat=False),
    "wait_for_it": dict(types=["six", "four", "shot"], len=(12, 20), hook=False, rewind=False, freeze=0.0,
                        slow=(0.4, 1.6), smooth=True, behind=False, glitch=False, grade="punchy",
                        question="WAIT FOR IT...", equation=False, endcard="loop", captions=True, bigtext=True,
                        heartbeat=False),
    "velocity": dict(types=["six", "four", "shot", "wicket"], len=(10, 18), hook=True, rewind=False, freeze=0.3,
                     slow=(0.35, 1.2), smooth=False, behind=False, glitch=True, grade="punchy",
                     question=None, equation=False, endcard="loop", captions=False, bigtext=True, heartbeat=False),
    "stump_freeze": dict(types=["wicket"], len=(10, 16), hook=False, rewind=False, freeze=0.6,
                         slow=(0.3, 1.8), smooth=True, behind=False, glitch=True, grade="cold",
                         question=None, equation=False, endcard="loop", captions=True, bigtext=True, heartbeat=False),
    "rate_this": dict(types=["catch", "shot", "six"], len=(10, 20), hook=False, rewind=False, freeze=0.0,
                      slow=(0.5, 2.0), smooth=True, behind=False, glitch=False, grade="teal_orange",
                      question="RATE THIS 1-10 👇", equation=False, endcard="cta", captions=True, bigtext=False,
                      heartbeat=False),
    "stat_reveal": dict(types=["milestone"], len=(20, 35), hook=True, rewind=False, freeze=0.4,
                        slow=(0.4, 1.5), smooth=True, behind=False, glitch=False, grade="teal_orange",
                        question=None, equation=False, endcard="stats", captions=True, bigtext=True,
                        heartbeat=False),
    "last_over": dict(types=["finish"], len=(24, 35), hook=True, rewind=False, freeze=0.4,
                      slow=(0.4, 1.5), smooth=False, behind=False, glitch=False, grade="cold",
                      question=None, equation=True, endcard="cta", captions=True, bigtext=True, heartbeat=True),
    "meme_cut": dict(types=["funny"], len=(8, 15), hook=False, rewind=False, freeze=0.8,
                     slow=None, smooth=False, behind=False, glitch=True, grade="punchy",
                     question=None, equation=False, endcard="loop", captions=True, bigtext=True, heartbeat=False),
    "cinematic": dict(types=["six", "milestone", "shot", "catch", "finish"], len=(18, 35), hook=False, rewind=False,
                      freeze=0.0, slow=(0.4, 1.5), smooth=True, behind=False, glitch=False, grade="teal_orange",
                      question=None, equation=False, endcard="cta", captions=True, bigtext=True, heartbeat=False),
    "then_now": dict(types=["milestone", "shot"], len=(15, 25), hook=False, rewind=False, freeze=0.3,
                     slow=(0.4, 1.2), smooth=False, behind=False, glitch=False, grade="bw_to_color",
                     question=None, equation=False, endcard="cta", captions=True, bigtext=True, heartbeat=False),
}
