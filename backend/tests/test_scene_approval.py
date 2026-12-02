import asyncio
from pathlib import Path
import pytest
from httpx import ASGITransport, AsyncClient
from backend import database as db
from backend.app import app
from backend.config import load_config, save_config
from backend.models import Chapter, JobCreate, Scene
from backend.orchestrator import orchestrator
from backend.stage_context import StageContext


@pytest.fixture(autouse=True)
def _tmp_db(tmp_path, monkeypatch):
    monkeypatch.setattr(db, "DB_PATH", tmp_path / "test.db")
    db.init_db()
    save_config({**load_config(), "auth_required": False})
    yield
    save_config({**load_config(), "auth_required": True})


@pytest.fixture
def client():
    transport = ASGITransport(app=app)
    return AsyncClient(transport=transport, base_url="http://test")


@pytest.mark.asyncio
async def test_scene_review_gate_pauses_before_title():
    job = orchestrator.create_job(
        JobCreate(topic="Cold plunges", auto_approve_script=True, auto_approve_scenes=False)
    )
    task = asyncio.create_task(orchestrator._run(job.id))
    await asyncio.wait_for(task, timeout=180)
    reloaded = db.load_job(job.id)
    assert reloaded.status == "paused"
    assert reloaded.current_stage == "review"
    assert not reloaded.scenes_approved
    # every scene is rendered though
    done = [s for s in reloaded.scenes if s.status == "done"]
    assert len(done) == len(reloaded.scenes)


@pytest.mark.asyncio
async def test_approve_scenes_and_continue():
    job = orchestrator.create_job(
        JobCreate(topic="Meditation", auto_approve_script=True, auto_approve_scenes=False)
    )
    task = asyncio.create_task(orchestrator._run(job.id))
    await asyncio.wait_for(task, timeout=180)
    reloaded = db.load_job(job.id)
    # approve only first 6 scenes
    six = [s.id for s in reloaded.scenes[:6]]
    orchestrator.approve_scenes_and_continue(job.id, six)
    await asyncio.sleep(1)
    t = orchestrator._running_tasks.get(job.id)
    if t:
        await asyncio.wait_for(t, timeout=240)
    final = db.load_job(job.id)
    assert final.status == "completed"
    assert final.scenes_approved
    assert sum(1 for s in final.scenes if s.approved) == 6
    assert (Path(final.export_dir) / "long.mp4").exists()


@pytest.mark.asyncio
async def test_batch_approve_unapprove_api(client):
    job = orchestrator.create_job(
        JobCreate(topic="Batch test", auto_approve_script=True, auto_approve_scenes=False)
    )
    # mock scenes
    job.scenes = [Scene(id=i, narration=f"scene {i}") for i in range(1, 11)]
    db.save_job(job)

    r = await client.post(f"/api/jobs/{job.id}/scenes/batch", json={"action": "approve", "scene_ids": [1, 3, 5]})
    assert r.status_code == 200
    data = r.json()
    approved = {s["id"] for s in data["scenes"] if s["approved"]}
    assert approved == {1, 3, 5}

    r = await client.post(f"/api/jobs/{job.id}/scenes/batch", json={"action": "unapprove", "scene_ids": [1, 3]})
    assert r.status_code == 200
    approved = {s["id"] for s in r.json()["scenes"] if s["approved"]}
    assert approved == {5}


@pytest.mark.asyncio
async def test_per_scene_toggle_endpoints(client):
    job = orchestrator.create_job(JobCreate(topic="Toggle test", auto_approve_script=True))
    job.scenes = [Scene(id=1, narration="scene 1"), Scene(id=2, narration="scene 2")]
    db.save_job(job)

    r = await client.post(f"/api/jobs/{job.id}/scenes/1/approve")
    assert r.status_code == 200
    assert r.json()["approved"] is True

    r = await client.post(f"/api/jobs/{job.id}/scenes/1/unapprove")
    assert r.status_code == 200
    assert r.json()["approved"] is False


@pytest.mark.asyncio
async def test_stitch_filters_scenes_by_approval(tmp_path):
    from backend.stages import s09_stitch

    job = orchestrator.create_job(
        JobCreate(topic="Stitch filter", auto_approve_script=True, auto_approve_scenes=False)
    )
    ctx = StageContext(job)
    # Create fake mock clips for 4 scenes, approve only 2
    from backend.mock_engine import make_mock_clip

    for i in range(1, 5):
        vp = ctx.video_dir / f"scene_{i:03d}.mp4"
        make_mock_clip(vp, duration=2.0, seed=i)
        job.scenes.append(
            Scene(id=i, narration=f"scene {i}", video_path=str(vp), status="done", approved=(i in (1, 2)))
        )
    job.style_preset = "cinematic"
    db.save_job(job)
    job = await s09_stitch.run(job, ctx)
    assert job.long_video_path is not None
    assert Path(job.long_video_path).exists()


@pytest.mark.asyncio
async def test_batch_reroll_sequentially():
    job = orchestrator.create_job(JobCreate(topic="Batch reroll test", auto_approve_script=True))
    job.scenes = [
        Scene(id=1, narration="scene 1"),
        Scene(id=2, narration="scene 2"),
        Scene(id=3, narration="scene 3"),
    ]
    db.save_job(job)
    results = await orchestrator.reroll_scenes_batch(job.id, [1, 2])
    assert len(results) == 2
    assert results[0].reroll_count == 1
    assert results[1].reroll_count == 1
    reloaded = db.load_job(job.id)
    assert not reloaded.scenes[0].approved
    assert not reloaded.scenes[1].approved


@pytest.mark.asyncio
async def test_midjob_auto_approve_toggle(client):
    job = orchestrator.create_job(
        JobCreate(topic="Toggle test", auto_approve_script=True, auto_approve_scenes=False)
    )
    r = await client.patch(f"/api/jobs/{job.id}", json={"auto_approve_scenes": True})
    assert r.status_code == 200
    assert r.json()["auto_approve_scenes"] is True
    reloaded = db.load_job(job.id)
    assert reloaded.auto_approve_scenes is True


def test_config_auto_approve_default_propagates():
    save_config({"auto_approve_scenes": True})
    job = orchestrator.create_job(JobCreate(topic="Default test"))
    assert job.auto_approve_scenes is True
    save_config({"auto_approve_scenes": False})
    job2 = orchestrator.create_job(JobCreate(topic="Default test 2"))
    assert job2.auto_approve_scenes is False
