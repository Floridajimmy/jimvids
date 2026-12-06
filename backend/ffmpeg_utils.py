"""FFmpeg helpers for JimVids: stitching, music ducking, captions, 9:16 crops."""

from __future__ import annotations

import json
import logging
import subprocess
from pathlib import Path

logger = logging.getLogger("jimvids.ffmpeg")


class FFmpegError(RuntimeError):
    pass


def _run(cmd: list[str], timeout: int = 600, cwd: Path | None = None) -> None:
    res = subprocess.run(cmd, capture_output=True, text=True, timeout=timeout, cwd=str(cwd) if cwd else None)
    if res.returncode != 0:
        raise FFmpegError((res.stderr or "ffmpeg failed")[-3000:])


def has_audio_stream(path: Path) -> bool:
    try:
        cmd = ["ffprobe", "-v", "error", "-show_streams", "-select_streams", "a", "-of", "json", str(path)]
        res = subprocess.run(cmd, capture_output=True, text=True, timeout=30)
        return len(json.loads(res.stdout).get("streams", [])) > 0
    except Exception:
        return False


def get_media_duration(path: Path) -> float:
    try:
        cmd = [
            "ffprobe",
            "-v",
            "error",
            "-show_entries",
            "format=duration",
            "-of",
            "json",
            str(path),
        ]
        res = subprocess.run(cmd, capture_output=True, text=True, timeout=30)
        data = json.loads(res.stdout)
        return float(data.get("format", {}).get("duration", 0.0))
    except Exception as exc:
        logger.warning("ffprobe failed on %s: %s", path, exc)
        return 0.0


def ffmpeg_available() -> tuple[bool, str]:
    try:
        res = subprocess.run(["ffmpeg", "-version"], capture_output=True, text=True, timeout=10)
        return (res.returncode == 0, res.stdout.splitlines()[0] if res.stdout else "ffmpeg ok")
    except Exception as exc:
        return False, str(exc)


def merge_scene_av(
    video_path: Path,
    audio_path: Path,
    out_path: Path,
    ambience: bool = False,
    ambience_gain: float = 0.25,
) -> Path:
    """Combine scene video + narration; video is looped to match audio exactly.

    ambience=True keeps the clip's own soundtrack (MiniMax H3 renders native
    stereo audio) mixed under the narration at `ambience_gain` — 0.25 is -12 dB,
    so voice stays clearly dominant. Silent clips (LTX 2.5) and ambience=False
    both fall back to narration-only, so the pipeline behaves identically for
    every engine unless ambience is switched on.
    """
    v_dur = max(get_media_duration(video_path), 0.1)
    a_dur = max(get_media_duration(audio_path), 0.1)
    loops = int(max(1, round(a_dur / v_dur + 0.5)))
    out_path.parent.mkdir(parents=True, exist_ok=True)
    keep_ambience = ambience and has_audio_stream(video_path)
    cmd = [
        "ffmpeg",
        "-y",
        "-stream_loop",
        str(loops),
        "-i",
        str(video_path),
        "-i",
        str(audio_path),
        "-c:v",
        "libx264",
        "-preset",
        "veryfast",
        "-crf",
        "20",
        "-c:a",
        "aac",
        "-b:a",
        "160k",
        "-shortest",
        "-movflags",
        "+faststart",
    ]
    if keep_ambience:
        # [0:a] is the (looped) clip soundtrack, [1:a] the narration.
        # amix with normalize=0 sums instead of averaging, so narration keeps
        # its level and only the pre-attenuated ambience sits underneath.
        fc = (
            f"[0:a]volume={ambience_gain},aresample=44100,asetpts=PTS-STARTPTS[amb];"
            "[1:a][amb]amix=inputs=2:duration=first:dropout_transition=0:normalize=0[aout]"
        )
        cmd += ["-filter_complex", fc, "-map", "0:v:0", "-map", "[aout]"]
    else:
        cmd += ["-map", "0:v:0", "-map", "1:a:0"]
    cmd += [str(out_path)]
    _run(cmd, timeout=300)
    return out_path


