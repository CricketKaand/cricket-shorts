# Cricket Shorts/Reels: viral formats, effects, upload rules, trend signals (as of 14 Nov 2026)

Legend: [S] = sourced (URL at bottom), [G] = guess / industry consensus, not platform-confirmed.

## 1. What makes cricket shorts go viral
- **Ranking reality [S1,S2]:** Since 31 Mar 2025 a Shorts "view" = every start/replay. Ranking + YPP pay use **engaged views**. So judge on "Stayed to watch" and avg % viewed, not public views.
- **Hook (0–1.5 s) [G, consensus S3]:** open mid-action (bat swing or ball in the air), with a big text hook already on screen ("Ye catch dekh ke Dhoni bhi hil gaya 😳"). No logo or intro.
- **Length:** Shorts can be up to 3 min [S2], **but keep official-footage Shorts ≤ 59 s.** A Short of 1–3 min with ANY Content ID claim is **blocked** [S4]. Sweet spot 15–35 s [G, S3].
- **Loop:** make the last frame cut back into the first (e.g. end on the ball leaving the bat, then open on the same swing). Replays push % viewed above 100 [S1].
- **Captions:** word-by-word Hinglish captions in the safe zone (middle third). Yellow pill style (your v2) fits. Never put text in the bottom 20% (UI) [G].
- **Pacing:** something changes every 1.5–3 s (cut, zoom, text pop). One slow-mo per clip, 1–2 s [G, S5].

### Template ideas
| # | Template | Moment | Structure | Length | Effects |
|---|---|---|---|---|---|
|1|**"Wait for it" six**|six|hook text → 1.5 s run-up at 1x → contact at 0.4x → whoosh, ball tracker to rope → crowd → loop to swing|12–18 s|speed ramp, flash on contact, shake, zoom-punch|
|2|**Stump cam freeze**|wicket|delivery → freeze-frame at impact + "OUT?!" → resume, stumps fly at 0.3x → bowler celebration|10–15 s|freeze, RGB-split on impact, beat drop|
|3|**"Rate this catch 1-10"**|catch|question card on frame 1 → catch at 0.5x with subject zoom → replay angle 2 → "Comment karo 👇"|10–20 s|auto-reframe tracking, zoom-in, comment CTA|
|4|**Stat reveal milestone**|century/record|"Sirf 3 players ne kiya hai ye…" → shot → number counts up (e.g. 100*) → stat card with names|20–35 s|count-up text, light leak, slow push-in|
|5|**Last-over equation**|close finish|top bar "6 balls / 12 runs" updates each ball → only key balls → winning shot slowed → reaction|30–55 s|live equation overlay, heartbeat SFX, red vignette|
|6|**Player vs Player**|rivalry/stats|split screen, same shot type → stat bars race → "Kaun better? 🔥"|20–30 s|split-screen, bar race, beat sync|
|7|**Top-3/Top-5 countdown**|series wrap|"#3…#1" cards, 4–6 s per item, best last|30–55 s|number slam, whip transitions|
|8|**Meme/reaction cut**|funny moment|incident → freeze + meme caption/sound → zoom on face → replay|8–15 s|freeze, zoom-punch, vine-boom-style SFX (licensed/own)|
|9|**Before-after / "Then vs Now"**|comeback, form|old fail clip → "1 saal baad…" → same player's hero shot|15–25 s|flash cut, B&W→colour grade|

## 2. Trending effects and CPU feasibility (ffmpeg + Python on a GitHub Actions runner)
Velocity/speed ramps and beat-synced ramps are still the #1 sports edit technique in 2026 [S5,S6].
| Effect | Feasible? | How |
|---|---|---|
|Speed ramp / velocity|**Yes**|ffmpeg `setpts` segments or per-frame remap in Python; mute source audio during ramp|
|Beat sync|**Yes**|librosa onset/beat detection → cut list|
|Zoom-punch, shake, flash, freeze-frame|**Yes**|ffmpeg `zoompan`/`crop` expressions, white frame overlay, `tpad`/`loop`|
|Motion blur|**Yes**|`tmix`/`minterpolate` blend|
|Glitch / RGB split|**Yes**|`rgbashift`, `noise`, numpy channel offsets|
|Light leaks / film grain|**Yes**|blend a stock overlay clip (`blend=screen`)|
|Text animations / count-up / equation bar|**Yes**|Pillow/opencv frame render or ASS subtitles|
|Auto-reframe 16:9→9:16 with subject tracking|**Partial**|opencv tracker/YOLO-nano on CPU works but is slow; smooth the crop path|
|Text-behind-subject|**Partial**|rembg/mediapipe mask per frame; OK for 2–4 s hero moment, too slow for whole clip|
|3D zoom / parallax on a still|**Partial**|depth model (MiDaS small) on 1 frame + layered zoom; quality varies|
|Frame interpolation (smooth slow-mo)|**Partial**|ffmpeg `minterpolate` = yes (artifacts); RIFE on CPU = very slow, short spans only|
|AI upscaling|**Partial/No**|Real-ESRGAN on CPU is too slow for full clips; lanczos + sharpen instead|
|Subscribe-end loop card|**Yes**|overlay PNG/animation at end|
CPU timing is my estimate [G]: 2-core runner, 30 s 1080x1920 with simple effects ≈ 1–4 min; per-frame AI masking adds 5–15 min.

