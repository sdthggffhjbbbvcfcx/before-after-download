# Before/After edit brief

Source identification (given by user, to be confirmed against probed durations):
- Style sample: 23 seconds, has music. Expected: Eeee.MP4 (10.6 MB)
- Before: 8 seconds, subject frowns and forehead wrinkles.
- After: 6 seconds, subject frowns and forehead does NOT wrinkle.
- The two numeric files (-2366636756565663964.MP4 2.8 MB, 2681552035757013609.MP4 2.4 MB)
  still need duration probing in the inspection workflow to map before/after definitively.

Pipeline:
1. GitHub Actions inspection (.github/workflows/inspect-videos.yml):
   ffprobe metadata + sample frames + contact sheets for every MP4, uploaded as artifact.
2. Review frames to learn the style sample's structure (intro/text, transitions, pacing, music, grade, aspect ratio).
3. Render edit with ffmpeg on GitHub Actions, extract check frames, review, iterate.
4. Deliver final MP4 as a GitHub Actions artifact for download.

Blocker: GitHub sign-in in the FreeMilk app (Integrations tab) is required before
the repository can be created privately, pushed, and run on GitHub Actions.
