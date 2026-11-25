# Cricket Shorts — automated pipeline

Cricket highlights → viral 9:16 Shorts/Reels, fully automated and 100% free-tier.

```
Telegram bot ──► Cloudflare Worker ──► GitHub Actions (render) ──► Telegram preview
   (link/video)    (brain, KV state)     moments → template → MP4      ✅ / 🔁 / ❌
                        │                                                │
                        └── cron: watchdog · live-match alerts ·        ▼
                            trends · 24h cleanup · weekly report   GitHub Actions (publish)
                                                                   YouTube · Instagram · Facebook
```

## Use (phone only)
1. Send a YouTube/Instagram/X link (or a video ≤20 MB) to the Telegram bot.
   Optional details: `link | Suryakumar Yadav | IND v NZ 2nd T20I`, force a style with `style=velocity`.
2. The bot finds the 3 best moments, picks a fitting template for each, renders, and sends previews.
3. Tap **✅ Upload** (all platforms), **🔁 Naya style** (re-render in a different template) or **❌ Hatao**.

Commands: `/status /trend /queue /templates /alerts on|off /clean /help`

## Layout
| Path | What |
|---|---|
| `pipeline/moments.py` | auto moment finder (commentary keywords + crowd-noise peaks) |
| `pipeline/templates.py` | 10 templates as config (pro_v2, wait_for_it, velocity, stump_freeze, rate_this, stat_reveal, last_over, meme_cut, cinematic, then_now) |
| `pipeline/router.py` | picks template by moment type, rotates (never 3 in a row) |
| `pipeline/engine.py` | renderer: crop, grade, hook, rewind, freeze/zoom/shake, slow-mo, text-behind-player, captions, end card, SFX, -14 LUFS, thumbnail |
| `pipeline/metadata.py` | Hinglish titles, 3–5 hashtags (incl. live trend), pinned-comment question |
| `pipeline/run_job.py` | Actions entry for rendering |
| `pipeline/publish.py` | YouTube / Instagram / Facebook upload |
| `worker/worker.js` | Cloudflare Worker: Telegram bot, triggers, watchdog, trends, cleanup |
| `fonts/` | Anton, Bebas Neue, Luckiest Guy, Montserrat |
| `docs/` | original guide + template spec, research notes |
| `scripts/legacy/` | original hand-tuned SKY century renderer (reference) |

## Automation (Worker cron, every 15 min)
- **Watchdog**: failed run → auto retry once → Telegram alert only if it fails again; stuck >75 min → cancel.
- **Live scout** (30 min): ESPNcricinfo live feed; a big match ending → one alert (best posting window).
- **Trend scout** (3 h): Google Trends India, cricket terms → used in hashtags.
- **Cleanup** (hourly): uploaded videos deleted 24 h after upload, untouched renders after 72 h, Action runs after 7 days.
- **Weekly report** (Mon 10:00 IST): videos made/uploaded, top styles, trends, YouTube API changes.

## Secrets
- GitHub repo: `WORKER_URL`, `ADMIN_KEY`, later `YT_CLIENT_ID`, `YT_CLIENT_SECRET`, `YT_REFRESH_TOKEN`, `META_PAGE_TOKEN`, `FB_PAGE_ID`, `IG_USER_ID`.
- Worker: `TG_TOKEN`, `GH_TOKEN`, `ADMIN_KEY`; vars `CHAT_ID`, `REPO`; KV `STATE`.

## Rules baked in
- Shorts stay under 60 s (Content ID: 1–3 min claimed Shorts get blocked).
- Templates rotate to avoid YouTube's "reused / inauthentic content" flags.
- Nothing uploads without a ✅ tap.