## 3. Upload practices
**YouTube Shorts**
- Vertical/square, ≤3 min = Short automatically. `#shorts` not required [S7].
- Hashtags: 3–5 relevant ones. Only up to 3 show by the title; over 60 hashtags = all ignored [S7].
- Title: name + moment + emotion, e.g. "Hardik ka 110m Six 😱 #INDvsNZ" [G].
- Custom Shorts thumbnails: YPP creators in Studio since Jul 2026 [S8]. API `thumbnails.set` works for Shorts after processing since 3 Nov 2026 [S9].
- Add a "Related video" link (Studio, needs advanced features). Links in Shorts descriptions/comments are not clickable [S10].
- First comment: pin a question ("Best shot of the series kaunsa?") [G]. The API needs the `youtube.force-ssl` scope.
**Instagram Reels:** Up to 3 min is eligible for recommendations [S11]. **No watermarks.** An account that reposts others' content 10+ times in 30 days without meaningful edits can lose recommendation eligibility [S12]. Use **Trial reels** for testing formats (needs 200+ followers on a professional account) [S13]. API: `media_type=REELS`, `cover_url` / `thumb_offset`, `share_to_feed`, `trial_params`; 3 s–15 min, 300 MB; ~100 API posts/24 h (Meta's docs also say 50, so read `content_publishing_limit`) [S14].
**Facebook Reels:** All FB videos are Reels since 2025, with no length limit in the app [S15]. The **API** allows only 3–90 s, 9:16, min 540x960, 24–60 fps, Pages only, 30 posts/24 h [S16].
**Posting times (India) [G, blog consensus S17]:** 12–2 PM and 6–10 PM IST. Weekends 10 AM–12 PM. Best trigger: **within 30–90 min of the moment/match end**, because recency beats clock time for cricket.
**Frequency [G]:** 1–3 Shorts/day on match days, 1/day otherwise. Same video cross-posted to IG/FB without the YT watermark.

