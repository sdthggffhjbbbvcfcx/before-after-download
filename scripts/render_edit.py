#!/usr/bin/env python3
"""Fast, rhythmic before/after edit with Russian captions.

Sources:
- BEFORE: -2366636756565663964.MP4  (7.7 s, 720x1280, 30 fps) frown + wrinkles
- AFTER:  2681552035757013609.MP4  (6.4 s, 720x1280, 30 fps) frown, smooth
- Music:  the audio track of Eeee.MP4 when it has one, otherwise a synthesized
          120 BPM beat bed. The sample clip's look is NOT copied at all.

Rhythm: 120 BPM at 30 fps -> 1 beat = 15 frames, 1/8 note = 8 frames.
Every shot is rendered on its own with an exact frame count and the shots are
concatenated, so every cut lands exactly on the beat grid. Cuts get a zoom
punch (in or out), the "after" reveals a short flash from white, and short
Russian captions slide in on the cut.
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
FRAMES_DIR = OUT_DIR / "frames"
OUTPUT = OUT_DIR / "before-after-rhythm.mp4"

W, H, FPS = 720, 1280, 30

# (source, start s, frames, zoom mode, zoom end, caption, caption place, flash)
SHOTS = [
    # hook
    ("B", 0.80, 20, "in", 1.22, "ДО", "top", True),
    ("A", 0.40, 25, "out", 1.30, "ПОСЛЕ", "top", True),
    # build, 12-frame cuts
    ("B", 2.40, 12, "in", 1.20, "МОРЩИНЫ", "bottom", False),
    ("A", 1.80, 12, "out", 1.22, "ГЛАДКО", "bottom", True),
    ("B", 4.40, 12, "in", 1.26, "", None, False),
    ("A", 3.20, 12, "out", 1.28, "", None, False),
    ("B", 5.60, 12, "in", 1.24, "ДО", "top", False),
    ("A", 1.00, 12, "out", 1.26, "ПОСЛЕ", "top", True),
    # build, 10-frame cuts
    ("B", 3.20, 10, "in", 1.22, "", None, False),
    ("A", 4.40, 10, "out", 1.24, "", None, False),
    ("B", 6.40, 10, "in", 1.28, "ЛОБ", "bottom", False),
    ("A", 0.20, 10, "out", 1.30, "", None, True),
    # build, 8-frame cuts
    ("B", 1.40, 8, "in", 1.16, "", None, False),
    ("A", 5.20, 8, "out", 1.18, "", None, False),
    ("B", 2.00, 8, "in", 1.24, "", None, False),
    ("A", 2.60, 8, "out", 1.26, "", None, False),
    ("B", 6.90, 8, "in", 1.30, "ДО", "top", False),
    ("A", 0.80, 8, "out", 1.32, "", None, True),
    ("B", 4.00, 8, "in", 1.20, "", None, False),
    ("A", 3.60, 8, "out", 1.24, "ПОСЛЕ", "top", True),
    # payoff
    ("A", 3.00, 30, "in", 1.14, "БЕЗ МОРЩИН", "bottom", True),
    ("B", 1.00, 20, "out", 1.20, "ДО", "top", False),
    ("A", 0.10, 40, "out", 1.16, "ПОСЛЕ", "top", True),
    ("A", 5.20, 20, "in", 1.10, "РЕЗУЛЬТАТ", "bottom", False),
]

# Split-screen closer: before on top, after at the bottom.
OUTRO = {"b_start": 2.0, "a_start": 2.4, "frames": 60}


def run(cmd) -> None:
    cmd = [str(c) for c in cmd]
    print("+ " + " ".join(cmd), flush=True)
    subprocess.run(cmd, check=True)


def probe(path: Path) -> dict:
    out = subprocess.run(
        ["ffprobe", "-v", "error",
         "-show_entries", "stream=codec_type,width,height",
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
        "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf",
        "/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf",
    ):
        if Path(candidate).exists():
            return candidate
    try:
        out = subprocess.run(
            ["fc-match", "-f", "%{file}", "DejaVu Sans:style=Bold"],
            capture_output=True, text=True, check=True,
        )
        path = out.stdout.strip()
        if path and Path(path).exists():
            return path
    except Exception:  # noqa: BLE001 - fontconfig may be missing
        pass
    raise SystemExit("No Cyrillic font found (install fonts-dejavu-core)")


def caption_size(text: str) -> int:
    # DejaVu Bold uppercase Cyrillic is wide (~0.7 em per glyph), so the size is
    # chosen to keep the longest caption inside the frame instead of guessing.
    return max(66, min(108, int(880 / max(len(text), 1))))


def caption_filter(text: str, place: str | None, font: str) -> str:
    if not text or not place:
        return ""
    size = caption_size(text)
    if place == "top":
        anchor, slide = "h*0.062", "28"
    else:
        anchor, slide = "h*0.795", "-28"
    return (
        f"drawtext=fontfile={font}:text='{text}':fontcolor=white:fontsize={size}"
        f":borderw=7:bordercolor=black@0.65"
        f":shadowx=0:shadowy=6:shadowcolor=black@0.35"
        f":x=(w-text_w)/2:y='{anchor}+{slide}*max(0,1-t/0.14)'"
        f":alpha='min(1,t/0.07)',"
    )


def zoom_expr(mode: str, end: float, frames: int) -> str:
    if mode == "in":
        return f"min(1+{end - 1:.4f}*on/{frames},{end:.4f})"
    if mode == "out":
        return f"max({end:.4f}-{end - 1:.4f}*on/{frames},1)"
    return "1"


def grade_filter(tag: str) -> str:
    if tag == "B":
        # flatter, cooler, softer: the "before" has to look less appealing
        return (
            "eq=saturation=0.88:contrast=1.08:brightness=-0.015,"
            "colorbalance=bs=0.06:bm=0.02,vignette,"
        )
    # brighter, warmer, punchier skin
    return (
        "eq=saturation=1.20:contrast=1.10:brightness=0.03,"
        "colorbalance=rh=0.035:bh=-0.02,"
        "unsharp=5:5:0.8:5:5:0.0,"
    )


def render_shot(src: Path, start: float, frames: int, mode: str, z_end: float,
                text: str, place: str | None, flash: bool, font: str,
                out_path: Path, tmp: Path) -> None:
    length = frames / FPS
    graph = (
        f"zoompan=z='{zoom_expr(mode, z_end, frames)}'"
        f":x='iw/2-(iw/zoom/2)':y='ih/2-(ih/zoom/2)'"
        f":d=1:s={W}x{H}:fps={FPS},"
        + grade_filter("B" if src == BEFORE else "A")
        + caption_filter(text, place, font)
        + "format=yuv420p"
    )
    if flash:
        graph += ",fade=t=in:st=0:d=0.06:color=white"
    graph_file = tmp / f"{out_path.stem}.filter"
    graph_file.write_text(graph, encoding="utf-8")
    run(["ffmpeg", "-y", "-v", "error",
         "-ss", f"{start:.3f}", "-t", f"{length + 0.4:.3f}", "-i", src,
         "-filter_complex_script", graph_file, "-an",
         "-c:v", "libx264", "-preset", "veryfast", "-crf", "18",
         "-pix_fmt", "yuv420p", "-r", FPS,
         "-frames:v", frames, out_path])


def render_outro(b_start: float, a_start: float, frames: int, font: str,
                 out_path: Path, tmp: Path) -> None:
    half = H // 2
    length = frames / FPS + 0.4
    label = (
        "drawtext=fontfile={f}:text='{t}':fontcolor=white:fontsize=64"
        ":borderw=6:bordercolor=black@0.6:x=(w-text_w)/2:y='{y}'"
        ":alpha='min(1,t/0.1)'"
    )
    graph = (
        f"[0:v]trim=start={b_start:.3f}:duration={length:.3f},setpts=PTS-STARTPTS,"
        f"scale={W}:{half}:force_original_aspect_ratio=increase,"
        f"crop={W}:{half},setsar=1,"
        f"eq=saturation=0.90:contrast=1.06[top];"
        f"[1:v]trim=start={a_start:.3f}:duration={length:.3f},setpts=PTS-STARTPTS,"
        f"scale={W}:{half}:force_original_aspect_ratio=increase,"
        f"crop={W}:{half},setsar=1,"
        f"eq=saturation=1.18:contrast=1.08:brightness=0.02[bot];"
        f"[top][bot]vstack=inputs=2,"
        + label.format(f=font, t="ДО", y="h*0.035") + ","
        + label.format(f=font, t="ПОСЛЕ", y="h*0.535") + ","
        + f"format=yuv420p,fps={FPS}"
    )
    graph_file = tmp / f"{out_path.stem}.filter"
    graph_file.write_text(graph, encoding="utf-8")
    run(["ffmpeg", "-y", "-v", "error", "-i", BEFORE, "-i", AFTER,
         "-filter_complex_script", graph_file, "-an",
         "-c:v", "libx264", "-preset", "veryfast", "-crf", "18",
         "-pix_fmt", "yuv420p", "-r", FPS,
         "-frames:v", frames, out_path])


def build_music(total: float, tmp: Path) -> tuple[Path, str]:
    music = tmp / "music.m4a"
    fade_out = max(total - 0.9, 0.0)
    if MUSIC_SOURCE.exists():
        try:
            style_has_audio = has_audio(probe(MUSIC_SOURCE))
        except subprocess.CalledProcessError:
            style_has_audio = False
    else:
        style_has_audio = False

    if style_has_audio:
        graph = (
            f"loudnorm=I=-14:TP=-1.5:LRA=11,"
            f"afade=t=in:st=0:d=0.5,afade=t=out:st={fade_out:.3f}:d=0.9"
        )
        run(["ffmpeg", "-y", "-v", "error", "-i", MUSIC_SOURCE, "-vn",
             "-t", f"{total:.3f}", "-af", graph,
             "-ac", "2", "-ar", "44100", "-c:a", "aac", "-b:a", "192k", music])
        return music, "music: audio track of Eeee.MP4, trimmed, normalised, faded"

    graph_file = tmp / "beat.filter"
    graph_file.write_text(
        f"aevalsrc=0.85*sin(2*PI*62*t)*exp(-13*mod(t,0.5)):s=44100:d={total:.3f}[kick];"
        f"anoisesrc=color=white:amplitude=0.25:duration={total:.3f}:sample_rate=44100,"
        f"highpass=f=7500,volume='0.9*exp(-38*mod(t,0.25))':eval=frame[hat];"
        f"[kick][hat]amix=inputs=2:normalize=0,alimiter=limit=0.9,"
        f"afade=t=in:st=0:d=0.3,afade=t=out:st={fade_out:.3f}:d=0.9[out]",
        encoding="utf-8",
    )
    run(["ffmpeg", "-y", "-v", "error", "-filter_complex_script", graph_file,
         "-map", "[out]", "-ac", "2", "-ar", "44100",
         "-c:a", "aac", "-b:a", "192k", music])
    return music, "music: synthesized 120 BPM beat bed (sample clip has no audio)"


def main() -> int:
    for path in (BEFORE, AFTER):
        if not path.exists():
            print(f"Missing input: {path}", file=sys.stderr)
            return 1

    font = find_font()
    b_info, a_info = probe(BEFORE), probe(AFTER)
    b_dur, a_dur = duration(b_info), duration(a_info)

    OUT_DIR.mkdir(exist_ok=True)
    FRAMES_DIR.mkdir(exist_ok=True)
    tmp = Path(tempfile.mkdtemp(prefix="edit-"))

    shot_files: list[Path] = []
    shot_lines: list[str] = []
    for index, (tag, start, frames, mode, z_end, text, place, flash) in enumerate(SHOTS, 1):
        src = BEFORE if tag == "B" else AFTER
        src_dur = b_dur if tag == "B" else a_dur
        start = min(start, max(src_dur - frames / FPS - 0.25, 0.0))
        out = tmp / f"shot_{index:02d}.mp4"
        render_shot(src, start, frames, mode, z_end, text, place, flash, font, out, tmp)
        shot_files.append(out)
        shot_lines.append(
            f"shot {index:02d} {tag} start={start:.2f}s frames={frames} "
            f"zoom={mode}->{z_end:.2f} caption={text or '-'}"
        )

    outro = tmp / f"shot_{len(SHOTS) + 1:02d}.mp4"
    render_outro(OUTRO["b_start"], OUTRO["a_start"], OUTRO["frames"], font, outro, tmp)
    shot_files.append(outro)
    shot_lines.append(
        f"shot {len(SHOTS) + 1:02d} split start=B {OUTRO['b_start']:.2f}s "
        f"A {OUTRO['a_start']:.2f}s frames={OUTRO['frames']} caption=ДО/ПОСЛЕ"
    )

    total_frames = sum(s[2] for s in SHOTS) + OUTRO["frames"]
    total = total_frames / FPS

    concat_list = tmp / "concat.txt"
    concat_list.write_text(
        "".join(f"file '{p}'\n" for p in shot_files), encoding="utf-8",
    )
    silent = tmp / "silent.mp4"
    run(["ffmpeg", "-y", "-v", "error", "-f", "concat", "-safe", "0",
         "-i", concat_list, "-c:v", "libx264", "-preset", "veryfast",
         "-crf", "19", "-pix_fmt", "yuv420p", "-r", FPS, "-an", silent])

    music, music_note = build_music(total, tmp)
    run(["ffmpeg", "-y", "-v", "error", "-i", silent, "-i", music,
         "-map", "0:v", "-map", "1:a", "-c:v", "copy",
         "-c:a", "aac", "-b:a", "192k", "-shortest",
         "-movflags", "+faststart", OUTPUT])

    info_lines = [
        f"output={OUTPUT.name}",
        f"before={BEFORE.name} {b_dur:.2f}s",
        f"after={AFTER.name} {a_dur:.2f}s",
        f"cuts={len(shot_files)} total_frames={total_frames} total={total:.2f}s "
        f"rhythm=120bpm (15 frames/beat)",
        music_note,
        "",
        *shot_lines,
        "",
    ]
    (OUT_DIR / "render-info.txt").write_text("\n".join(info_lines), encoding="utf-8")

    check_times = {
        "01_hook": 0.30,
        "02_reveal": 1.40,
        "03_captions": 2.60,
        "04_rapid": 4.20,
        "05_payoff": 6.00,
        "06_result": 8.20,
        "07_build": 10.40,
        "08_outro": max(total - 0.35, 0.0),
    }
    for name, moment in check_times.items():
        subprocess.run(
            ["ffmpeg", "-y", "-v", "error", "-ss", f"{moment:.2f}", "-i", str(OUTPUT),
             "-frames:v", "1", "-vf", "scale=540:-1", str(FRAMES_DIR / f"{name}.jpg")],
            check=False,
        )
    print(f"Rendered {OUTPUT} ({total:.2f}s, {len(shot_files)} cuts)")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
