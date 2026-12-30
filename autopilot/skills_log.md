# Editing skills log (one new technique per day)

- 2026-12-03 | Brand intro sting (0.45s): CRICKET KAAND wordmark + accent wipe/slash/pulse, variant rotates per video, palette accent colour | autopilot/fx_sting.py (hooked in gfx.py frame_iter, try/except-guarded; smoke test: python -m autopilot.fx_sting)

## 2026-12-26
- Never-repeat colours: gen_palette(hue) per video, hue >= 40 deg from the last 6 videos (gfx.py).
- 6 background kinds incl. 3D perspective grid, rays, dots, bokeh, waves (gfx.BG_KINDS).
- 8 scene transitions: flash, wipe, slide, zoom, circle, glitch, push_up, shutter (gfx.TRANSITIONS).
- Long videos: floating light particles + alternating left/right camera drift.
- 6 headline fonts in rotation.
- SEO: keyword sentence + keyword line in every description (make.seo_lines).

## 2026-12-27
- 3 new scene transitions: diamond iris, whip (motion-blur pan), cube (pseudo-3D turn) -> autopilot/gfx.py TRANSITIONS/_transition (11 total).

## 2026-12-28
- 3 new scene transitions: barn doors, clock (radial) wipe, rgbzoom (zoom punch + RGB split) -> autopilot/gfx.py TRANSITIONS/_transition (14 total).

## 2026-12-29
- 3 new scene transitions: venetian blinds, pixelate mosaic, spin (rotate+zoom swirl) -> autopilot/gfx.py TRANSITIONS/_transition (17 total).

## 2026-12-30
- 3 new scene transitions: warm light-leak sweep, impact camera shake, 3D card flip -> autopilot/gfx.py TRANSITIONS/_transition (20 total).