**Copyright / Content ID (critical)**
- Official highlights (BCCI/ICC/broadcaster such as JioStar) are Content ID–protected [G, very likely]. Claimed 1–3 min Shorts get blocked; under 60 s they usually stay up (monetize/track/block is the owner's choice) [S4]. Owners can still block, or file takedowns that bring **strikes** [S4].
- YPP "reused content": clips with little narrative are not monetizable. Add commentary, analysis, or a stat narrative [S18]. The "inauthentic content" rename (Jul 2025) targets mass-produced, repetitive uploads [S18]. This is a risk for fully automated template spam, so vary templates.
- Mitigation [G]: keep the official clip ≤ 10–15 s inside a 25–40 s Short. Mirror/zoom-crop alone does NOT defeat Content ID, so don't rely on it. Add a Hindi voice-over or TTS analysis, stat cards, and your own music. Prefer fan-cam, press-conference, or self-made graphics. Track claims per source and drop sources that block.

## 4. Automatable trend signals (Worker cron / GH Action)
| Signal | Endpoint | Notes |
|---|---|---|
|Live/just-finished matches|`https://static.cricinfo.com/rss/livescores.xml`|**verified working today**; ttl 2 min; `*` = batting side [S19]|
|Cricket news|`https://www.espncricinfo.com/rss/content/story/feeds/0.xml`|~19 posts/day [S20]; country/player feeds listed at espncricinfo.com/rss|
|India search trends|`https://trends.google.com/trending/rss?geo=IN`|`ht:approx_traffic`, `ht:news_item`; filter cricket names/"vs" [S21]. pytrends trending endpoints are dead (404) [S22]|
|What's hot on YouTube|`GET https://www.googleapis.com/youtube/v3/search?part=snippet&q=cricket+highlights&type=video&videoDuration=short&order=viewCount&publishedAfter=<ISO-24h>&regionCode=IN&relevanceLanguage=hi&key=…`|search.list has its own 100 calls/day bucket [S23]; then `videos.list?part=statistics&id=…` (1 unit) for velocity (views/hour)|
|mostPopular chart|`videos.list?chart=mostPopular&regionCode=IN&videoCategoryId=17`|**Weak:** since 21 Jul 2025 the chart shows only Music/Movies/Gaming [S9], so sports may return nothing [G]|
|Reddit r/Cricket|—|**Dead option:** unauthenticated `.json` blocked (403) since ~30 May 2026; RSS ended 13 Nov 2026; new API access closed 31 Oct 2026 [S24]|
|Cricbuzz RSS|—|old `live-feeds.cricbuzz.com` dead since 2023 [S20b]|

## 5. Top 12 automation features (priority order)
1. **Trigger engine:** poll Cricinfo livescores (5 min) and detect match end/innings change, plus Google Trends IN (30 min), into one queue (Cloudflare Worker cron + KV).
2. **Source intake + rights tag:** each clip is tagged official/fan/own, with a max-official-seconds rule (≤15 s) and a ≤59 s hard cap.
3. **Moment detection:** audio-energy peaks (crowd roar + commentary spike) + scene cuts (ffmpeg `scdet`) + OCR of score bug change (opencv/tesseract) → tag six/wicket/catch.
4. **Template router:** moment tag → template (table §1), with rotation so no template repeats more than 2x in a row (inauthentic-content guard).
5. **Render on GH Actions:** your v2 style, speed ramp + beat sync + captions; auto-reframe for 16:9 sources.
6. **Hinglish captions/hook generator:** Whisper-small for transcript + LLM hook/title/hashtag drafts (3–5 tags), stat lookup from the Cricinfo match page.
7. **Pre-publish QA:** duration check, safe-zone text, loudness (-14 LUFS), 1080x1920 30/60 fps, FB-API rules (≤90 s).
8. **Approval step:** Telegram/Hark message with preview + one-tap OK (matches your "confirm each upload" rule).
9. **Multi-platform upload:** YT `videos.insert` (100/day bucket; unverified projects no longer forced private since 2 Nov 2026 [S9]) + `thumbnails.set`; IG Graph REELS with `cover_url`; FB `/{page_id}/video_reels`.
10. **Post-upload claim watcher:** check YT status/claims after 1 h. If blocked, auto-trim to <60 s or swap the clip, and blacklist that source.
11. **Analytics loop:** pull engaged views, avg % viewed, and subs per Short daily (YouTube Analytics API) → score templates/hooks/time slots → feed the router.
12. **Cleanup + scheduling:** delete GH release assets/artifacts after upload (storage limits), and queue posts into the 12–2 PM / 6–10 PM IST windows when the moment isn't time-critical.

## Sources
S1 https://support.google.com/youtube/answer/10059070 · S2 https://support.google.com/youtube/answer/15424877 · S3 https://short.now/academy/how-to-get-views-on-youtube-shorts , https://www.aknmimm.com/blog/how-to-get-more-views-on-youtube-shorts · S4 https://support.google.com/youtube/answer/6013276 · S5 https://www.reddit.com/r/VideoEditors/comments/1se5aaw/ , https://www.hawxtech.net/capcut-cricket-highlights-turn-match-clips-into-shorts.html · S6 https://www.capcut.com/help/latest-capcut-editing-trends · S7 https://support.google.com/youtube/answer/6390658 · S8 https://blog.youtube/news-and-events/youtube-studio-custom-thumbnail-updates · S9 https://developers.google.com/youtube/data/revision_history · S10 https://support.google.com/youtube/answer/14075157 , https://mindstamp.com/blog/youtube-interactive-video · S11 https://creators.instagram.com/blog/the-latest-with-instagram · S12 https://waehq.com/research/instagram-original-content/ , https://creators.instagram.com/faq · S13 https://help.instagram.com/1013292530224018/ · S14 https://developers.facebook.com/docs/instagram-platform/instagram-graph-api/reference/ig-user/media , https://developers.facebook.com/docs/instagram-platform/instagram-graph-api/content-publishing · S15 https://www.facebook.com/help/166707406722029 · S16 https://developers.facebook.com/docs/video-api/guides/reels-publishing/ · S17 https://marketingmonster.in/best-time-to-post-on-instagram-in-india , https://www.lenostube.com/en/best-time-to-post-on-youtube-shorts/ · S18 https://support.google.com/youtube/answer/1311392 , https://support.google.com/youtube/community-guide/271248162 · S19 https://static.cricinfo.com/rss/livescores.xml · S20 https://www.espncricinfo.com/rss , S20b https://feeder.co/discover/fe37d4863b/cricbuzz-com · S21 https://dev.to/rasareka/google-trends-doesnt-keep-a-history-of-trending-now-heres-how-to-build-your-own-33h8 · S22 https://hobbyworker.me/en/posts/2026-11-09-google-trends-for-python-2026-8-trending-now-rss/ · S23 https://developers.google.com/youtube/v3/determine_quota_cost · S24 https://kinorai.github.io/omnifeed/adr/0001-reddit-access.html , https://apixstar.com/guides/reddit-json-403
