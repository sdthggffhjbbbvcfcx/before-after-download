#!/usr/bin/env python3
"""Render the before/after edit in the style sample's manner.

Confirmed mapping (from ffprobe durations + visual frames + user description):
- BEFORE: -2366636756565663964.MP4  (7.7s, frowns, forehead wrinkles)
- AFTER:  2681552035757013609.MP4  (6.4s, frowns, forehead stays smooth)
- STYLE:  Eeee.MP4                 (23.1s, vertical montage, has music)

Edit: full before clip -> 0.5s fade transition -> full after clip (opening
2s of the after clip in black & white, like the sample's B&W shots),
mildly enhanced colour on the after clip, music taken from the style
sample trimmed to the edit length with fade in/out.
"""
import json
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
BEFORE = ROOT / "-2366636756565663964.MP4"
AFTER = ROOT / "2681552035757013609.MP4"
STYLE = ROOT / "Eeee.MP4"
OUT_DIR = ROOT / "edit-output"
FRAMES_DIR = OUT_DIR / "frames"
OUTPUT = OUT_DIR / "before-after-edit.mp4"
TRANSITION = 0.5
GRAY_SECONDS = 2.0


def probe(path: Path) -> dict:
    out = subprocess.run(
        ["ffprobe", "-v", "error", "-show_entries",
         "stream=codec_type,width,height", "-show_entries", "format=duration",
         "-of", "json", str(path)],
        capture_output=True, text=True, check=True,
    )
    return json.loads(out.stdout)


def duration(info: dict) -> float:
    return float(info["format"]["duration"])


def has_audio(info: dict) -> bool:
    return any(s.get("codec_type") == "audio" for s in info.get("streams", []))


def main() -> int:
    for p in (BEFORE, AFTER, STYLE):
        if not p.exists():
            print(f"Missing input: {p}", file=sys.stderr)
            return 1

    b_info, a_info, s_info = probe(BEFORE), probe(AFTER), probe(STYLE)
    b_dur, a_dur = duration(b_info), duration(a_info)
    style_audio = has_audio(s_info)
    offset = max(b_dur - TRANSITION, 0.0)
    total = b_dur + a_dur - TRANSITION
    fade_out_start = max(total - 0.8, 0.0)

    # --- Build filter graph -------------------------------------------------
    # Before: natural, very slightly muted. After: brighter/more saturated/sharper,
    # first GRAY_SECONDS in black & white (mirrors the sample's B&W shots).
    fc = (
        "[0:v]fps=30,scale=720:1280:flags=lanczos,"
        "eq=saturation=0.94:contrast=1.03,setpts=PTS-STARTPTS,fps=30,settb=AVTB[b];"
        "[1:v]fps=30,scale=720:1280:flags=lanczos,"
        "eq=saturation=1.14:contrast=1.06:brightness=0.02,"
        "unsharp=5:5:0.7:5:5:0.0,setpts=PTS-STARTPTS[av];"
        "[av]split=2[ag][ac];"
        f"[ag]trim=end={GRAY_SECONDS},setpts=PTS-STARTPTS,hue=s=0,eq=contrast=1.06[agray];"
        f"[ac]trim=start={GRAY_SECONDS},setpts=PTS-STARTPTS[acolor];"
        "[agray][acolor]concat=n=2:v=1:a=0,fps=30,settb=AVTB[a];"
        f"[b][a]xfade=transition=fade:duration={TRANSITION}:offset={offset},"
        f"fade=t=in:st=0:d=0.5,fade=t=out:st={fade_out_start}:d=0.8[v]"
    )

    cmd = ["ffmpeg", "-y",
           "-i", str(BEFORE), "-i", str(AFTER), "-i", str(STYLE)]
    if style_audio:
        fc += (
            f";[2:a]atrim=0:{total},asetpts=PTS-STARTPTS,"
            f"afade=t=in:st=0:d=0.8,afade=t=out:st={fade_out_start}:d=0.8[audio]"
        )
    else:
        cmd += ["-f", "lavfi", "-i", f"anullsrc=channel_layout=stereo:sample_rate=44100"]
        fc += f";[3:a]atrim=0:{total},asetpts=PTS-STARTPTS[audio]"

    cmd += [
        "-filter_complex", fc,
        "-map", "[v]", "-map", "[audio]",
        "-c:v", "libx264", "-preset", "medium", "-crf", "18",
        "-pix_fmt", "yuv420p", "-r", "30",
        "-c:a", "aac", "-b:a", "160k", "-ar", "44100",
        "-movflags", "+faststart",
        "-t", f"{total:.2f}",
        str(OUTPUT),
    ]

    OUT_DIR.mkdir(parents=True, exist_ok=True)
    FRAMES_DIR.mkdir(parents=True, exist_ok=True)
    print("Running:", " ".join(cmd))
    subprocess.run(cmd, check=True)

    info_lines = [
        f"before={BEFORE.name} duration={b_dur:.2f}s",
        f"after={AFTER.name} duration={a_dur:.2f}s",
        f"style={STYLE.name} duration={duration(s_info):.2f}s audio={style_audio}",
        f"transition={TRANSITION}s offset={offset:.2f}s gray_after={GRAY_SECONDS}s total={total:.2f}s",
        "command: " + " ".join(cmd),
        "",
    ]
    (OUT_DIR / "render-info.txt").write_text("\n".join(info_lines), encoding="utf-8")

    # --- Check frames spread across the timeline ----------------------------
    check_times = {
        "01_before_start": 1.0,
        "02_before_wrinkle": min(3.5, b_dur - 0.5),
        "03_transition": offset + TRANSITION / 2,
        "04_after_gray": offset + TRANSITION + 0.5,
        "05_after_color": min(offset + TRANSITION + GRAY_SECONDS + 1.5, total - 0.6),
        "06_end": max(total - 0.4, 0.0),
    }
    for name, t in check_times.items():
        subprocess.run(
            ["ffmpeg", "-y", "-v", "error", "-ss", f"{t:.2f}", "-i", str(OUTPUT),
             "-frames:v", "1", "-vf", "scale=540:-1", str(FRAMES_DIR / f"{name}.jpg")],
            check=False,
        )
    print(f"Rendered {OUTPUT} ({total:.2f}s)")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
