import asyncio
import json
from pathlib import Path
import pytest
from backend.models import JobCreate
from backend.orchestrator import STAGES, orchestrator
from backend.stage_context import StageContext


@pytest.mark.asyncio
async def test_full_pipeline_mock_run():
    job = orchestrator.create_job(
        JobCreate(topic="The science of sleep", auto_approve_script=True, auto_approve_scenes=True, style_preset="cinematic")
    )
    ctx = StageContext(job)
    for _, module in STAGES:
        job = await module.run(job, ctx)
    assert job.status != "failed"

    # Export deliverables exist
    exp = Path(job.export_dir)
    assert exp.exists()
    assert (exp / "long.mp4").exists()
    assert (exp / "captions.srt").exists()
    assert (exp / "thumbnail.png").exists()
    assert (exp / "intro_card.png").exists()
    assert (exp / "manifest.json").exists()
    assert (Path(job.export_dir).parent / "jimvids_export.zip").exists()

    # 6 shorts
    shorts = sorted((exp / "shorts").glob("*.mp4"))
    assert len(shorts) == 6

    # 12-second rule: all scenes <= 12.1 seconds
    for s in job.scenes:
        dur = max(s.audio_duration, s.video_duration)
        assert dur <= 12.1, f"scene {s.id} duration {dur} > 12s rule"

    # Manifest correctness
    m = json.loads((exp / "manifest.json").read_text())
    assert m["topic"] == "The science of sleep"
    assert len(m["shorts"]) == 6
