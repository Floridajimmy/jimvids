"""Tests for the generate_shorts toggle."""
from __future__ import annotations
import pytest

from backend.models import Job, JobCreate, Scene
from backend.orchestrator import Orchestrator


def test_job_create_generate_shorts_default(tmp_path):
    orc = Orchestrator()
    req = JobCreate(topic="cats", generate_shorts=False)
    import backend.database as db
    db.init_db()
    job = orc.create_job(req)
    assert job.generate_shorts is False


def test_job_create_generate_shorts_inherited_default(tmp_path):
    orc = Orchestrator()
    req = JobCreate(topic="cats")
    job = orc.create_job(req)
    assert job.generate_shorts is True


@pytest.mark.asyncio
async def test_s10_shorts_skips_when_disabled(tmp_path):
    from backend.stages import s10_shorts
    from backend.stage_context import StageContext

    job = Job(id="t1", topic="cats", generate_shorts=False)
    job.scenes = [Scene(id=1, narration="cats rule", video_path=str(tmp_path / "v1.mp4"), status="done")]
    ctx = StageContext(job, mock=True)
    res = await s10_shorts.run(job, ctx)
    assert res.current_stage == "shorts"
    assert res.stage_history[-1]["stage"] == "shorts"
    assert len(res.shorts) == 0


@pytest.mark.asyncio
async def test_s10_shorts_runs_when_enabled(tmp_path):
    from backend.stages import s10_shorts
    from backend.stage_context import StageContext
    from backend.ffmpeg_utils import concat_videos
    from backend.mock_engine import make_mock_clip

    job = Job(id="t2", topic="cats", generate_shorts=True, auto_approve_scenes=True)
    ctx = StageContext(job, mock=True)
    scenes = []
    for i in range(1, 7):
        v = ctx.video_dir / f"scene_{i:03d}.mp4"
        make_mock_clip(v, duration=2.5)
        scenes.append(Scene(id=i, narration=f"scene {i}", video_path=str(v), status="done", approved=True))
    job.scenes = scenes
    res = await s10_shorts.run(job, ctx)
    assert len(res.shorts) == 6


def test_generate_shorts_config_persist(tmp_path, monkeypatch):
    import backend.config as cfg
    monkeypatch.setattr(cfg, "CONFIG_FILE", tmp_path / "jimvids_config.json")
    saved = cfg.save_config({"generate_shorts": False})
    import json
    on_disk = json.loads((tmp_path / "jimvids_config.json").read_text())
    assert saved["generate_shorts"] is False
    assert on_disk["generate_shorts"] is False
