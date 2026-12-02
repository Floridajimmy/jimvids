"""Tests for the Prompt Studio feature: custom visual style prompts,
negative prompt sets, and AI prompt polish endpoint."""
import pytest
from fastapi.testclient import TestClient
from backend.app import app
from backend.config import NEGATIVE_PROMPT_SETS, resolve_negative_prompt
from backend.models import Job, Scene
from backend.stages.s05_visuals import _build_full_prompt
from backend.auth import create_user, create_session
import uuid


def _authed_client():
    u, _ = create_user(f"t_{uuid.uuid4().hex[:6]}", "secret")
    tok = create_session(u)
    c = TestClient(app)
    c.headers.update({"Authorization": f"Bearer {tok.token}"})
    return c


def test_build_full_prompt_includes_custom_visual_style_prompt():
    job = Job(id="t1", topic="x", visual_style_prompt="shot on 35mm film, anamorphic flares")
    sc = Scene(id=1, visual_prompt="a man walks into a diner")
    out = _build_full_prompt(job, sc, None)
    assert "shot on 35mm film, anamorphic flares" in out
    assert out.startswith("a man walks into a diner")


def test_build_full_prompt_omits_when_empty():
    job = Job(id="t1", topic="x", visual_style_prompt="")
    sc = Scene(id=1, visual_prompt="base scene")
    out = _build_full_prompt(job, sc, None)
    assert out == "base scene"


def test_negative_prompt_sets_structure():
    assert "default" in NEGATIVE_PROMPT_SETS
    assert "cinematic" in NEGATIVE_PROMPT_SETS
    assert "cartoon" in NEGATIVE_PROMPT_SETS
    assert "no_text" in NEGATIVE_PROMPT_SETS
    assert "strict" in NEGATIVE_PROMPT_SETS


def test_resolve_negative_prompt():
    job = Job(id="t1", topic="x", negative_prompt_set="cinematic")
    assert "flat lighting" in resolve_negative_prompt(job)
    job = Job(id="t1", topic="x", negative_prompt_set="custom", negative_prompt_custom="foo, bar")
    assert resolve_negative_prompt(job) == "foo, bar"
    job = Job(id="t1", topic="x", negative_prompt_set="custom", negative_prompt_custom="")
    assert resolve_negative_prompt(job) == NEGATIVE_PROMPT_SETS["default"]
    job = Job(id="t1", topic="x", negative_prompt_set="nonexistent")
    assert resolve_negative_prompt(job) == NEGATIVE_PROMPT_SETS["default"]


def test_get_negatives_endpoint():
    c = _authed_client()
    r = c.get("/api/prompts/negatives")
    assert r.status_code == 200
    assert "cinematic" in r.json()


def test_polish_endpoint(monkeypatch):
    from backend.clients import llm_client as lc

    class _FakeLLM:
        def available(self):
            return True

        async def chat(self, messages, temperature=0.7):
            return "shot on 35mm film, shallow depth of field, anamorphic flares"

    monkeypatch.setattr(lc, "LLMClient", _FakeLLM)
    # also patch inside app endpoint where LLMClient is imported from module
    import backend.app as app_mod
    monkeypatch.setattr(app_mod, "LLMClient", _FakeLLM, raising=False)
    c = _authed_client()
    r = c.post("/api/prompts/polish", json={"prompt": "make it look cinematic"})
    assert r.status_code == 200
    assert "35mm" in r.json()["polished"]


def test_job_create_persists_prompt_fields():
    c = _authed_client()
    r = c.post(
        "/api/jobs",
        json={
            "topic": "test prompt fields",
            "style_format": "cinematic",
            "visual_style_prompt": "anamorphic flares, teal and orange",
            "negative_prompt_set": "cinematic",
            "negative_prompt_custom": None,
        },
    )
    assert r.status_code == 200, r.text
    data = r.json()
    assert data["visual_style_prompt"] == "anamorphic flares, teal and orange"
    assert data["negative_prompt_set"] == "cinematic"
    assert data["style_format"] == "full_motion"  # normalized
