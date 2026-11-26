# Cricket Kaand: daily editing skills log
Format: date | technique | file | result. Techniques listed here are DONE; each day adds a new one.

## 2026-11-26
- Technique (NEW): Neon glow caption style: stacked Gaussian bloom (wide+tight halo) in NumPy-free Pillow, short flicker-on, white core with accent halo. Pools grown: caption style neon_glow, caption position top_band.
  File: kit/style_kit.py (draw_caption neon_glow branch, CAPTION_STYLES, CAPTION_POS, POS_Y)
  Result: 8 s test clip rendered, 3 caption frames checked, no overflow, readable on pitch_green. OK.

## 2026-11-25
- Technique: Variety engine (style kit) with 7-day no-repeat picker. Pools: 6 themes, 6 font sets (+4 new OFL fonts: Bungee, Poppins ExtraBold, Righteous, Staatliches), 6 NumPy backgrounds (radial_streaks, grid_scan, halftone_dots, bokeh_drift, diagonal_bands, pitch_stripes), 5 transitions, 4 caption animations x 3 positions, 3 layouts, 5 music recipes. Next video differs from previous in every dimension; full combo + (theme,bg) pair blocked for 7 days.
  File: kit/style_kit.py, kit/style_history.json, tools/audio_mix.py (music pool hook)
  Result: picker tested over 10 simulated days, no consecutive overlap. OK.
- Technique (NEW): Whip-pan transition with speed-matched directional motion blur (cumsum running-mean box blur in NumPy, blur length follows sin(pi*p) speed curve, ~7 frames), auto whoosh SFX 0.15 s before cut centre.
  File: kit/style_kit.py (whip_pan, _hblur), kit/test_clip.py
  Result: 8 s 1080x1920 test clip rendered in 24 s, blur visible mid-cut, clean ends. OK.
- Technique: Key-beat-only kinetic captions with *highlight* word markup; 4 styles: pop_bounce (85->110->100% scale, ink box on highlight), slide_mask (rise from masked line), typewriter (accent cursor), underline_sweep (accent bar sweeps under highlight). 2-frame word stagger, 0.2 s fade-out. Only kinds hook/stat/punchline/name are drawn.
  File: kit/style_kit.py (draw_caption, CAPTION_KINDS)
  Result: all 4 render without overflow at 96 px. OK.
- Already in use before kit (do not count as new): flash cut, card stack, count-up numbers, timeline bar, stamp slam, progress bar, numpy SFX (whoosh/riser/impact/subdrop/tick/ding/pop/hit), sidechain duck, 2-pass -14 LUFS.

## Backlog ideas (pick one per day, free tools only)
- Match-cut transition (shape of outgoing number morphs into next)
- 0.5 s pre-hook payoff flash before the hook line
- Animated worm/manhattan chart that draws in (Cricsheet data)
- Seamless loop ending (last frame = first frame layout)
- Parallax 2.5D card layers with depth blur
- Beat-synced caption bounce to music bpm
- Liquid/ink mask reveal via NumPy noise threshold
- Chapter-card re-hook at ~50% mark
- Light-leak / lens-flare overlay (procedural)
- Split-screen player vs player comparison layout
- Odometer-roll number counter
- Light-leak sweep between beats using additive gradient + blur