def concat_videos(inputs: list[Path], out_path: Path, target_w: int = 1280, target_h: int = 720, fps: int = 24) -> Path:
    """Concatenate clips, normalizing resolution/aspect and injecting silent audio for audio-less clips."""
    out_path.parent.mkdir(parents=True, exist_ok=True)
    n = len(inputs)
    filter_parts: list[str] = []
    maps_v: list[str] = []
    maps_a: list[str] = []
    for i, inp in enumerate(inputs):
        filter_parts.append(
            f"[{i}:v]scale={target_w}:{target_h}:force_original_aspect_ratio=decrease,"
            f"pad={target_w}:{target_h}:(ow-iw)/2:(oh-ih)/2,fps={fps},format=yuv420p,setsar=1[v{i}]"
        )
        if has_audio_stream(inp):
            filter_parts.append(f"[{i}:a]aformat=sample_rates=44100:channel_layouts=stereo[a{i}]")
        else:
            dur = max(get_media_duration(inp), 0.1)
            filter_parts.append(f"anullsrc=channel_layout=stereo:sample_rate=44100:duration={dur}[a{i}]")
        maps_v.append(f"[v{i}]")
        maps_a.append(f"[a{i}]")
    concat_map = "".join(f"{v}{a}" for v, a in zip(maps_v, maps_a))
    filter_parts.append(f"{concat_map}concat=n={n}:v=1:a=1[outv][outa]")
    fc = ";".join(filter_parts)

    cmd = ["ffmpeg", "-y"]
    for inp in inputs:
        cmd += ["-i", str(inp)]
    cmd += [
        "-filter_complex",
        fc,
        "-map",
        "[outv]",
        "-map",
        "[outa]",
        "-c:v",
        "libx264",
        "-preset",
        "veryfast",
        "-crf",
        "20",
        "-c:a",
        "aac",
        "-b:a",
        "160k",
        "-shortest",
        "-movflags",
        "+faststart",
        str(out_path),
    ]
    _run(cmd, timeout=1200)
    return out_path


def mix_music_ducked(narration_media: Path, music_file: Path, out_path: Path, duck_db: int = -22) -> Path:
    """Mix background music underneath narration with gentle ducking and a fade-out."""
    out_path.parent.mkdir(parents=True, exist_ok=True)
    total = max(get_media_duration(narration_media), 1.0)
    fc = (
        f"[1:a]aloop=loop=-1:size=2e9,atrim=0:{total},asetpts=PTS-STARTPTS,"
        f"afade=t=in:ss=0:d=1,afade=t=out:st={max(total-2, 0)}:d=2,"
        f"volume={duck_db}dB[bg];"
        f"[0:a][bg]amix=inputs=2:duration=first:dropout_transition=2[aout]"
    )
    cmd = [
        "ffmpeg",
        "-y",
        "-i",
        str(narration_media),
        "-i",
        str(music_file),
        "-filter_complex",
        fc,
        "-map",
        "0:v",
        "-map",
        "[aout]",
        "-c:v",
        "copy",
        "-c:a",
        "aac",
        "-b:a",
        "192k",
        "-shortest",
        str(out_path),
    ]
    _run(cmd, timeout=600)
    return out_path


def burn_subtitles(video_path: Path, ass_path: Path, out_path: Path) -> Path:
    """Burn styled ASS subtitles into video."""
    out_path.parent.mkdir(parents=True, exist_ok=True)
    # Run from the ASS file's directory with a filename-only filter argument to avoid
    # Windows drive-letter colon escaping issues in FFmpeg's filtergraph parser.
    cmd = [
        "ffmpeg",
        "-y",
        "-i",
        str(video_path.resolve()),
        "-vf",
        f"ass={ass_path.resolve().name}",
        "-c:v",
        "libx264",
        "-preset",
        "fast",
        "-crf",
        "20",
        "-c:a",
        "copy",
        str(out_path.resolve()),
    ]
    _run(cmd, timeout=900, cwd=ass_path.resolve().parent)
    return out_path


