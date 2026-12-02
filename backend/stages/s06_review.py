"""Stage 6 — Scene Review: clips synced to audio; support individual clip rerolls."""

from __future__ import annotations

import logging
from pathlib import Path
from backend.models import Job
from backend.stage_context import StageContext

logger = logging.getLogger("jimvids.stage.review")


async def run(job: Job, ctx: StageContext) -> Job:
    ctx.set_stage("review", "Reviewing generated scenes…")
    ctx.report_progress(50, "Validating scene clips…")

    ready = [s for s in job.scenes if s.status == "done" and s.video_path and Path(s.video_path).exists()]
    failed = [s for s in job.scenes if s.status == "failed"]
    ctx.log(
        f"Review: {len(ready)}/{len(job.scenes)} clips ready"
        + (f" ({len(failed)} failed — reroll them anytime in the dashboard)" if failed else ""),
        stage="review",
    )
    if not ready:
        raise RuntimeError("No scenes were rendered successfully; reroll scenes or restart the job")
    ctx.report_progress(100, f"{len(ready)} scenes ready for final assembly")
    return job
