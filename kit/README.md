# kit/ : shared look + variety engine for no-footage Shorts

- `style_kit.py`: pools (6 themes, 6 font sets, 6 backgrounds, 5 transitions, 4 caption animations x 3 positions, 3 layouts, 5 music recipes) + `pick_style()`.
- `pick_style(video_id)`: new video differs from the previous one in EVERY dimension; full combo and (theme, background) pair never repeat within 7 days. Recorded in `style_history.json` (commit it after each upload).
- Captions only on key beats: `look.caption(img, "SIRF *2* BAAR", t, kind=...)`, kind in hook / stat / punchline / name. `*word*` = highlight word.
- Music: write `{"music": style["music"]}` to `/tmp/v3/style.json` before `tools/audio_mix.py`; it picks bpm + chords from the pool.
- SFX on cuts: `look.cut_sfx()` gives the matching cue (whip_pan -> whoosh, flash_cut -> impact, ...).
- Smoke test: `python -m kit.test_clip /tmp/t.mp4 [transition=whip_pan]` (8 s, ~25 s render on 2 vCPU).

New per-short render.py files should import this instead of hard-coding colours/fonts.
Fonts: all SIL OFL (Google Fonts). No broadcast footage, no AI images/voices of real players.
