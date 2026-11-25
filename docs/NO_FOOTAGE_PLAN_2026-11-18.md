# No-footage format research (18 Nov 2026)
Sources: YouTube monetization policy support.google.com/youtube/answer/1311392 ; Remix help answer/10623810 ; Cricsheet licensing (ODC-BY, 7 Oct 2026) ; Indic Parler-TTS (Apache 2.0) ; Kokoro-82M (Apache 2.0, 4 Hindi voices) ; Piper (per-voice licence) ; Wikimedia Commons CC BY/BY-SA.
Formats: stat story, data match recap (worm/manhattan/partnership), quiz guess-player, player vs player, match preview, record watch.
Voice: user's Telegram voice note (best) > Indic Parler/Kokoro TTS. Avoid edge-tts (MS online service, ToS grey).
Photos: Commons only, attribution in description; no BCCI/ICC logos, no Getty.
Remix Cut: in-app only, no API, owner can restrict -> remix deleted. Skip while strike active.
Pipeline: drop ytdl/moments; add data.py (Cricsheet + official scorecard), charts.py, voice.py; keep captions/fonts/-14 LUFS/end card.
