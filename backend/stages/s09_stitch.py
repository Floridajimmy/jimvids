"""Stage 9 — Edit & Stitch: intro card + scenes, music ducked under voice, burned captions.

Concert mode attaches the uploaded song as the full-volume audio track instead
of ducked background music.
"""
from __future__ import annotations

import logging
import shutil
import subprocess
from pathlib import Path

from backend.config import SFX_DIR
from backend.ffmpeg_utils import burn_subtitles, burn_watermark, concat_videos, get_media_duration, mix_music_ducked, mix_sfx_at_cuts
from backend.models import Job
from backend.stage_context import StageContext

logger = logging.getLogger("jimvids.stage.stitch")


def _pick_music(ctx: StageContext, job: Job) -> Path | None:
    from backend import database as db

    preset = db.load_preset(job.style_preset)
    if preset and preset.music_track and Path(preset.music_track).exists():
        return Path(preset.music_track)
    mdir = Path(ctx.cfg["music_dir"])
    tracks = sorted(mdir.glob("*.mp3")) + sorted(mdir.glob("*.wav")) + sorted(mdir.glob("*.aac"))
    return tracks[0] if tracks else None


def _attach_song(video: Path, song: Path, out: Path) -> Path:
    """Replace video audio with the full-volume song (concert mode)."""
    subprocess.run(
        ["ffmpeg", "-y", "-i", str(video), "-i", str(song), "-c:v", "copy", "-c:a", "aac",
         "-map", "0:v:0", "-map", "1:a:0", "-shortest", str(out)],
        capture_output=True,
        timeout=600,
    )
    return out


async def run(job: Job, ctx: StageContext) -> Job:
    ctx.set_stage("stitch", "Assembling long-form video…")
    ctx.report_progress(10, "Gathering clips…")
    clips: list[Path] = []
    skip_intro = bool(getattr(job, "skip_intro_card", False)) or bool(ctx.cfg.get("skip_intro_card", False))
    intro_vid = ctx.job_dir / "intro.mp4"
    if intro_vid.exists() and not skip_intro:
        clips.append(intro_vid)
    source_scenes = job.scenes if job.auto_approve_scenes else [s for s in job.scenes if s.approved]
    if not job.auto_approve_scenes and not source_scenes:
        raise RuntimeError("No scenes are approved yet — approve the scenes you want included before assembling")
    for sc in source_scenes:
        if sc.video_path and Path(sc.video_path).exists() and sc.status == "done":
            clips.append(Path(sc.video_path))
    if len(clips) < 1:
        raise RuntimeError("No clips to assemble — no approved scenes rendered yet")

    ctx.report_progress(30, f"Stitching {len(clips)} clips with clean cuts…")
    concat_out = ctx.job_dir / "stitched_raw.mp4"
    concat_videos(
        clips,
        concat_out,
        target_w=ctx.cfg["video_width"],
        target_h=ctx.cfg["video_height"],
        fps=ctx.cfg["video_fps"],
    )

    if ctx.cfg.get("sfx_enabled", True) and SFX_DIR.exists():
        whoosh = next(SFX_DIR.glob("whoosh.*"), None)
        if whoosh:
            try:
                acc = 0.0
                cut_times = []
                for cl in clips:
                    acc += get_media_duration(cl)
                    cut_times.append(acc)
                sfx_out = ctx.job_dir / "stitched_sfx.mp4"
                concat_out = mix_sfx_at_cuts(concat_out, cut_times[:-1], whoosh, sfx_out)
                ctx.log(f"Sound effects mixed: {whoosh.name} at {len(cut_times)-1} scene cuts", stage="stitch")
            except Exception as exc:
                ctx.log(f"SFX mix skipped ({exc})", stage="stitch", level="WARN")

    # Concert mode: song audio at full volume, no ducking
    songs = list(ctx.audio_dir.glob("song.*"))
    if job.style_format == "concert" and songs:
        audio_master = _attach_song(concat_out, songs[0], ctx.job_dir / "stitched_concert.mp4")
        ctx.log(f"Concert audio: {songs[0].name} attached at full volume", stage="stitch")
    else:
        ctx.report_progress(60, "Mixing background music ducked under narration…")
        music = _pick_music(ctx, job)
        if music:
            mixed_out = ctx.job_dir / "stitched_mixed.mp4"
            try:
                mix_music_ducked(concat_out, music, mixed_out, duck_db=ctx.cfg.get("music_duck_db", -22))
                audio_master = mixed_out
                ctx.log(f"Music mixed: {music.name} at {ctx.cfg.get('music_duck_db', -22)}dB", stage="stitch")
            except Exception as exc:
                ctx.log(f"Music mix failed ({exc}); continuing with narration-only audio", stage="stitch", level="WARN")
                audio_master = concat_out
        else:
            ctx.log("No music tracks found in assets/music; continuing without background music", stage="stitch", level="WARN")
            audio_master = concat_out

    ctx.report_progress(80, "Burning captions into final video…")
    ass_path = ctx.job_dir / "captions.ass"
    final_out = ctx.job_dir / "long.mp4"
    if ass_path.exists():
        try:
            burn_subtitles(audio_master, ass_path, final_out)
        except Exception as exc:
            ctx.log(f"Caption burn-in failed ({exc}); saving unburned master", stage="stitch", level="WARN")
            shutil.copyfile(audio_master, final_out)
    else:
        shutil.copyfile(audio_master, final_out)

    wm = ctx.cfg.get("watermark", {})
    if wm.get("enabled"):
        try:
            wm_out = ctx.job_dir / "long_watermarked.mp4"
            burn_watermark(final_out, wm, wm_out)
            final_out = wm_out
            ctx.log("Personal watermark overlay applied (bottom-right)", stage="stitch")
        except Exception as exc:
            ctx.log(f"Watermark overlay skipped ({exc})", stage="stitch", level="WARN")

    try:
        acc = 0.0
        lines = []
        if intro_vid.exists():
            lines.append("0:00 Intro")
            acc = get_media_duration(intro_vid)
        for i, sc in enumerate(source_scenes):
            mins, secs = int(acc // 60), int(acc % 60)
            label = sc.narration[:60].strip() or f"Scene {sc.id}"
            lines.append(f"{mins}:{secs:02d} {label}")
            acc += sc.video_duration or sc.audio_duration or 6.0
        chap_path = ctx.job_dir / "chapters.txt"
        chap_path.write_text("\n".join(lines) + "\n", encoding="utf-8")
        job.chapters_text_path = str(chap_path)
        ctx.log(f"Chapters exported: chapters.txt ({len(lines)} chapters)", stage="stitch")
    except Exception as exc:
        ctx.log(f"Chapters export skipped ({exc})", stage="stitch", level="WARN")

    aff = ctx.cfg.get("affiliate_block")
    if aff and aff not in (job.description_text or ""):
        job.description_text = (job.description_text + "\n\n" + aff).strip()

    job.long_video_path = str(final_out)
    ctx.report_progress(100, "Long-form video ready")
    ctx.log(f"Stitch complete: {final_out.name}", stage="stitch")
    return job
