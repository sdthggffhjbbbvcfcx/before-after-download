# Before/After edit brief — v2 (fast rhythm, Russian captions)

Inputs
- Before: `-2366636756565663964.MP4` — 7.7 s, 720x1280, 30 fps (frown, forehead wrinkles)
- After: `2681552035757013609.MP4` — 6.4 s, 720x1280, 30 fps (frown, forehead smooth)
- Music: audio track of `Eeee.MP4` when it has one, otherwise a synthesized
  120 BPM beat bed. The sample clip's look/edit is NOT copied.

Style requested by the user (v2)
- Forget the style sample's edit: no B&W opening, no long fades.
- Fast, rhythmic cutting: cuts on a 120 BPM grid (15 frames per beat,
  8-frame 1/8-note cuts, 8 to 40 frames per shot).
- Zoom punches on every cut: fast zoom in and zoom out, up to ~1.3x.
- Russian captions, short and uppercase: ДО / ПОСЛЕ / МОРЩИНЫ / ГЛАДКО /
  ЛОБ / БЕЗ МОРЩИН / РЕЗУЛЬТАТ, plus a split-screen ДО/ПОСЛЕ closer.
- Short flash from white on the "after" reveals.
- Grade: "before" flatter, cooler and vignetted; "after" brighter, warmer,
  more saturated, sharpened, so the reveal reads instantly.
- Vertical 720x1280, 30 fps, single output `edit-output/before-after-rhythm.mp4`.

Pipeline
1. `.github/workflows/edit-video.yml` installs ffmpeg + DejaVu fonts, runs
   `scripts/render_edit.py`, commits `edit-output/` and uploads it as artifact.
2. Each shot is rendered separately with an exact frame count (zoompan punch +
   grade + caption + flash), then concatenated, then muxed with the music.
3. Check frames land in `edit-output/frames/` and `render-info.txt` lists every
   cut, so the timing and the Cyrillic captions can be verified.
