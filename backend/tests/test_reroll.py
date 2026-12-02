import asyncio
from pathlib import Path
import pytest
from backend import database as db
from backend.models import JobCreate
from backend.orchestrator import STAGES, orchestrator
from backend.stage_context import StageContext


@pytest.mark.asyncio
async def test_reroll_single_scene_keeps_other_scenes():
    job = orchestrator.create_job(JobCreate(topic="Reroll test", auto_approve_script=True, auto_approve_scenes=True))
    ctx = StageContext(job)
    for _, module in STAGES:
        job = await module.run(job, ctx)
    s2_orig = job.scenes[1].video_path
    s2_mtime = Path(s2_orig).stat().st_mtime
    old_long = job.long_video_path

    await orchestrator.reroll_scene(job.id, 1, prompt_override="dramatic new angle")
    reloaded = db.load_job(job.id)
    # scene 1 updated
    assert reloaded.scenes[0].reroll_count == 1
    assert "dramatic new angle" in reloaded.scenes[0].visual_prompt
    # scene 2 unchanged
    assert Path(reloaded.scenes[1].video_path).stat().st_mtime == s2_mtime
    # downstream invalidated
    assert reloaded.long_video_path is None
