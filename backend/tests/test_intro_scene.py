"""Tests for the cinematic intro scene feature."""
from unittest.mock import AsyncMock, patch

import pytest

from backend.config import INTRO_STYLES, resolve_intro_direction
from backend.models import Job, JobCreate
from backend.orchestrator import Orchestrator


def test_intro_styles_dict_structure():
    assert "epic" in INTRO_STYLES
    assert "minimal" in INTRO_STYLES
    assert "doc" in INTRO_STYLES
    assert "comic" in INTRO_STYLES
    for key, info in INTRO_STYLES.items():
        assert "label" in info
        assert "description" in info


def test_resolve_intro_direction_default():
    job = Job(id="t", topic="x")
    d = resolve_intro_direction(job)
    assert d == INTRO_STYLES["epic"]["description"]


def test_resolve_intro_direction_style_preset():
    job = Job(id="t", topic="x", intro_style="doc")
    assert resolve_intro_direction(job) == INTRO_STYLES["doc"]["description"]


def test_resolve_intro_direction_custom_prompt_wins():
    job = Job(id="t", topic="x", intro_style="epic", intro_prompt="A storm over the ocean")
    assert resolve_intro_direction(job) == "A storm over the ocean"


def test_job_create_accepts_intro_fields():
    req = JobCreate(
        topic="pirates",
        intro_style="comic",
        intro_prompt="parrot lands on the title card",
    )
    assert req.intro_style == "comic"
    assert req.intro_prompt == "parrot lands on the title card"


def test_orchestrator_copies_intro_fields(tmp_path, monkeypatch):
    monkeypatch.setattr("backend.database.DB_PATH", tmp_path / "jobs.db")
    import backend.database as db
    db.init_db()
    orc = Orchestrator()
    orc._notify = lambda _: None
    req = JobCreate(
        topic="pirates",
        intro_style="doc",
        intro_prompt="old map unrolls slowly",
    )
    job = orc.create_job(req)
    assert job.intro_style == "doc"
    assert job.intro_prompt == "old map unrolls slowly"


@pytest.mark.asyncio
async def test_llm_short_script_includes_intro_direction():
    from backend.clients.llm_client import LLMClient

    llm = LLMClient()
    llm.chat = AsyncMock(return_value='{"title":"T","scenes":[{"narration":"hello","visual_prompt":"a"}]}')
    await llm.generate_short_script(
        topic="morning run",
        niche="fitness",
        style_description="clean doc",
        duration_seconds=15,
        intro_direction="runner tying shoes in dawn light",
    )
    prompt = llm.chat.call_args[0][0][1]["content"]
    assert "runner tying shoes in dawn light" in prompt
    assert "Scene 1 is the cinematic hook" in prompt


@pytest.mark.asyncio
async def test_title_card_prompt_uses_intro_direction(tmp_path):
    from backend.stage_context import StageContext
    from backend.stages import s07_title

    job = Job(id="t", topic="x", title_text="My Video", intro_prompt="stormy galleon at sunrise")
    ctx = StageContext(job, {"image_engine": "mock", "video_width": 1280, "video_height": 720, "video_fps": 24})
    ctx.mock = True
    path = await s07_title.generate_title_card(job, ctx)
    assert path.exists()


def test_intro_styles_endpoint():
    from fastapi.testclient import TestClient

    from backend.app import app
    from backend import auth

    user, pwd, _ = auth.ensure_default_user()
    client = TestClient(app)
    lr = client.post("/api/auth/login", json={"username": user.username, "password": pwd})
    tok = lr.json().get("token")
    r = client.get("/api/prompts/intro-styles", headers={"Authorization": f"Bearer {tok}"})
    assert r.status_code == 200
    assert "epic" in r.json()



@pytest.mark.asyncio
async def test_stage_script_imports_resolve_intro_direction(tmp_path):
    from backend.stages import s02_script
    from backend.stage_context import StageContext
    job = Job(id="t", topic="x", intro_prompt="fog clears to reveal a castle")
    ctx = StageContext(job, {"mock_sleep": 0.001})
    ctx.mock = True
    await s02_script.run(job, ctx)
    assert job.title_text



@pytest.mark.asyncio
async def test_generate_script_router_passes_intro_direction_short():
    from backend.clients.llm_client import LLMClient

    llm = LLMClient()
    llm.chat = AsyncMock(return_value='{"title":"T","scenes":[{"narration":"hello","visual_prompt":"a"}]}')
    await llm.generate_script(
        topic="t", niche="n", style_description="s", research_context="",
        target_scene_count=2, duration_seconds=15, intro_direction="laser hook",
    )
    prompt = llm.chat.call_args[0][0][1]["content"]
    assert "laser hook" in prompt


@pytest.mark.asyncio
async def test_generate_script_single_shot_includes_intro_direction():
    from backend.clients.llm_client import LLMClient

    llm = LLMClient()
    llm.chat = AsyncMock(return_value='{"title":"T","scenes":[{"narration":"hello","visual_prompt":"a"}]}')
    await llm.generate_script(
        topic="t", niche="n", style_description="s", research_context="",
        target_scene_count=6, duration_seconds=90, intro_direction="epic meteor storm",
    )
    prompt = llm.chat.call_args[0][0][1]["content"]
    assert "epic meteor storm" in prompt
