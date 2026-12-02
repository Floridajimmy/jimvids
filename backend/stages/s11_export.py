"""Stage 11 — Export: assemble the final delivery package folder + zip."""

from __future__ import annotations

import json
import logging
import shutil
from pathlib import Path
from backend.models import Job
from backend.stage_context import StageContext

logger = logging.getLogger("jimvids.stage.export")


async def run(job: Job, ctx: StageContext) -> Job:
    ctx.set_stage("export", "Packaging export deliverables…")
    ctx.report_progress(10, "Creating export folder…")

    exp = ctx.job_dir / "export"
    if exp.exists():
        shutil.rmtree(exp)
    exp.mkdir(parents=True, exist_ok=True)
    shorts_dir = exp / "shorts"
    shorts_dir.mkdir(exist_ok=True)

    # 1. Long MP4
    if job.long_video_path and Path(job.long_video_path).exists():
        shutil.copyfile(job.long_video_path, exp / "long.mp4")

    # 2. SRTs
    if job.long_srt_path and Path(job.long_srt_path).exists():
        shutil.copyfile(job.long_srt_path, exp / "captions.srt")

    # 3. 6 Shorts
    for s in job.shorts:
        if s.video_path and Path(s.video_path).exists():
            shutil.copyfile(s.video_path, shorts_dir / f"short_{s.id:02d}.mp4")

    # 4. Thumbnail & intro card
    if job.thumbnail_path and Path(job.thumbnail_path).exists():
        shutil.copyfile(job.thumbnail_path, exp / "thumbnail.png")
    if job.intro_card_path and Path(job.intro_card_path).exists():
        shutil.copyfile(job.intro_card_path, exp / "intro_card.png")
    if job.character_anchor_path and Path(job.character_anchor_path).exists():
        shutil.copyfile(job.character_anchor_path, exp / "character_anchor.png")

    ctx.report_progress(50, "Writing titles, descriptions, and manifest…")
    # 5. Titles & descriptions
    txt = (
        f"TITLE:\n{job.title_text}\n\n"
        f"DESCRIPTION:\n{job.description_text}\n\n"
        f"SOURCES:\n" + "\n".join(job.script_sources or []) + "\n\n"
        f"SHORTS:\n"
        + "\n".join(f"[{s.id}] {s.title} — Hook: {s.hook}" for s in job.shorts)
    )
    (exp / "youtube_copy.txt").write_text(txt, encoding="utf-8")
    (exp / "script.txt").write_text(job.script_text, encoding="utf-8")

    manifest = {
        "job_id": job.id,
        "topic": job.topic,
        "niche": job.niche,
        "title": job.title_text,
        "long_video": "long.mp4",
        "captions": "captions.srt",
        "thumbnail": "thumbnail.png",
        "intro_card": "intro_card.png",
        "shorts": [
            {"id": s.id, "file": f"shorts/short_{s.id:02d}.mp4", "title": s.title, "duration": s.duration}
            for s in job.shorts
        ],
        "scene_count": len(job.scenes),
        "exported_at": job.updated_at,
    }
    (exp / "manifest.json").write_text(json.dumps(manifest, indent=2), encoding="utf-8")

    ctx.report_progress(80, "Compressing export package…")
    zip_path = ctx.job_dir / "jimvids_export"
    shutil.make_archive(str(zip_path), "zip", exp)

    job.export_dir = str(exp)
    ctx.report_progress(100, "Export package ready")
    ctx.log(f"Export package created at {exp} ({zip_path.name}.zip)", stage="export")
    return job
