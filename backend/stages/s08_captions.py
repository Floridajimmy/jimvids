"""Stage 8 — Captions: word-level timing, editable captions, both burned-in and SRT export."""

from __future__ import annotations

import logging
from pathlib import Path
from typing import Any
from backend.clients.whisper_client import words_to_ass, words_to_srt
from backend.models import Job
from backend.stage_context import StageContext

logger = logging.getLogger("jimvids.stage.captions")


async def run(job: Job, ctx: StageContext) -> Job:
    ctx.set_stage("captions", "Computing word-level caption timing…")
    ctx.report_progress(10, "Aligning narration audio…")

    all_words: list[dict[str, Any]] = []

    # Intro card offset: intro.mp4 runs 5s with no narration
    intro_dur = 5.0
    t_cursor = intro_dur

    source_scenes = job.scenes if job.auto_approve_scenes else [s for s in job.scenes if s.approved]
    for sc in source_scenes:
        if not sc.audio_path or not Path(sc.audio_path).exists():
            continue
        try:
            words = ctx.captions.transcribe_words(Path(sc.audio_path), expected_text=sc.narration)
        except Exception as exc:
            ctx.log(f"Scene {sc.id} caption alignment failed: {exc}", stage="captions", level="WARN")
            words = []
        for w in words:
            all_words.append({"word": w["word"], "start": t_cursor + w["start"], "end": t_cursor + w["end"]})
        sc_dur = sc.video_duration or sc.audio_duration or 0.1
        t_cursor += max(sc_dur, 0.1)

    srt_path = ctx.job_dir / "captions.srt"
    words_to_srt(all_words, srt_path)
    job.long_srt_path = str(srt_path)

    ass_path = ctx.job_dir / "captions.ass"
    words_to_ass(all_words, ass_path)

    ctx.report_progress(100, f"{len(all_words)} words timed — SRT and ASS subtitles ready")
    ctx.log(f"Captions exported: {srt_path.name} ({len(all_words)} words)", stage="captions")
    return job
