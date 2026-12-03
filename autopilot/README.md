# Cricket Kaand autopilot (GitHub Actions, Hark ke bina chalta hai)

Channel: **Cricket Kaand** (@CricKaand, `UCyRNiP_aQwCi_6WPwYZ4Ouw`). Code har upload se pehle token ka
channel check karta hai, CrikYug par kabhi upload nahi hoga. Content: sirf India senior men (Test/ODI/T20I).

## Kya chalta hai, kab (IST)

| Workflow | Time (IST) | Kaam |
|---|---|---|
| `autopilot-morning` | 08:00 roz | Agle 7 din ka 10:00 IST slot bharta hai: classic record Short, **private + publishAt 10:00 IST**. Har run me max 3 naye, steady state 1/din. 09:55 wala run sirf tab kaam karta hai jab publishAt fail hua ho (direct mode). |
| `autopilot-facts` | 13:00, 17:00, 21:00 roz | Har run ek classic record Short turant public. Pehle koi chhoota hua match recap ho to wo. India match din par 21:00 wala slot recap ke liye chhoda jata hai. |
| `autopilot-long` | 07:45 + 18:45 roz | Long 16:9 video (4-8 min, Top N countdown, `data/long_topics.json` + auto lists), private + publishAt **08:30 / 19:30 IST**. Chapters + sources description me. |
| `autopilot-nomiss` | 20:00 roz | Agar aaj (IST) ek bhi video public nahi hua, to ek fact Short. Chhoota recap bhi pakadta hai. |
| `autopilot-match` | match windows (generated) | India match khatam → result recap. Test me har din stumps recap (day 1-4). ODI/T20I end window har 10 min, Test day 3-5 har 30 min, day 1-2 stumps par. |
| `autopilot-guard` | 08:30 roz | Copyright guard: humare uploads me rejected / region-blocked / removed mile to autoupload OFF + photos Commons-only + Telegram alert. |

Match crons `data/fixtures.json` se banti hain: `python -m autopilot.gen_cron --days 120` (Hark session se chalao,
ya `GH_PAT` secret do). Fixtures 08:00/17:00/20:00 runs me Cricbuzz se apne aap refresh hote hain; nayi series ki cron ke
liye gen_cron dobara chalana hoga, warna recap 17:00/20:00/08:00 catch-up me aayega (36 h tak).

## Safety rules (code me)
- Max 6 uploads/din (YouTube quota 10,000 / ~1,600 per upload): 4 Shorts (recap bhi Short gina jata hai) + 2 long. Morning job 13/17/21 slots ke liye jagah chhodta hai.
- Har video me 2+ source URL. Facts `data/facts.json` me (har number dono pages par check kiya), recap = Cricbuzz scorecard + Google News/Cricinfo headline jo same result bole. Doosra source na mile to upload nahi.
- Koi match footage, broadcast clip, screenshot, agency photo (Getty/AFP/PTI/Reuters), AI image ya cloned voice nahi.
- **Photos OFF (owner 27 Nov)**: `PHOTOS_SOURCE = "none"` in config.py. Style = `autopilot/gfx.py`: dark warm gradient, bold headline, animated stat bars, boxed big stat, CRICKET KAAND footer, progress bar; palette/font/bar-style har video badalta hai. Purana photo code rakha hai (`bcci`/`commons` set karke chalu).
- Voice: Microsoft edge-tts `hi-IN-MadhurNeural` (+12% rate, +2Hz) default; fail ho to Kokoro `hm_omega` fallback (runtime install). Kisi real insaan ki voice clone nahi. `autopilot-voiceprobe` workflow reference Short se compare karta hai.
- **Self-sufficient on GitHub (owner 4 Dec)**: no Hark task needed. `autopilot-selfcheck.yml` 22:00 IST: YT token + channel check, today's uploads vs 4 Shorts + 2 long (short → dispatches autopilot-facts / autopilot-long live; caps still apply), cron workflows enabled + ran in 26 h, fact runway; Telegram only on problems. `keepalive.yml` Mondays: commit if the repo is quiet 30+ days (GitHub's 60-day cron cut-off) + re-enable disabled crons. Content never runs dry: facts unused-first, then least-recently-used rotation (`factspec.rotation_exclude`); long topics get 2 new mixed countdown ids every ISO week. `autopilot-squad-sl.yml`: one-off 4 Dec 2026 IND vs SL squad Short (self-disables).
- **Narrator voice LIVE (owner 4 Dec)**: workflows default to `omnivoice` when the repo variable is unset (`LONG_TTS` / `SHORTS_TTS` = `madhur` turns it off). Speed: (1) `omni-prerender.yml` 01:00 IST pre-renders the day's lines (long am+pm, 3 fact slots + backup, next morning day) on up to 15 runners → actions/cache `omni-lines-v1-<date>-<run>`; (2) each upload run's `voice` job (`omni-matrix.yml`, reusable) synthesizes only the lines not pre-rendered on up to 15 parallel runners → artifacts `omni-wav-<mode>-<i>`; (3) the render job synthesizes leftovers itself; (4) Madhur last resort + Telegram alert. Lines are content-addressed (`autopilot/omni_lines.py`, key = sha1(narrator|steps|text)). Log line `VOICE omnivoice:narrator | N lines: X pre-rendered/matrix, Y synth here`.
- **Narrator voice switch (owner 3 Dec)**: repo variables `LONG_TTS` / `SHORTS_TTS` = `omnivoice` → OmniVoice (k2-fsa `omnivoice==0.2.1`, torch 2.8 CPU) narrator voice (OmniVoice-generated reference voice, owner-approved). Anything else / unset = edge-tts Madhur. OmniVoice fail ya timeout (long 25 min, Short 8 min) → Madhur apne aap. Code: `autopilot/voice_switch.py`, `autopilot/tts_omni.py` (Devanagari converter), setup `.github/actions/omni-setup` (venv + pip/model cache). Narrator config: `voice/narrators.json` (`default` → .enc file + exact ref_text; naya narrator = nayi .enc file + ek entry + `default` badlo). Reference sirf encrypted: `voice/narrator_ref.wav.enc` (AES-256-CBC, pbkdf2 200k), passphrase = Actions secret `VOICE_KEY`; raw wav kabhi commit nahi. Ek run ke liye: Run workflow → `tts` = `omnivoice` / `madhur`.
- **Gates (3 Dec fix)**: content gate (sources / title / duration: Short 19.5-47 s, long 180-600 s) fail → agla topic/fact try (max 3), sab fail → job RED + Telegram alert. Kill switch / dry-run / daily cap = normal skip (green). Long build ~250 s target tak pauses stretch karta hai.
- Telegram: har upload/schedule ka ek message + sirf failures.

