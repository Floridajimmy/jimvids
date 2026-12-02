"""Stage 2 — Script: Local Qwen writes an original script with strong hook and factual sources."""

from __future__ import annotations

import logging
from backend.mock_engine import get_mock_script
from backend.models import Chapter, Job, Scene
from backend.stage_context import StageContext
from backend.config import resolve_intro_direction

logger = logging.getLogger("jimvids.stage.script")

MAX_WORDS_PER_SCENE = 28  # ~11 seconds of speech at ~2.5 wps
SCENE_DURATION_EST = 10.5  # seconds per scene estimate


def target_scenes_for_duration(seconds: int) -> int:
    if seconds <= 15:
        return 2
    if seconds <= 30:
        return 3
    if seconds <= 45:
        return 5
    if seconds <= 60:
        return 6
    return max(6, round(seconds / SCENE_DURATION_EST))


async def run(job: Job, ctx: StageContext) -> Job:
    ctx.set_stage("script", "Writing script with local Qwen…")
    duration = max(15, job.target_duration_seconds or 150)
    target_count = target_scenes_for_duration(duration)

    if job.script_text and job.scenes and job.script_approved:
        ctx.log("Reusing approved script", stage="script")
        return job

    if ctx.mock:
        data = get_mock_script(job.topic, duration)
        await ctx.sleep(ctx.cfg.get("mock_sleep", 0.3))
    else:
        ctx.log("Calling local Qwen LLM for script generation", stage="script")
        preset = None
        try:
            from backend import database as db

            p = db.load_preset(job.style_preset)
            preset = (p.name + " — " + p.description) if p else job.style_preset
        except Exception:
            preset = job.style_preset
        research_context = "\n".join(
            f"- {r.title} ({r.views or 0:,} views): {r.description or ''}" for r in job.research_items[:6]
        )

        def progress_cb(pct: int, msg: str) -> None:
            ctx.report_progress(pct, msg)
            ctx.log(msg, stage="script")

        ctx.report_progress(10, "Invoking local Qwen (sequenced GPU access)…")
        data = await ctx.llm.generate_script(
            topic=job.topic,
            niche=job.niche,
            style_description=preset or "cinematic documentary",
            research_context=research_context,
            target_scene_count=target_count,
            duration_seconds=duration,
            progress_cb=progress_cb,
            intro_direction=resolve_intro_direction(job),
        )
        try:
            from backend.gpu_manager import unload_ollama

            await unload_ollama()
        except Exception:
            pass

    job.title_text = data.get("title") or job.title_text or job.topic.title()
    job.description_text = data.get("description") or job.description_text
    job.script_sources = data.get("sources") or []

    # Enforce short scene lengths; split overly long narration into multiple visual scenes
    raw_scenes = data.get("scenes", [])
    normalized: list[dict] = []
    for s in raw_scenes:
        words = s.get("narration", "").strip().split()
        if len(words) > MAX_WORDS_PER_SCENE:
            for k in range(0, len(words), 20):
                chunk = " ".join(words[k : k + 20])
                normalized.append(
                    {
                        "narration": chunk,
                        "visual_prompt": s.get("visual_prompt", "") + f", continuous shot {k // 20 + 1}",
                        "source_notes": s.get("source_notes"),
                        "chapter_id": s.get("chapter_id"),
                    }
                )
        else:
            normalized.append(s)

    scenes: list[Scene] = []
    for i, s in enumerate(normalized, start=1):
        scenes.append(
            Scene(
                id=i,
                narration=s.get("narration", "").strip(),
                visual_prompt=s.get("visual_prompt", "").strip(),
                source_notes=s.get("source_notes"),
                chapter_id=s.get("chapter_id"),
                status="ready",
            )
        )
    job.scenes = scenes

    # Map raw chapters to Chapter models with accurate scene counts
    raw_chapters = data.get("chapters", [])
    chapters: list[Chapter] = []
    for ch in raw_chapters:
        cid = ch.get("id", 1)
        cnt = sum(1 for sc in scenes if sc.chapter_id == cid)
        chapters.append(
            Chapter(
                id=cid,
                title=ch.get("title", f"Chapter {cid}"),
                thesis=ch.get("thesis", ""),
                visual_motif=ch.get("visual_motif", ""),
                target_scenes=ch.get("target_scenes", cnt),
                scene_start_id=ch.get("scene_start_id", 1),
                scene_count=cnt,
            )
        )
    job.chapters = chapters

    job.script_text = "\n\n".join(
        f"[{i}] {sc.narration}\nVISUAL: {sc.visual_prompt}" for i, sc in enumerate(scenes, start=1)
    )

    mode = "chaptered" if chapters else ("short-form" if duration <= 60 else "single-shot")
    ctx.report_progress(100, f"Script ready — {len(scenes)} scenes ({mode}, ~{duration}s target)")
    ctx.log(
        f"Script generated ({mode}): '{job.title_text}', {len(scenes)} scenes, {len(job.script_sources)} sources",
        stage="script",
    )
    return job
