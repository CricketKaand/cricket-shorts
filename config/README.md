# config/

- `autoupload`: kill switch for the autopilot. Content `on` = uploads allowed, `off` = nothing uploads
  (renders still run in dry-run). The copyright guard writes `off` here by itself if a video gets
  a copyright block/takedown. A repo variable `AUTOUPLOAD=off` also stops uploads.
