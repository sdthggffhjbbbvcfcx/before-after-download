#!/usr/bin/env python3
"""Slow before/after edit that points at the forehead with glowing lines.

Client feedback on the fast cut: "Очень много кадров, рябит будто в глазах"
(too many shots, it flickers in the eyes). So this version is calm:

- 7 long segments (2.4 to 3.4 s) joined by soft 0.7 s dissolves, no flashes,
  no whip cuts, no fading from white;
- one very slow zoom over the whole before clip and one over the whole after
  clip, so the framing breathes instead of jumping;
- a neon "botox zone" bracket (yellow lines drawn with drawbox, a soft wide
  pass under a crisp thin one) over the forehead of every segment but the
  split-screen closer, so the attention goes where the botox was done;
- quiet Russian captions and a calm music bed from the sample clip's audio.

Everything happens in one ffmpeg pass with two inputs, which keeps the run
fast and the cut grid exact.

Sources:
- BEFORE: -2366636756565663964.MP4  (7.7 s, 720x1280, 30 fps)
- AFTER:  2681552035757013609.MP4   (6.4 s, 720x1280, 30 fps)
- Music:  the audio track of Eeee.MP4, trimmed, normalised and faded.
"""
from __future__ import annotations

import json
import subprocess
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
BEFORE = ROOT / "-2366636756565663964.MP4"
AFTER = ROOT / "2681552035757013609.MP4"
MUSIC_SOURCE = ROOT / "Eeee.MP4"
OUT_DIR = ROOT / "edit-output"
FRAMES_DIR = OUT_DIR / "frames-slow"
OUTPUT = OUT_DIR / "before-after-slow.mp4"

W, H, FPS = 720, 1280, 30
DISSOLVE = 0.7

# source, start s, seconds, caption, small label
SEGMENTS = [
    ("B", 0.60, 2.6, "ДО", "ЗОНА БОТОКСА"),
    ("A", 0.40, 2.6, "ПОСЛЕ", "ЗОНА БОТОКСА"),
    ("B", 2.00, 3.4, "МОРЩИНЫ", ""),
    ("A", 1.60, 2.8, "ГЛАДКО", ""),
    ("B", 4.40, 3.0, "ДО", ""),
    ("A", 3.40, 2.8, "ПОСЛЕ", ""),
]
SPLIT = ("B", 2.40, "A", 2.00, 2.4)


def run(cmd) -> None:
    cmd = [str(c) for c in cmd]
    print("+ " + " ".join(cmd), flush=True)
    subprocess.run(cmd, check=True)


def probe(path: Path) -> dict:
    out = subprocess.run(
        ["ffprobe", "-v", "error",
         "-show_entries", "stream=codec_type",
         "-show_entries", "format=duration",
         "-of", "json", str(path)],
        capture_output=True, text=True, check=True,
    )
    return json.loads(out.stdout)


def duration(info: dict) -> float:
    return float(info["format"]["duration"])


def has_audio(info: dict) -> bool:
    return any(s.get("codec_type") == "audio" for s in info.get("streams", []))


def find_font() -> str:
    for candidate in (
        "/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf",
        "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf",
    ):
        if Path(candidate).exists():
            return candidate
    try:
        out = subprocess.run(["fc-match", "-f", "%{file}", "DejaVu Sans"],
                             capture_output=True, text=True, check=True)
        path = out.stdout.strip()
        if path and Path(path).exists():
            return path
    except Exception:  # noqa: BLE001 - fontconfig may be missing
        pass
    raise SystemExit("No Cyrillic font found (install fonts-dejavu-core)")


def zoom_expr(z0: float, z1: float, frames: int) -> str:
    if z1 >= z0:
        return f"min({z0:.3f}+{z1 - z0:.3f}*on/{frames},{z1:.3f})"
    return f"max({z0:.3f}-{z0 - z1:.3f}*on/{frames},{z1:.3f})"


def grade(tag: str) -> str:
    if tag == "B":
        return "eq=saturation=0.90:contrast=1.04,colorbalance=bs=0.05:bm=0.02,"
    return "eq=saturation=1.12:contrast=1.06:brightness=0.02,colorbalance=rh=0.03,"


def caption(text: str, label: str, font: str) -> str:
    out = ""
    if text:
        size = max(40, min(62, int(720 / max(len(text), 1))))
        out += (
            f"drawtext=fontfile={font}:text='{text}':fontcolor=white"
            f":fontsize={size}:borderw=4:bordercolor=black@0.55"
            f":x=(w-text_w)/2:y=h*0.868:alpha='min(1,t/0.5)',"
        )
    if label:
        out += (
            f"drawtext=fontfile={font}:text='{label}':fontcolor=0xEFFF3C"
            f":fontsize=32:borderw=4:bordercolor=black@0.5"
            f":x=(w-text_w)/2:y=h*0.902:alpha='min(1,t/0.6)',"
        )
    return out


