#!/usr/bin/env python3
"""Slow before/after edit that points at the forehead with glowing lines.

Client feedback on the fast cut: "Очень много кадров, рябит будто в глазах"
(too many shots, it flickers in the eyes). So this version is calm:

- only 7 long shots (2.4 to 3.4 s each), soft 0.7 s dissolves, no flashes,
  no whip cuts, no fading from white;
- slow zooms (about 6 %) and two slow pans up the forehead, so the eye can
  rest on the wrinkle area and then on the smooth forehead;
- a neon "botox zone" bracket drawn over the forehead (Pillow: blurred glow
  under a crisp core) that gently fades in, so the attention goes where the
  botox was done;
- a quiet music bed taken from the sample clip's audio track.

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

from PIL import Image, ImageDraw, ImageFilter

ROOT = Path(__file__).resolve().parent.parent
BEFORE = ROOT / "-2366636756565663964.MP4"
AFTER = ROOT / "2681552035757013609.MP4"
MUSIC_SOURCE = ROOT / "Eeee.MP4"
OUT_DIR = ROOT / "edit-output"
FRAMES_DIR = OUT_DIR / "frames-slow"
OUTPUT = OUT_DIR / "before-after-slow.mp4"

W, H, FPS = 720, 1280, 30
DISSOLVE = 0.7

# tag, start s, frames, move, zoom (pan) or z0/z1 (zoom), overlay, caption
SHOTS = [
    dict(tag="B", start=0.60, frames=78, move="zoom", z0=1.00, z1=1.06,
         overlay=False, caption="ДО", label="ЗОНА БОТОКСА"),
    dict(tag="A", start=0.40, frames=78, move="zoom", z0=1.06, z1=1.00,
         overlay=False, caption="ПОСЛЕ"),
    dict(tag="B", start=2.00, frames=102, move="zoom", z0=1.12, z1=1.00,
         overlay=False, caption="МОРЩИНЫ"),
    dict(tag="A", start=1.60, frames=84, move="zoom", z0=1.00, z1=1.12,
         overlay=False, caption="ГЛАДКО"),
    dict(tag="B", start=4.40, frames=90, move="zoom", z0=1.06, z1=1.00,
         overlay=False, caption="ДО"),
    dict(tag="A", start=3.40, frames=84, move="zoom", z0=1.00, z1=1.06,
         overlay=False, caption="ПОСЛЕ"),
]

SPLIT = dict(b_start=2.40, a_start=2.00, frames=72)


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
        "/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf",
        "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf",
    ):
        if Path(candidate).exists():
            return candidate
    try:
        out = subprocess.run(
            ["fc-match", "-f", "%{file}", "DejaVu Sans"],
            capture_output=True, text=True, check=True,
        )
        path = out.stdout.strip()
        if path and Path(path).exists():
            return path
    except Exception:  # noqa: BLE001 - fontconfig may be missing
        pass
    raise SystemExit("No Cyrillic font found (install fonts-dejavu-core)")


def make_overlay(path: Path) -> None:
    """Neon bracket over the forehead: blurred glow under a crisp core."""
    color = (238, 255, 58, 255)
    soft = (238, 255, 58, 170)
    left, top, right, bottom = 84, 170, 636, 492

    crisp = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    glow = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    dc, dg = ImageDraw.Draw(crisp), ImageDraw.Draw(glow)

    def line(points, width):
        dc.line(points, fill=color, width=width, joint="curve")
        dg.line(points, fill=soft, width=width * 3, joint="curve")

    # camera-style corner brackets around the forehead
    arm = 78
    for x, y, dx, dy in ((left, top, 1, 1), (right, top, -1, 1),
                         (left, bottom, 1, -1), (right, bottom, -1, -1)):
        line([(x, y), (x + dx * arm, y)], 4)
        line([(x, y), (x, y + dy * arm)], 4)

    # dotted line along the top edge of the zone
    x = left + 30
    while x < right - 30:
        for draw, radius in ((dc, 3), (dg, 7)):
            draw.ellipse([x - radius, top + 20 - radius,
                          x + radius, top + 20 + radius],
                         fill=color if draw is dc else soft)
        x += 28

    # crosshair over the middle of the forehead
    cx = (left + right) // 2
    cy = top + 62
    line([(cx - 30, cy), (cx + 30, cy)], 4)
    line([(cx, cy - 30), (cx, cy + 30)], 4)

    # stem from the brows up to the crosshair
    line([(cx, bottom - 14), (cx, cy + 28)], 4)

    # inward arrow ticks at the wrinkle line
    for sign in (-1, 1):
        x0 = cx + sign * 168
        line([(x0, 312), (x0 + sign * 30, 312)], 4)
        line([(x0 + sign * 30, 312), (x0 + sign * 18, 301)], 4)
        line([(x0 + sign * 30, 312), (x0 + sign * 18, 323)], 4)

    blurred = glow.filter(ImageFilter.GaussianBlur(10))
    base = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    base.alpha_composite(blurred)
    base.alpha_composite(blurred)
    base.alpha_composite(crisp)
    base.save(path)


def zoom_expr(z0: float, z1: float, frames: int) -> str:
    if z1 >= z0:
        return f"min({z0:.3f}+{z1 - z0:.3f}*on/{frames},{z1:.3f})"
    return f"max({z0:.3f}-{z0 - z1:.3f}*on/{frames},{z1:.3f})"


def grade(tag: str) -> str:
    if tag == "B":
        return ("eq=saturation=0.90:contrast=1.04,"
                "colorbalance=bs=0.05:bm=0.02,")
    return ("eq=saturation=1.12:contrast=1.06:brightness=0.02,"
            "colorbalance=rh=0.03,")


def text_filters(text: str, label: str | None, font: str) -> str:
    out = ""
    if text:
        size = max(40, min(64, int(760 / max(len(text), 1))))
        out += (
            f"drawtext=fontfile={font}:text='{text}':fontcolor=white:fontsize={size}"
            f":borderw=4:bordercolor=black@0.55:x=(w-text_w)/2:y=h*0.865"
            f":alpha='min(1,t/0.5)',"
        )
    if label:
        out += (
            f"drawtext=fontfile={font}:text='{label}':fontcolor=0xEFFF3C"
            f":fontsize=34:bordercolor=black@0.5:borderw=4"
            f":x=(w-text_w)/2:y=h*0.415:alpha='min(1,t/0.5)',"
        )
    return out


def render_shot(src: Path, start: float, spec: dict, font: str, overlay: Path,
                out_path: Path, tmp: Path) -> None:
    frames = spec["frames"]
    length = frames / FPS
    if spec["move"] == "pan":
        base = (
            f"trim=start={start:.3f}:duration={length + 0.2:.3f},"
            f"setpts=PTS-STARTPTS,"
            f"crop=w='iw/{spec['zoom']:.2f}':h='ih/{spec['zoom']:.2f}'"
            f":x='(iw-ow)/2'"
            f":y='(ih-oh)*(0.50-0.42*min(t/{length * 0.85:.3f},1))',"
            f"scale={W}:{H}:flags=lanczos,"
        )
    else:
        base = (
            f"trim=start={start:.3f}:duration={length + 0.2:.3f},"
            f"setpts=PTS-STARTPTS,"
            f"zoompan=z='{zoom_expr(spec['z0'], spec['z1'], frames)}'"
            f":x='iw/2-(iw/zoom/2)':y='ih/2-(ih/zoom/2)'"
            f":d=1:s={W}x{H}:fps={FPS},"
        )

    graph = f"[0:v]{(base + grade(spec['tag'])).rstrip(',')}[base];"
    if spec["overlay"]:
        graph += ("[1:v]format=rgba,fade=t=in:st=0:d=0.6:alpha=1[ov];"
                  "[base][ov]overlay=0:0:format=auto[over];")
        tail = "[over]"
    else:
        tail = "[base]"

    graph += tail + text_filters(spec["caption"], spec.get("label"), font)
    graph += "format=yuv420p"

    graph_file = tmp / f"{out_path.stem}.filter"
    graph_file.write_text(graph, encoding="utf-8")

    cmd = ["ffmpeg", "-y", "-v", "error",
           "-ss", f"{start:.3f}", "-t", f"{length + 0.3:.3f}", "-i", src]
    if spec["overlay"]:
        cmd += ["-loop", "1", "-framerate", FPS, "-i", overlay]
    cmd += ["-filter_complex_script", graph_file, "-an",
            "-c:v", "libx264", "-preset", "veryfast", "-crf", "18",
            "-pix_fmt", "yuv420p", "-r", FPS,
            "-frames:v", frames, out_path]
    run(cmd)


def render_split(b_start: float, a_start: float, frames: int, font: str,
                 out_path: Path, tmp: Path) -> None:
    half = H // 2
    length = frames / FPS + 0.3
    def label(text: str, y: str) -> str:
        return (
            f"drawtext=fontfile={font}:text='{text}':fontcolor=white:fontsize=44"
            f":borderw=4:bordercolor=black@0.55:x=34:y='{y}'"
            f":alpha='min(1,t/0.5)'"
        )
    graph = (
        f"[0:v]trim=start={b_start:.3f}:duration={length:.3f},"
        f"setpts=PTS-STARTPTS,scale={W}:{half}"
        f":force_original_aspect_ratio=increase,crop={W}:{half},setsar=1,"
        f"{grade('B')}{label('ДО', 'h*0.04')}[top];"
        f"[1:v]trim=start={a_start:.3f}:duration={length:.3f},"
        f"setpts=PTS-STARTPTS,scale={W}:{half}"
        f":force_original_aspect_ratio=increase,crop={W}:{half},setsar=1,"
        f"{grade('A')}{label('ПОСЛЕ', 'h*0.04')}[bot];"
        f"[top][bot]vstack=inputs=2,format=yuv420p,fps={FPS}"
    )
    graph_file = tmp / f"{out_path.stem}.filter"
    graph_file.write_text(graph, encoding="utf-8")
    run(["ffmpeg", "-y", "-v", "error", "-i", BEFORE, "-i", AFTER,
         "-filter_complex_script", graph_file, "-an",
         "-c:v", "libx264", "-preset", "veryfast", "-crf", "18",
         "-pix_fmt", "yuv420p", "-r", FPS, "-frames:v", frames, out_path])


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
         f"anullsrc=channel_layout=stereo:sample_rate=44100",
         "-t", f"{total:.3f}", "-c:a", "aac", "-b:a", "192k", music])
    return music, "music: silent (sample clip has no audio track)"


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
    overlay = tmp / "botox-zone.png"
    make_overlay(overlay)

    shot_files: list[Path] = []
    lines: list[str] = []
    for index, spec in enumerate(SHOTS, 1):
        src = BEFORE if spec["tag"] == "B" else AFTER
        length = spec["frames"] / FPS
        src_dur = b_dur if spec["tag"] == "B" else a_dur
        start = min(spec["start"], max(src_dur - length - 0.15, 0.0))
        out = tmp / f"shot_{index:02d}.mp4"
        render_shot(src, start, spec, font, overlay, out, tmp)
        shot_files.append(out)
        lines.append(
            f"shot {index:02d} {spec['tag']} start={start:.2f}s "
            f"frames={spec['frames']} {spec['move']} "
            f"caption={spec['caption']} overlay={spec['overlay']}"
        )

    split = tmp / f"shot_{len(SHOTS) + 1:02d}.mp4"
    render_split(SPLIT["b_start"], SPLIT["a_start"], SPLIT["frames"], font,
                 split, tmp)
    shot_files.append(split)
    lines.append(
        f"shot {len(SHOTS) + 1:02d} split start=B {SPLIT['b_start']:.2f}s "
        f"A {SPLIT['a_start']:.2f}s frames={SPLIT['frames']} caption=ДО/ПОСЛЕ"
    )

    lengths = [s["frames"] / FPS for s in SHOTS] + [SPLIT["frames"] / FPS]
    offsets = []
    elapsed = 0.0
    for length in lengths[:-1]:
        elapsed += length - DISSOLVE
        offsets.append(elapsed)
    total = sum(lengths) - DISSOLVE * (len(lengths) - 1)

    graph = []
    for index in range(len(shot_files)):
        graph.append(f"[{index}:v]fps={FPS},settb=AVTB,format=yuv420p[v{index}];")
    previous = "v0"
    for index, offset in enumerate(offsets, 1):
        out = f"x{index}"
        graph.append(
            f"[{previous}][v{index}]xfade=transition=fade:"
            f"duration={DISSOLVE}:offset={offset:.3f}[{out}];"
        )
        previous = out
    overlay_index = len(shot_files)
    overlay_limit = max(total - 2.7, 0.0)
    graph.append(
        f"[{overlay_index}:v]format=rgba,fade=t=in:st=0:d=0.8:alpha=1[ov];"
        f"[{previous}][ov]overlay=0:0:enable='lt(t,{overlay_limit:.3f})'"
        f":format=auto,format=yuv420p[v]"
    )
    graph_file = tmp / "timeline.filter"
    graph_file.write_text("".join(graph), encoding="utf-8")

    silent = tmp / "silent.mp4"
    cmd = ["ffmpeg", "-y", "-v", "error"]
    for shot in shot_files:
        cmd += ["-i", shot]
    cmd += ["-loop", "1", "-framerate", FPS, "-i", overlay,
            "-filter_complex_script", graph_file,
            "-map", "[v]", "-an",
            "-c:v", "libx264", "-preset", "veryfast", "-crf", "18",
            "-pix_fmt", "yuv420p", "-r", FPS,
            "-t", f"{total:.3f}", "-movflags", "+faststart", silent]
    run(cmd)

    music, music_note = build_music(total, tmp)
    run(["ffmpeg", "-y", "-v", "error", "-i", silent, "-i", music,
         "-map", "0:v", "-map", "1:a", "-c:v", "copy",
         "-c:a", "aac", "-b:a", "192k", "-shortest",
         "-movflags", "+faststart", OUTPUT])

    info_lines = [
        f"output={OUTPUT.name}",
        f"before={BEFORE.name} {b_dur:.2f}s",
        f"after={AFTER.name} {a_dur:.2f}s",
        f"shots={len(shot_files)} dissolve={DISSOLVE}s total={total:.2f}s "
        f"format=slow",
        music_note,
        "overlay: neon botox-zone bracket over the forehead (glow + crisp core)",
        "",
        *lines,
        "",
    ]
    (OUT_DIR / "render-info.txt").write_text("\n".join(info_lines),
                                            encoding="utf-8")

    check_times = {
        "01_zone_before": 1.20,
        "02_zone_after": 3.20,
        "03_pan_before": 5.60,
        "04_pan_after": 8.20,
        "05_before": 10.40,
        "06_after": 12.60,
        "07_split": max(total - 0.6, 0.0),
    }
    for name, moment in check_times.items():
        subprocess.run(
            ["ffmpeg", "-y", "-v", "error", "-ss", f"{moment:.2f}",
             "-i", str(OUTPUT), "-frames:v", "1", "-vf", "scale=540:-1",
             str(FRAMES_DIR / f"{name}.jpg")],
            check=False,
        )
    print(f"Rendered {OUTPUT} ({total:.2f}s, {len(shot_files)} shots)")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