## Band kaise karein (turn OFF)
1. `config/autoupload` file me `off` likh do (commit), **ya**
2. Repo → Settings → Secrets and variables → Actions → Variables → `AUTOUPLOAD` = `off`.
Dono me se koi bhi ho to upload nahi hoga (render bhi skip). Wapas chalu: `on` / variable hata do.
Pura band: Actions tab → har `autopilot-*` workflow → "Disable workflow".

## Secrets (repo Actions secrets)
`YT_CLIENT_ID`, `YT_CLIENT_SECRET`, `YT_REFRESH_TOKEN` (Cricket Kaand channel ka token), `TG_BOT_TOKEN`, `TG_CHAT_ID`, `VOICE_KEY` (narrator reference passphrase).
Optional: `GH_PAT` (workflow scope) agar match cron apne aap regenerate karni ho.

## Test / dry-run
Actions → workflow → Run workflow → `dry_run` = true (default). Video render hota hai, artifact me milta hai
(mp4 + thumbnail + meta.json, 3 din), upload/Telegram/state commit nahi.
Local: `python -m autopilot.run selftest`, `python -m autopilot.run facts --dry-run`.

## Files
- `autopilot/run.py` modes: plan, morning, morning-direct, facts, match, nomiss, guard, selftest, fixtures
- `autopilot/match.py` Cricbuzz fixtures + scorecard + 2nd source + recap script
- `autopilot/morning.py` 7-day scheduled queue (`data/morning_queue.json`)
- `autopilot/factspec.py` facts → video spec, topic ranking (aaj ke din > news me player > current squad)
- `autopilot/publish.py` gates + upload (publishAt) + thumbnail + Telegram
- `autopilot/guard.py` copyright guard; `autopilot/photo_sources.py`, `player_posts.py` photo chain
- `autopilot/gen_cron.py` match cron generator; `tools/autopilot_build_facts.py` facts bank builder
- State (commit back `[skip ci]`): `autopilot/state/*.json`, `data/fixtures.json`, `data/morning_queue.json`

## English summary
Fully automatic Shorts for Cricket Kaand on GitHub Actions: a rolling 7-day queue of pre-scheduled 10:00 IST
classic-record Shorts, a 17:00 IST fact Short, a 20:00 IST no-miss safety net, match-window recaps (results + Test
stumps) confirmed by two sources, and a daily copyright guard. Kill switch: `config/autoupload=off` or repo variable
`AUTOUPLOAD=off`.
