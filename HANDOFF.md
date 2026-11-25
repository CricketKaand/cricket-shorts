# Cricket Kaand Shorts: Handoff (18 Nov 2026)

New assistant ko ye file pehle padhao. Isme project ka poora haal hai. Secrets is zip me NAHI hain, unhe naye account ke vault me khud daalna hai (list neeche).

## Main kaun hoon / kaise baat karni hai
- Hinglish, chhote replies. Bekaar sawal nahi, kaam khud karo.
- Sirf free tools, koi billing ya card nahi.
- Public content me AI jaisi bhasha nahi.
- Telegram par sirf asli problem ka message, routine status nahi.

## Channel
- YouTube: Cricket Kaand (@CricKaand, channel id UCyRNiP_aQwCi_6WPwYZ4Ouw). Sirf yahi channel. CrikYug channel ko kabhi mat chhuna.
- Content: sirf India senior men's team, sirf bade famous moments (six, wicket, catch, milestone, star player). Women's, U19, India A, IPL, domestic nahi.
- Score/fact sirf official title ya broadcast graphic se. Kuch bhi invent nahi.
- FB/IG accounts abhi ban rahe hain.

## Abhi ka status (zaroori)
- 17 Nov: Ishan Kishan short par copyright strike aaya, video hat gaya. 1/3 strike active, Copyright School poora, 15 Feb 2027 ko expire.
- Auto-upload OFF hai (Cloudflare KV `cfg:autoupload` = off).
- Faisla: broadcast footage (Sony, Star, BCCI, ICC clips) ab use nahi karna. Naya "no-footage" format banana hai: stats/score graphics, voice-over analysis, quiz shorts, YouTube Remix (Cut) jahan allowed.
- Purana GitHub account suspended. Naye account me repo + workflows + secrets dobara lagane hain.
- YouTube download test: Sony NZ-tour videos sirf South Asia me chalte hain (region-locked). Cobalt/Invidious/Piped kaam nahi kar rahe. pipeline/ytdl.py me 5 routes bane hain par proven nahi.

## Architecture
- `worker/worker.js`: Cloudflare Worker `cricket-shorts` (KV binding `STATE`). Telegram bot @D_Cricket_bot ka webhook, autopilot cron, timetable, commands (/autopilot, /autoupload, /channels, /schedule, /blocked). Health: /api/selftest, /api/export, /api/ytaccess, /api/tgmt.
- `pipeline/`: Python render (motion.py v3: 30-36s shorts, eased crop, -14 LUFS, SUBSCRIBE/FOLLOW copy), run_job.py (fetch, render, upload), ytdl.py.
- `.github/workflows/`: render.yml (GitHub Actions par render + upload), ytprobe.yml (sirf test).
- YouTube upload: Data API, refresh token se, seedha Public. Audit pass, 100 uploads/day.
- Telegram badi file (2GB tak): MTProto (pyrofork) `tgbig:chat:msg`.

## Secrets jo naye vault/GitHub me daalne hain (values tumhare paas hain, yahan nahi)
- YT_CLIENT_ID, YT_CLIENT_SECRET, YT_REFRESH_TOKEN (GitHub repo secrets)
- Telegram Bot Token (Worker secret + GitHub secret)
- Telegram API ID, Telegram API Hash (Worker secrets TG_API_ID, TG_API_HASH)
- Cloudflare API Token (Worker deploy, KV)
- Naya GitHub classic token (repo + workflow scope)
- Worker ADMIN key: naya bana lo, Worker secret me daalo
- Worker ke andar GitHub token/repo naam update karna hoga (naye account ka)

## Naye account me setup steps
1. Naye GitHub par repo `cricket-shorts` banao, ye zip ka code push karo.
2. Repo secrets daalo (upar wali list).
3. worker.js me repo owner naya karo, Cloudflare par redeploy, /api/selftest check.
4. Telegram webhook dobara set karo (worker URL same rahega to zaroorat nahi).
5. Auto-upload tabhi ON jab no-footage format ready ho.

## Scheduled kaam (purane account me the)
- Health check: roz 9:00 aur 19:00 IST, sirf failure par message.
- Daily skill upgrade: roz 11:00 IST.
- Upcoming: NZ vs India 1st Test, 19 Nov 2026, 3:30 AM IST.
