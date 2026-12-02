"""Stage 1 — Research / Scout: pull top reference videos in the niche."""

from __future__ import annotations

import logging
from backend.mock_engine import make_mock_research
from backend.models import Job
from backend.stage_context import StageContext

logger = logging.getLogger("jimvids.stage.scout")


async def run(job: Job, ctx: StageContext) -> Job:
    ctx.set_stage("scout", f"Scouting reference videos for '{job.topic}'…")
    ctx.report_progress(10, "Searching YouTube…")
    query = f"{job.topic} {job.niche}".strip()
    ctx.log(f"Starting research scout for '{query}'", stage="scout")

    if ctx.mock:
        items = make_mock_research(job.topic)
        await ctx.sleep(ctx.cfg.get("mock_sleep", 0.3))
    else:
        items = ctx.yt.scout(query)
        if not items:
            ctx.log("yt-dlp returned no results; continuing without reference videos", stage="scout", level="WARN")

    job.research_items = items
    top = ", ".join(i.title[:40] for i in items[:3]) if items else "none"
    ctx.report_progress(100, f"Found {len(items)} reference videos")
    ctx.log(f"Scout complete: {len(items)} items ({top})", stage="scout")
    return job