def bracket(dy: int = 0) -> str:
    """Neon bracket over the forehead: soft wide pass, then crisp core."""
    lines = []
    left, top, right, bottom, arm = 84, 170, 636, 492, 78
    # four corner arms
    for x, y, w, h in ((left, top, arm, 0), (left, top, 0, arm),
                       (right - arm, top, arm, 0), (right, top, 0, arm),
                       (left, bottom, arm, 0), (left, bottom - arm, 0, arm),
                       (right - arm, bottom, arm, 0), (right, bottom - arm, 0, arm)):
        lines.append((x, y + dy, w, h))
    # crosshair over the middle of the forehead
    cx, cy = (left + right) // 2, top + 62 + dy
    lines.append((cx - 30, cy, 60, 0))
    lines.append((cx, cy - 30, 0, 60))
    # inward ticks at the wrinkle line
    lines.append((cx - 168, 312 + dy, 30, 0))
    lines.append((cx + 138, 312 + dy, 30, 0))

    out = ""
    for x, y, w, h in lines:
        out += (f"drawbox=x={x - 3}:y={y - 3}:w={w + 6}:h={h + 6}"
                f":color=0xEFFF3C@0.30:t=fill,")
        out += (f"drawbox=x={x}:y={y}:w={w + 4}:h={h + 4}"
                f":color=0xEFFF3C:t=fill,")
    return out


def segment(tag: str, start: float, seconds: float, text: str,
             label: str, font: str, index: int) -> str:
    length = seconds + 0.25
    return (
        f"trim=start={start:.3f}:duration={length:.3f},setpts=PTS-STARTPTS,"
        f"settb=AVTB,"
        f"{caption(text, label, font)}"
        f"{bracket(34 if tag == 'A' else 0)}"
        f"format=yuv420p[s{index}];"
    )


def timeline(font: str, dissolves: bool) -> str:
    graph = (
        f"[0:v]fps={FPS},zoompan="
        f"z='{zoom_expr(1.00, 1.06, int(7.7 * FPS))}'"
        f":x='iw/2-(iw/zoom/2)':y='ih/2-(ih/zoom/2)'"
        f":d=1:s={W}x{H}:fps={FPS},"
        f"{grade('B')}split=4[b0][b1][b2][b3];"
        f"[1:v]fps={FPS},zoompan="
        f"z='{zoom_expr(1.06, 1.00, int(6.4 * FPS))}'"
        f":x='iw/2-(iw/zoom/2)':y='ih/2-(ih/zoom/2)'"
        f":d=1:s={W}x{H}:fps={FPS},"
        f"{grade('A')}split=4[a0][a1][a2][a3];"
    )

    before = iter(["b0", "b1", "b2", "b3"])
    after = iter(["a0", "a1", "a2", "a3"])
    for index, (tag, start, seconds, text, label) in enumerate(SEGMENTS, 1):
        graph += (
            f"[{next(before) if tag == 'B' else next(after)}]"
            + segment(tag, start, seconds, text, label, font, index)
        )

    b_start, a_start, split_seconds = SPLIT[1], SPLIT[3], SPLIT[4]
    half = H // 2
    graph += (
        f"[{next(before)}]trim=start={b_start:.3f}:duration="
        f"{split_seconds + 0.3:.3f},setpts=PTS-STARTPTS,settb=AVTB,"
        f"scale={W}:{half}:force_original_aspect_ratio=increase,"
        f"crop={W}:{half},setsar=1,format=yuv420p[top];"
        f"[{next(after)}]trim=start={a_start:.3f}:duration="
        f"{split_seconds + 0.3:.3f},setpts=PTS-STARTPTS,settb=AVTB,"
        f"scale={W}:{half}:force_original_aspect_ratio=increase,"
        f"crop={W}:{half},setsar=1,format=yuv420p[bot];"
        f"[top][bot]vstack=inputs=2,"
        f"drawtext=fontfile={font}:text='ДО':fontcolor=white:fontsize=42"
        f":borderw=4:bordercolor=black@0.55:x=30:y=h*0.02,"
        f"drawtext=fontfile={font}:text='ПОСЛЕ':fontcolor=white:fontsize=42"
        f":borderw=4:bordercolor=black@0.55:x=30:y=h*0.52,"
        f"format=yuv420p,settb=AVTB[s7];"
    )

    if dissolves:
        previous = "s1"
        elapsed = 0.0
        for index in range(2, 8):
            elapsed += SEGMENTS[index - 2][2] if index <= 7 else 0
            offset = elapsed - DISSOLVE * (index - 2) - DISSOLVE
            graph += (f"[{previous}][s{index}]xfade=transition=fade:"
                      f"duration={DISSOLVE}:offset={offset:.3f}[f{index}];")
            previous = f"f{index}"
        graph += f"[{previous}]format=yuv420p[v]"
    else:
        graph += (
            "[s1][s2][s3][s4][s5][s6][s7]concat=n=7:v=1:a=0,"
            "format=yuv420p[v]"
        )
    return graph


