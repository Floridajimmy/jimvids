"""Tests for chapter-based and timeframe-driven scripting."""

from __future__ import annotations

import httpx
import pytest
from backend.app import app
from backend.config import load_config, save_config


@pytest.fixture(autouse=True)
def _open_auth():
    save_config({**load_config(), "auth_required": False})
    yield
    save_config({**load_config(), "auth_required": True})
from backend.mock_engine import get_mock_script
from backend.models import Job
from backend.stage_context import StageContext
from backend.stages import s02_script


def test_target_scene_counts():
    assert s02_script.target_scenes_for_duration(15) == 2
    assert s02_script.target_scenes_for_duration(30) == 3
    assert s02_script.target_scenes_for_duration(45) == 5
    assert s02_script.target_scenes_for_duration(60) == 6
    assert s02_script.target_scenes_for_duration(120) >= 11
    assert s02_script.target_scenes_for_duration(600) >= 50
    assert s02_script.target_scenes_for_duration(1200) >= 100


def test_mock_script_modes():
    s15 = get_mock_script("topic", 15)
    assert len(s15["scenes"]) == 2

    s60 = get_mock_script("topic", 60)
    assert len(s60["scenes"]) == 6

    med = get_mock_script("topic", 300)
    assert len(med["scenes"]) == 10

    ch = get_mock_script("topic", 600)
    assert len(ch["chapters"]) >= 3
    assert sum(c["scene_count"] for c in ch["chapters"]) == len(ch["scenes"])
    for sc in ch["scenes"]:
        assert sc["chapter_id"] is not None


@pytest.mark.asyncio
async def test_chapter_scene_ids_sequential():
    job = Job(id="t", topic="sleep science", target_duration_seconds=600)
    ctx = StageContext(job, mock=True)
    res = await s02_script.run(job, ctx)
    assert res.current_stage == "script"
    assert len(res.chapters) >= 3
    assert len(res.scenes) == sum(c.scene_count for c in res.chapters)
    ids = [s.id for s in res.scenes]
    assert ids == list(range(1, len(ids) + 1))


@pytest.mark.asyncio
async def test_short_form_script():
    job = Job(id="t", topic="quick tip", target_duration_seconds=30)
    ctx = StageContext(job, mock=True)
    res = await s02_script.run(job, ctx)
    assert len(res.scenes) == 3
    assert res.chapters == []


@pytest.mark.asyncio
async def test_word_split_per_scene_in_chapters():
    job = Job(id="t", topic="split test", target_duration_seconds=600)
    ctx = StageContext(job, mock=True)
    res = await s02_script.run(job, ctx)
    for s in res.scenes:
        assert len(s.narration.split()) <= s02_script.MAX_WORDS_PER_SCENE


@pytest.mark.asyncio
async def test_duration_presets_endpoint(isolated_db):
    transport = httpx.ASGITransport(app=app)
    async with httpx.AsyncClient(transport=transport, base_url="http://test") as c:
        r = await c.get("/api/duration-presets")
    assert r.status_code == 200
    presets = r.json()
    assert len(presets) >= 10
    labels = [p["label"] for p in presets]
    assert "15 seconds" in labels
    assert "20 minutes" in labels
    assert any(p["chapter_mode"] for p in presets)


@pytest.mark.asyncio
async def test_chapter_persistence_through_update_script(isolated_db):
    transport = httpx.ASGITransport(app=app)
    async with httpx.AsyncClient(transport=transport, base_url="http://test") as c:
        cr = await c.post(
            "/api/jobs",
            json={"topic": "dopamine detox", "target_duration_seconds": 600, "auto_approve_script": False},
        )
        job_id = cr.json()["id"]
        body = {
            "scenes": [{"id": 1, "narration": "Hook scene", "visual_prompt": "prompt 1", "chapter_id": 1, "status": "ready"}],
            "chapters": [{"id": 1, "title": "The Hook", "thesis": "grab attention", "visual_motif": "neon", "target_scenes": 8, "scene_start_id": 1, "scene_count": 1}],
        }
        r = await c.put(f"/api/jobs/{job_id}/script", json=body)
    assert r.status_code == 200
    job = r.json()
    assert len(job["chapters"]) == 1
    assert job["chapters"][0]["title"] == "The Hook"
    assert job["scenes"][0]["chapter_id"] == 1