def image_ken_burns(img_path: Path, out_path: Path, duration: float = 6.0, fps: int = 24, w: int = 1280, h: int = 720) -> Path:
    """Turn a still intro card into a slow-zooming video clip."""
    out_path.parent.mkdir(parents=True, exist_ok=True)
    frames = int(duration * fps)
    vf = (
        f"scale=-2:1080,zoompan=z='min(zoom+0.0006,1.08)':x='iw/2-(iw/zoom/2)':y='ih/2-(ih/zoom/2)':"
        f"d={frames}:s={w}x{h}:fps={fps},format=yuv420p"
    )
    cmd = [
        "ffmpeg",
        "-y",
        "-loop",
        "1",
        "-i",
        str(img_path),
        "-f",
        "lavfi",
        "-i",
        "anullsrc=channel_layout=stereo:sample_rate=44100",
        "-vf",
        vf,
        "-t",
        str(duration),
        "-c:v",
        "libx264",
        "-preset",
        "fast",
        "-crf",
        "20",
        "-c:a",
        "aac",
        "-b:a",
        "128k",
        "-shortest",
        str(out_path),
    ]
    _run(cmd, timeout=300)
    return out_path


def crop_vertical_916(input_path: Path, out_path: Path, tw: int = 1080, th: int = 1920) -> Path:
    """Convert landscape video to 9:16 Shorts with blurred backdrop + centered sharp footage."""
    out_path.parent.mkdir(parents=True, exist_ok=True)
    fc = (
        f"[0:v]scale={tw}:{th}:force_original_aspect_ratio=increase,crop={tw}:{th},"
        f"boxblur=24:8[bg];"
        f"[0:v]scale={tw}:-2:force_original_aspect_ratio=decrease[fg];"
        f"[bg][fg]overlay=(W-w)/2:(H-h)/2[outv]"
    )
    cmd = [
        "ffmpeg",
        "-y",
        "-i",
        str(input_path),
        "-filter_complex",
        fc,
        "-map",
        "[outv]",
        "-map",
        "0:a?",
        "-c:v",
        "libx264",
        "-preset",
        "fast",
        "-crf",
        "20",
        "-c:a",
        "aac",
        "-b:a",
        "160k",
        "-movflags",
        "+faststart",
        str(out_path),
    ]
    _run(cmd, timeout=600)
    return out_path


def trim_media(input_path: Path, out_path: Path, start: float, duration: float) -> Path:
    out_path.parent.mkdir(parents=True, exist_ok=True)
    cmd = [
        "ffmpeg",
        "-y",
        "-ss",
        str(max(0, start)),
        "-i",
        str(input_path),
        "-t",
        str(max(0.1, duration)),
        "-c:v",
        "libx264",
        "-preset",
        "fast",
        "-crf",
        "20",
        "-c:a",
        "aac",
        "-b:a",
        "160k",
        str(out_path),
    ]
    _run(cmd, timeout=300)
    return out_path



def ensure_mp4(path: Path) -> Path:
    """If the file at path is an animated PNG / webp / other image, re-encode it
    to a real MP4 with faststart.  Returns the same path, guaranteed MP4-playable."""
    path = Path(path)
    if not path.exists():
        return path
    if path.suffix.lower() not in {".mp4", ".mov", ".mkv", ".webm"}:
        return path  # leave still images untouched
    data = path.read_bytes()
    if data[4:8] == b"ftyp":
        return path  # already MP4 container
    tmp = path.with_suffix(".src")
    tmp.write_bytes(data)
    try:
        _run(["ffmpeg", "-y", "-i", str(tmp), "-c:v", "libx264", "-pix_fmt", "yuv420p", "-movflags", "+faststart", str(path)], timeout=180)
    finally:
        tmp.unlink(missing_ok=True)
    return path