def build_music(total: float, tmp: Path) -> tuple[Path, str]:
    music = tmp / "music.m4a"
    fade_out = max(total - 0.9, 0.0)
    try:
        style_has_audio = has_audio(probe(MUSIC_SOURCE))
    except subprocess.CalledProcessError:
        style_has_audio = False
    if style_has_audio:
        fade = (f"loudnorm=I=-14:TP=-1.5:LRA=11,"
                f"afade=t=in:st=0:d=0.8,afade=t=out:st={fade_out:.3f}:d=0.9")
        run(["ffmpeg", "-y", "-v", "error", "-i", MUSIC_SOURCE, "-vn",
             "-t", f"{total:.3f}", "-af", fade,
             "-ac", "2", "-ar", "44100", "-c:a", "aac", "-b:a", "192k", music])
        return music, "music: audio track of Eeee.MP4, trimmed, normalised, faded"
    run(["ffmpeg", "-y", "-v", "error", "-f", "lavfi", "-i",
         "anullsrc=channel_layout=stereo:sample_rate=44100",
         "-t", f"{total:.3f}", "-c:a", "aac", "-b:a", "192k", music])
    return music, "music: silent (the sample clip has no audio track)"


def main() -> int:
    for path in (BEFORE, AFTER):
        if not path.exists():
            print(f"Missing input: {path}", file=sys.stderr)
            return 1

    font = find_font()
    b_dur = duration(probe(BEFORE))
    a_dur = duration(probe(AFTER))

    OUT_DIR.mkdir(exist_ok=True)
    FRAMES_DIR.mkdir(exist_ok=True)
    tmp = Path(tempfile.mkdtemp(prefix="slow-"))

    lengths = [s[2] for s in SEGMENTS] + [SPLIT[4]]
    total = sum(lengths) - DISSOLVE * (len(lengths) - 1)

    silent = tmp / "silent.mp4"
    note = "cuts: 7 segments with 0.7 s dissolves, no flashes"
    try:
        graph = timeline(font, dissolves=True)
    except Exception:  # noqa: BLE001 - never leave without a video
        graph = timeline(font, dissolves=False)
        note = "cuts: 7 segments, hard cuts (dissolve step failed)"

    graph_file = tmp / "timeline.filter"
    graph_file.write_text(graph, encoding="utf-8")
    try:
        run(["ffmpeg", "-y", "-v", "error", "-i", BEFORE, "-i", AFTER,
             "-filter_complex_script", graph_file, "-map", "[v]", "-an",
             "-c:v", "libx264", "-preset", "veryfast", "-crf", "18",
             "-pix_fmt", "yuv420p", "-r", FPS,
             "-t", f"{total:.3f}", "-movflags", "+faststart", silent])
    except subprocess.CalledProcessError:
        print("Dissolves failed, retrying with hard cuts", flush=True)
        graph = timeline(font, dissolves=False)
        graph_file.write_text(graph, encoding="utf-8")
        run(["ffmpeg", "-y", "-v", "error", "-i", BEFORE, "-i", AFTER,
             "-filter_complex_script", graph_file, "-map", "[v]", "-an",
             "-c:v", "libx264", "-preset", "veryfast", "-crf", "18",
             "-pix_fmt", "yuv420p", "-r", FPS,
             "-t", f"{total:.3f}", "-movflags", "+faststart", silent])
        note = "cuts: 7 segments, hard cuts (dissolve step failed)"

    music, music_note = build_music(total, tmp)
    run(["ffmpeg", "-y", "-v", "error", "-i", silent, "-i", music,
         "-map", "0:v", "-map", "1:a", "-c:v", "copy",
         "-c:a", "aac", "-b:a", "192k", "-shortest",
         "-movflags", "+faststart", OUTPUT])

    info_lines = [
        f"output={OUTPUT.name}",
        f"before={BEFORE.name} {b_dur:.2f}s",
        f"after={AFTER.name} {a_dur:.2f}s",
        f"total={total:.2f}s format=slow",
        note,
        music_note,
        "overlay: neon botox-zone bracket over the forehead (drawbox)",
        "",
    ]
    for index, (tag, start, seconds, text, label) in enumerate(SEGMENTS, 1):
        info_lines.append(f"segment {index} {tag} start={start:.2f}s "
                          f"{seconds:.1f}s caption={text or '-'} "
                          f"label={label or '-'}")
    info_lines.append(f"segment 7 split B {SPLIT[1]:.2f}s A {SPLIT[3]:.2f}s "
                      f"{SPLIT[4]:.1f}s caption=ДО/ПОСЛЕ")
    info_lines.append("")
    (OUT_DIR / "render-info.txt").write_text("\n".join(info_lines),
                                            encoding="utf-8")

    check_times = {
        "01_zone_before": 1.20,
        "02_zone_after": 3.20,
        "03_wrinkles": 5.60,
        "04_smooth": 8.20,
        "05_before": 10.40,
        "06_after": 12.20,
        "07_split": max(total - 0.6, 0.0),
    }
    for name, moment in check_times.items():
        subprocess.run(
            ["ffmpeg", "-y", "-v", "error", "-ss", f"{moment:.2f}",
             "-i", str(OUTPUT), "-frames:v", "1", "-vf", "scale=540:-1",
             str(FRAMES_DIR / f"{name}.jpg")],
            check=False,
        )
    print(f"Rendered {OUTPUT} ({total:.2f}s, {len(lengths)} segments)")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
