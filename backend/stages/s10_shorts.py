"""Stage 10 — Shorts: Qwen picks the 6 best hooks; 6 intentional 9:16 Shorts produced."""

from __future__ import annotations

import logging
from pathlib import Path
from backend.ffmpeg_utils import burn_subtitles, concat_videos, crop_vertical_916, get_media_duration
from backend.mock_engine import MOCK_SHORTS
from backend.models import Job, ShortItem
from backend.stage_context import StageContext

logger = logging.getLogger("jimvids.stage.shorts")


async def run(job: Job, ctx: StageContext) -> Job:
    if not job.generate_shorts:
        ctx.set_stage("shorts", "Skipped per job setting")
        ctx.log("Shorts generation disabled for this job; skipping stage", stage="shorts")
        ctx.report_progress(100, "Skipped")
        return job
    ctx.set_stage("shorts", "Producing 6 intentional 9:16 Shorts with Qwen hooks…")
    ctx.report_progress(5, "Asking Qwen to pick the top 6 standalone hooks…")

    pool = job.scenes if job.auto_approve_scenes else [s for s in job.scenes if s.approved]
    scenes_data = [{"id": s.id, "narration": s.narration} for s in pool]
    if ctx.mock:
        hooks = MOCK_SHORTS
        await ctx.sleep(ctx.cfg.get("mock_sleep", 0.3) / 2)
    else:
        try:
            hooks = await ctx.llm.pick_shorts(scenes_data, count=6)
        except Exception as exc:
            ctx.log(f"Qwen shorts selection failed ({exc}); falling back to first 6 scenes", stage="shorts", level="WARN")
            hooks = [
                {
                    "id": i,
                    "title": f"Short #{i}",
                    "hook": (pool[i - 1].narration[:60] if pool and i - 1 < len(pool) else ""),
                    "caption_text": "",
                    "source_scene_ids": [pool[i - 1].id] if pool and i - 1 < len(pool) else [i],
                }
                for i in range(1, 7)
            ]

    scene_map = {s.id: s for s in job.scenes}
    shorts: list[ShortItem] = []
    shorts_dir = ctx.job_dir / "shorts"
    shorts_dir.mkdir(exist_ok=True)

    for i, h in enumerate(hooks[:6], start=1):
        ctx.report_progress(15 + int(80 * (i - 1) / 6), f"Rendering Short #{i}: {h.get('title','')[:40]}…")
        item = ShortItem(
            id=i,
            title=h.get("title") or f"Short #{i}",
            hook=h.get("hook") or "",
            caption_text=h.get("caption_text") or "",
            source_scene_ids=h.get("source_scene_ids") or [i],
        )
        try:
            clips = [
                Path(scene_map[sid].video_path)
                for sid in item.source_scene_ids
                if sid in scene_map and scene_map[sid].video_path and Path(scene_map[sid].video_path).exists()
            ]
            if not clips:
                clips = [Path(s.video_path) for s in pool if s.video_path and Path(s.video_path).exists()][:2]
            if not clips and job.long_video_path and Path(job.long_video_path).exists():
                clips = [Path(job.long_video_path)]
            if not clips:
                ctx.log(f"Short #{i} skipped: no clips available to cut from", stage="shorts", level="WARN")
                continue
            src = clips[0] if len(clips) == 1 else concat_videos(clips, shorts_dir / f"sh_{i:02d}_concat.mp4")
            v916 = shorts_dir / f"short_{i:02d}.mp4"
            crop_vertical_916(src, v916)

            # Burn hook caption if present
            if item.caption_text:
                ass_path = shorts_dir / f"short_{i:02d}.ass"
                _write_short_ass(item.caption_text, ass_path, get_media_duration(v916))
                v916_cap = shorts_dir / f"short_{i:02d}_captioned.mp4"
                burn_subtitles(v916, ass_path, v916_cap)
                v916 = v916_cap

            item.video_path = str(v916)
            item.duration = round(get_media_duration(v916), 2)
            item.status = "done"
            ctx.log(f"Short #{i} done ({item.duration:.1f}s): {item.title}", stage="shorts")
        except Exception as exc:
            item.status = "failed"
            ctx.log(f"Short #{i} failed: {exc}", stage="shorts", level="ERROR")
        shorts.append(item)

    job.shorts = shorts
    ctx.report_progress(100, f"{len(shorts)} Shorts ready")
    return job


def _write_short_ass(text: str, out_path: Path, duration: float) -> Path:
    dur = max(duration, 3.0)
    out_path.write_text(
        f"""[Script Info]
ScriptType: v4.00+
PlayResX: 1080
PlayResY: 1920
[V4+ Styles]
Format: Name, Fontname, Fontsize, PrimaryColour, SecondaryColour, OutlineColour, BackColour, Bold, Italic, Underline, StrikeOut, ScaleX, ScaleY, Spacing, Angle, BorderStyle, Outline, Shadow, Alignment, MarginL, MarginR, MarginV, Encoding
Style: Hook,Arial,52,&H00FFFFFF,&H000000FF,&H00151515,&H80000000,1,0,0,0,100,100,0,0,1,4,2,2,40,40,280,1
[Events]
Format: Layer, Start, End, Style, Name, MarginL, MarginR, MarginV, Effect, Text
Dialogue: 0,0:00:00.00,0:{int(dur // 60):02d}:{dur % 60:05.2f},Hook,,0,0,0,,{text}
""",
        encoding="utf-8",
    )
    return out_path
