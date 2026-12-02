import asyncio
from pathlib import Path
import pytest
from backend import database as db
from backend.models import JobCreate
from backend.orchestrator import STAGES, orchestrator
from backend.stage_context import StageContext


@pytest.mark.asyncio
async def test_review_gate_pauses_for_script_approval():
    job = orchestrator.create_job(
        JobCreate(topic="Why we procrastinate", auto_approve_script=False, auto_approve_scenes=True)
    )
    # run through orchestrator
    task = asyncio.create_task(orchestrator._run(job.id))
    await asyncio.wait_for(task, timeout=120)
    reloaded = db.load_job(job.id)
    assert reloaded.status == "paused"
    assert reloaded.current_stage == "script"
    assert not reloaded.script_approved

    # now approve and continue
    reloaded = orchestrator.approve_script_and_continue(job.id)
    assert reloaded.script_approved
    # wait for the background pipeline task to finish
    await asyncio.sleep(2)
    t = orchestrator._running_tasks.get(job.id)
    if t:
        await asyncio.wait_for(t, timeout=180)
    final = db.load_job(job.id)
    assert final.status == "completed"


@pytest.mark.asyncio
async def test_crash_recovery_marks_running_jobs_paused():
    job = orchestrator.create_job(JobCreate(topic="Test job"))
    job.status = "running"
    db.save_job(job)
    orchestrator.recover_interrupted()
    reloaded = db.load_job(job.id)
    assert reloaded.status == "paused"
    assert "Recovered" in reloaded.progress_message
