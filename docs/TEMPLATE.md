# Shorts Template v1 (agreed 2026-11-14)
Reference renderer: /workspace/work/shorts/make_cine.py
- 9:16 full-screen center crop, 1080x1920, 30fps, 25-55s clips
- Grade: teal-orange colorbalance, contrast 1.14, sat 1.22, vignette PI/4.5, grain alls=5
- Fade in 0.6s / out 0.7s; slow push-in 4%; at big moment: white flash 0.45s + zoom punch 14% + big Anton "100!"-style text
- Top: Montserrat kicker (yellow, spaced) + Anton title with one yellow word
- Captions: STYLE 2 pill — Luckiest Guy 84, white with black outline; active word black on yellow (#FFD700) pill (bord16), pop-in; 3-word chunks
- Bottom: dark blurred band hides broadcast scorebar; player tag in Montserrat
- Audio: original, loudnorm -14 LUFS
- Open: channel name/logo, caption language, background music

# Template v2 "pro" (2026-11-14) — renderer make_v2.py
Hook (payoff tease + Hinglish text) -> rewind 0.5s RGB split -> context build with title slider + lower third + light leak -> runup with riser, silence before impact -> freeze 0.5s BOOM zoom/shake/flash -> 0.3x minterpolate slow-mo with big text behind player (rembg u2net_human_seg) -> 1x action -> count-up + big milestone text w/ glow -> lower third -> end card stat count-up + FOLLOW.
Synth SFX only (whoosh/riser/boom/tick). Render final to /tmp then copy (workspace FS trailer I/O error). Final pass ~0.26x realtime.
