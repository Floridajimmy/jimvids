import pytest
from fastapi.testclient import TestClient

from backend.app import app
from backend.config import load_config, save_config

client = TestClient(app)


@pytest.fixture(autouse=True)
def _open_auth():
    save_config({**load_config(), "auth_required": False})
    yield
    save_config({**load_config(), "auth_required": True})


def test_api_preflight():
    r = client.get("/api/preflight")
    assert r.status_code == 200
    data = r.json()
    assert "checks" in data
    assert any(c["id"] == "ffmpeg" for c in data["checks"])


def test_api_config_roundtrip():
    r = client.get("/api/config")
    assert r.status_code == 200
    cfg = r.json()
    assert "comfyui_url" in cfg
    r2 = client.put("/api/config", json={"vram_headroom_gb": 6.0})
    assert r2.status_code == 200
    assert r2.json()["vram_headroom_gb"] == 6.0


def test_api_presets():
    r = client.get("/api/presets")
    assert r.status_code == 200
    assert len(r.json()) >= 1


def test_api_job_lifecycle():
    r = client.post(
        "/api/jobs", json={"topic": "Black holes explained", "auto_approve_script": False}
    )
    assert r.status_code == 200
    job = r.json()
    jid = job["id"]
    r2 = client.get(f"/api/jobs/{jid}")
    assert r2.status_code == 200
    r3 = client.post(f"/api/jobs/{jid}/pause")
    assert r3.status_code == 200
    r4 = client.delete(f"/api/jobs/{jid}")
    assert r4.status_code == 200


def test_api_gpu():
    r = client.get("/api/gpu")
    assert r.status_code == 200
    assert "vram_total_gb" in r.json()



@pytest.mark.asyncio
async def test_stage_voice_runs_with_no_elevenlabs_without_nameerror(tmp_path, monkeypatch):
    from backend.stages import s03_voice
    from backend.models import Job, Scene
    from backend.stage_context import StageContext
    import asyncio
    job = Job(id="vt", topic="t", scenes=[Scene(id=1, narration="test narration"), Scene(id=2, narration="test two")])
    cfg = {"elevenlabs_voice_id": "21m00Tcm4TlvDq8ikWAM"}
    ctx = StageContext(job, cfg, mock=False)
    ctx.audio_dir = tmp_path / "jobs" / "vt" / "audio"
    ctx.audio_dir.mkdir(parents=True, exist_ok=True)
    class FakeEleven:
        async def is_valid(self):
            return False, "no key"
        async def text_to_speech(self, *a, **kw):
            raise AssertionError("should not be called when invalid")
    ctx.eleven = FakeEleven()
    out = await s03_voice.run(job, ctx)
    assert len(out.scenes) == 2
    assert all(s.audio_path for s in out.scenes)
