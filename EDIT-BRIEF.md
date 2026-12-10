# Before/After edit brief — v3 (slow, botox-zone focus)

Inputs
- Before: `-2366636756565663964.MP4` — 7.7 s, 720x1280, 30 fps (frown, forehead wrinkles)
- After: `2681552035757013609.MP4` — 6.4 s, 720x1280, 30 fps (frown, forehead smooth)
- Music: audio track of `Eeee.MP4`, trimmed, normalised and faded.

Client feedback on v2 (fast cut)
- "Очень много кадров, рябит будто в глазах" — too many shots, it flickers.
- So v3 is calm: 7 long shots, 0.7 s soft dissolves, no flashes, no whip cuts.

Focus on the forehead (botox was done there)
- A neon bracket ("botox zone") is drawn over the forehead: blurred glow under a
  crisp core, camera-style corners, a dotted edge, a crosshair and inward arrows.
  It gently fades in on the forehead shots, so the eye goes to the wrinkle area in
  "before" and stays on the smooth forehead in "after".
- Two slow pans up the forehead (before: wrinkles coming in, after: smooth).
- Russian captions, quiet and small: ДО / ПОСЛЕ / МОРЩИНЫ / ГЛАДКО / ЗОНА БОТОКСА.
- Grade: "before" flatter and cooler, "after" warmer and brighter (mild, no punch).
- Vertical 720x1280, 30 fps, single output `edit-output/before-after-slow.mp4`.

Pipeline
1. `.github/workflows/edit-video.yml` installs ffmpeg, DejaVu fonts and Pillow,
   runs `scripts/render_edit.py`, uploads the artifact and commits `edit-output/`.
2. The script draws the overlay with Pillow, renders each shot, dissolves the shots
   together with xfade, then muxes the music.
3. Check frames land in `edit-output/frames-slow/` and `render-info.txt` lists
   every shot and the overlay, so timing and alignment can be verified.