def build_watermark_png(
    photo_path: Path | None,
    name: str,
    title_line: str,
    contact: str,
    out_png: Path,
    opacity: float = 0.9,
    width: int = 300,
    height: int = 110,
) -> Path:
    """Renders a TV-lower-third watermark pill (photo + name + title + contact)."""
    from PIL import Image, ImageDraw, ImageFont

    out_png.parent.mkdir(parents=True, exist_ok=True)
    im = Image.new("RGBA", (width, height), (0, 0, 0, 0))
    pill = Image.new("RGBA", (width, height), (0, 0, 0, int(150 * max(0.2, min(1.0, opacity)))))
    mask = Image.new("L", (width, height), 0)
    ImageDraw.Draw(mask).rounded_rectangle((0, 0, width, height), radius=16, fill=255)
    im.paste(pill, mask=mask)
    if photo_path and Path(photo_path).exists():
        try:
            avatar = Image.open(photo_path).convert("RGB").resize((86, 86))
            amask = Image.new("L", (86, 86), 0)
            ImageDraw.Draw(amask).ellipse((0, 0, 85, 85), fill=255)
            avatar.putalpha(amask)
            im.paste(avatar, (12, 12), avatar)
        except Exception:
            pass
    tx = 108 if (photo_path and Path(photo_path).exists()) else 16
    font_candidates = [
        "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf",
        "C:\\Windows\\Fonts\\arialbd.ttf",
        "/System/Library/Fonts/Helvetica.ttc",
    ]
    f_name = f_small = None
    for fc in font_candidates:
        if Path(fc).exists():
            try:
                f_name = ImageFont.truetype(fc, 17)
                small_path = fc.replace("-Bold.ttf", ".ttf").replace("bd.ttf", ".ttf")
                f_small = ImageFont.truetype(small_path if Path(small_path).exists() else fc, 11)
                break
            except Exception:
                continue
    if f_name is None:
        f_name = f_small = ImageFont.load_default()
    draw = ImageDraw.Draw(im)
    if name:
        draw.text((tx + 1, 20), name, font=f_name, fill=(0, 0, 0, 180))
        draw.text((tx, 19), name, font=f_name, fill=(255, 255, 255))
    if title_line:
        draw.text((tx, 44), title_line, font=f_small, fill=(205, 205, 205))
    if contact:
        draw.text((tx, 60), contact, font=f_small, fill=(232, 200, 106))
    im.save(out_png)
    return out_png


def burn_watermark(video_path: Path, watermark_dict: dict, out_path: Path) -> Path:
    """Overlays the personal watermark PNG in the bottom-right corner."""
    out_path.parent.mkdir(parents=True, exist_ok=True)
    wm_png = out_path.parent / "_watermark.png"
    build_watermark_png(
        Path(watermark_dict["photo_path"]) if watermark_dict.get("photo_path") else None,
        watermark_dict.get("name", ""),
        watermark_dict.get("title_line", ""),
        watermark_dict.get("contact", ""),
        wm_png,
        opacity=float(watermark_dict.get("opacity", 0.9)),
    )
    cmd = [
        "ffmpeg",
        "-y",
        "-i",
        str(video_path),
        "-i",
        str(wm_png),
        "-filter_complex",
        "[0:v][1:v]overlay=W-w-16:H-h-16",
        "-c:a",
        "copy",
        "-c:v",
        "libx264",
        "-preset",
        "fast",
        "-crf",
        "20",
        str(out_path),
    ]
    _run(cmd, timeout=900)
    return out_path


