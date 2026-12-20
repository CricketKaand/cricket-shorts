"""Cricket Kaand autopilot: ALL settings in one place.

Nothing here is secret. Secrets come from env (GitHub Actions secrets):
  YT_CLIENT_ID, YT_CLIENT_SECRET, YT_REFRESH_TOKEN, TG_BOT_TOKEN, TG_CHAT_ID
"""
import datetime as dt
import os

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))   # repo root
AP = os.path.join(ROOT, "autopilot")

# ---------------------------------------------------------------- channel gates
CHANNEL_ID = "UCyRNiP_aQwCi_6WPwYZ4Ouw"      # Cricket Kaand. NEVER CrikYug.
CHANNEL_NAME_MUST_CONTAIN = "kaand"           # second guard on the channel title (lowercase match)
MAX_UPLOADS_PER_DAY = 6                       # counted on the channel itself, IST day (quota 10k / ~1,600 per upload)
MAX_SHORTS_PER_DAY = 5                        # owner 20 Dec 2026 "shorts jayda": 5 Shorts + 1 long (was 4 + 2); total 6 = quota
MAX_LONG_PER_DAY = 1                          # owner 20 Dec 2026: long median 45 views vs Shorts 221 -> 1/day (08:30 IST)
# Owner 4 Dec 2026: koi fact repeat NAHI (no rotation). Fact bank 18 Dec tak chale isliye fact Shorts max 2/day tab tak.
NO_REUSE = True
FACT_DAILY_CAP = 2
FACT_CAP_UNTIL = "2026-12-18"                          # long 16:9 videos (08:30 + 19:30 IST)
MIN_SOURCES = 2                               # every upload needs >= 2 source URLs
KILL_SWITCH_FILE = os.path.join(ROOT, "config", "autoupload")   # file content "off" stops all uploads
# A repo variable AUTOUPLOAD=off (Settings > Variables) also stops uploads (passed in as env AUTOUPLOAD).

# ---------------------------------------------------------------- time
IST = dt.timezone(dt.timedelta(hours=5, minutes=30))

def now_ist():
    return dt.datetime.now(IST)

# ---------------------------------------------------------------- files
FACTS = os.path.join(ROOT, "data", "facts.json")
FIXTURES = os.path.join(ROOT, "data", "fixtures.json")
NAMES_HI = os.path.join(ROOT, "data", "names_hi.json")
STATE_DIR = os.path.join(AP, "state")
USED = os.path.join(STATE_DIR, "used.json")              # fact_id -> {video_id, date}
UPLOADS_LOG = os.path.join(STATE_DIR, "uploads.json")    # every upload/dry-run we made
RECAPS = os.path.join(STATE_DIR, "recaps.json")          # cricbuzz match id -> {video_id, date}
ALERTS = os.path.join(STATE_DIR, "alerts.json")          # alert keys already sent (no spam)
STYLE_HISTORY = os.path.join(STATE_DIR, "style_history.json")   # own history; kit/style_history.json is left alone
RUNTIME = os.path.join(STATE_DIR, "runtime.json")     # switches flipped by the copyright guard
LOGO = os.path.join(AP, "assets", "ck_logo.jpg")
FONT_DIR = os.path.join(ROOT, "fonts")
OUT = os.environ.get("AP_OUT", "/tmp/ck_out")             # render scratch
AUDIO_MIX = os.path.join(ROOT, "tools", "audio_mix.py")    # reused read-only (writes /tmp/v3/*)
AUDIO_WORK = "/tmp/v3"                                     # fixed by tools/audio_mix.py

# ---------------------------------------------------------------- video
W, H, FPS = 1080, 1920, 30
TARGET_MIN_S, TARGET_MAX_S = 20.0, 45.0
TTS_ENGINE = "edge"           # owner 27 Nov: natural voice like Short t_56cRKrM8Y; Kokoro only as fallback
EDGE_VOICE = "hi-IN-MadhurNeural"   # Microsoft edge-tts stock Hindi male (no cloning)
EDGE_RATE_PCT = 12            # energetic delivery (+12 %)
EDGE_PITCH = "+2Hz"
VOICE = "hm_omega"            # Kokoro-82M (Apache-2.0) Hindi male, fallback only
VOICE_SPEED = 1.08
VOICE_PITCH = 0.0             # semitones applied after TTS (0 = Kokoro native)
VOICE_REPO = "hexgrad/Kokoro-82M"
LINE_GAP = 0.28               # silence between voice lines
OUTRO = 1.6                   # music tail after last line
RENDER_PROCS = int(os.environ.get("AP_PROCS", "2"))

# ---------------------------------------------------------------- YouTube metadata
CATEGORY_ID = "17"            # Sports
LANG = "hi"
TITLE_MAX = 60
LONG_TITLE_MAX = 70
LONG_W, LONG_H = 1920, 1080
LONG_MIN_S, LONG_MAX_S = 180.0, 600.0   # gate (3-10 min); build aims for >= LONG_TARGET_S
LONG_TARGET_S = 250.0                    # longform.build stretches pauses / adds items to reach ~4:10
BASE_HASHTAGS = ["#Shorts", "#TeamIndia"]
BASE_TAGS = ["Team India", "Indian cricket", "cricket shorts hindi", "Cricket Kaand", "भारतीय क्रिकेट", "क्रिकेट"]

# ---------------------------------------------------------------- match scope (India senior men only)
INDIA_TEAM_ID = 2             # Cricbuzz team id for India senior men
FORMATS = {"TEST", "ODI", "T20"}
SCOPE_BLOCK_WORDS = ["women", "india a", "u19", "under-19", "under 19", "emerging", "rising stars",
                     "legends", "masters", "premier league", "ipl", "trophy elite", "ranji", "duleep",
                     "mushtaq", "hazare", "softball", "unofficial", "xi", "practice", "warm-up", "warm up"]
# Polling windows after scheduled start (hours). The match workflow cron is generated from these
# by autopilot/gen_cron.py; outside a window the job exits in seconds.
WINDOWS = {
    "T20": [(2.6, 4.6)],
    "ODI": [(6.0, 9.2)],
    # Tests: days 3-5 of play, ~8h each day (result rarely before day 3; fact runs catch early finishes)
    "TEST": [(48.0, 56.5), (72.0, 80.5), (96.0, 104.5)],
}
WINDOW_STEP_MIN = {"T20": 10, "ODI": 10, "TEST": 20}
RECAP_MAX_AGE_H = 36          # catch-up: recap a finished match up to this many hours after it ended

CRICBUZZ = "https://www.cricbuzz.com"
UA = "Mozilla/5.0 (X11; Linux x86_64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/124.0 Safari/537.36"

# ---------------------------------------------------------------- photos
# "bcci": bcci.tv official match galleries first (owner decision 26 Nov 2026), Commons fallback.
# "commons": Wikimedia Commons CC0/PD/CC BY/CC BY-SA only. The copyright guard switches to
# commons automatically (state/runtime.json) and turns autoupload off if a claim/takedown shows up.
CUTOUTS = True                # owner 19 Dec 2026: player cut-outs (Commons free licence only), see cutouts.py
PHOTOS_SOURCE = "none"        # owner 27 Nov: no photos, stat-graphics only ("bcci"/"commons" still work)
MAX_PHOTOS = 3

# ---------------------------------------------------------------- telegram
TG_CHAT_DEFAULT = "8820031174"