def mix_sfx_at_cuts(concat_video: Path, cut_times: list[float], sfx_file: Path, out_path: Path) -> Path:
    """Mixes a short sound effect (whoosh) at every scene cut in the video."""
    out_path.parent.mkdir(parents=True, exist_ok=True)
    if not sfx_file.exists() or not cut_times:
        return concat_video
    total = max(get_media_duration(concat_video), 1.0)
    fc_parts = [
        f"[1:a]aloop=loop=-1:size=2e9,atrim=0:{total},asetpts=PTS-STARTPTS[sfx_loop];",
        "[0:a][sfx_loop]amix=inputs=2:duration=first:dropout_transition=1[aout]",
    ]
    # Simpler reliable approach: build a silent track with the SFX placed at each cut time
    build_parts = []
    build_parts.append(f"aevalsrc=0:d={total}[base];")
    inputs = 1
    for i, t in enumerate(cut_times):
        if t <= 0 or t >= total - 0.5:
            continue
        build_parts.append(f"[1:a]atrim=0:1.5,asetpts=PTS-STARTPTS,adelay={int(t*1000)}|{int(t*1000)}[c{i}];")
        inputs += 1
    mix_ins = "[base]" + "".join(f"[c{i}]" for i, t in enumerate(cut_times) if 0 < t < total - 0.5)
    build_parts.append(f"{mix_ins}amix=inputs={inputs}:duration=longest[sfx];")
    build_parts.append("[0:a][sfx]amix=inputs=2:duration=first:dropout_transition=1[aout]")
    fc = "".join(build_parts)
    cmd = [
        "ffmpeg",
        "-y",
        "-i",
        str(concat_video),
        "-i",
        str(sfx_file),
        "-filter_complex",
        fc,
        "-map",
        "0:v",
        "-map",
        "[aout]",
        "-c:v",
        "copy",
        "-c:a",
        "aac",
        "-b:a",
        "192k",
        str(out_path),
    ]
    _run(cmd, timeout=600)
    return out_path


def extract_frame(video_path: Path, out_path: Path, timestamp: float = 1.0) -> bool:
    """Extract a single frame from video at `timestamp` seconds. Returns True on success."""
    dur = get_media_duration(video_path)
    if dur > 0 and timestamp >= dur:
        timestamp = max(0.0, dur / 3)
    r = subprocess.run([
        "ffmpeg", "-y", "-ss", f"{timestamp:.2f}", "-i", str(video_path),
        "-frames:v", "1", "-update", "1", str(out_path),
    ], capture_output=True, timeout=30)
    return r.returncode == 0 and out_path.exists() and out_path.stat().st_size > 1000


def make_branded_thumbnail(frame_path: Path, title: str, out_path: Path, width: int = 1280, height: int = 720) -> bool:
    """Overlay the title in bold typography on a frame image to make a YouTube thumbnail."""
    try:
        from PIL import Image, ImageDraw, ImageFont
        im = Image.open(frame_path).convert("RGBA").resize((width, height))
        draw = ImageDraw.Draw(im)
        font = None
        for fn in ("/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf", "/usr/share/fonts/TTF/DejaVuSans-Bold.ttf"):
            if Path(fn).exists():
                try:
                    font = ImageFont.truetype(fn, 56)
                    break
                except Exception:
                    pass
        if font is None:
            font = ImageFont.load_default()
        text = title[:50]
        # dark gradient bar at bottom third
        bar_h = int(height * 0.30)
        grad = Image.new("RGBA", (width, bar_h))
        gdraw = ImageDraw.Draw(grad)
        for y in range(bar_h):
            a = int(220 * y / max(bar_h - 1, 1))
            gdraw.line([(0, y), (width, y)], fill=(0, 0, 0, a))
        im.paste(grad, (0, height - bar_h), grad)
        draw = ImageDraw.Draw(im)
        draw.text((60, height - bar_h + 30), text, font=font, fill=(255, 255, 255, 240))
        im.convert("RGB").save(out_path, quality=90)
        return True
    except Exception:
        return False
