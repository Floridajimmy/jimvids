"""Tests for JimVids v0.3.0: live ETA countdowns, character consistency profiles,
format chips, RunPod routing, concert mode, female voice default, measured render speed."""
import pytest
from fastapi.testclient import TestClient

import backend.config as cfgmod
import backend.database as db
from backend import auth
from backend.app import app
from backend.models import CharacterProfile, JobCreate
from backend.stages import s05_visuals as visuals_mod
from backend.clients import ltx25_cli as ltx_mod


@pytest.fixture(autouse=True)
def allow_unauthed(monkeypatch):
    monkeypatch.setattr(auth, "get_current_user",
                        lambda r=None: auth.User(id=0, username="test", role="admin",
                                                     created_at="", last_login_at=None))
    yield


# ---------------- ETA calculation ----------------

def test_calc_eta_from_measured_baseline():
    eta = visuals_mod.calc_eta(scene_step=0, total_scenes=10, done_scenes=0)
    assert eta.scene_steps_total == 8
    # 8 steps * 212.51s = ~1700s per clip; total 17000s
    assert abs(eta.scene_eta_seconds - round(8 * 212.51)) <= 1
    assert abs(eta.total_eta_seconds - round(10 * 8 * 212.51)) <= 2
    assert "per clip" in eta.speed_label
    assert eta.finishes_at


def test_calc_eta_step_progress():
    eta = visuals_mod.calc_eta(scene_step=4, total_scenes=5, done_scenes=1)
    # remaining in this scene: 4 steps * 212.51 = 850
    assert abs(eta.scene_eta_seconds - round(4 * 212.51)) <= 1
    assert eta.scene_eta_seconds < eta.total_eta_seconds
    assert eta.scene_current == 2


# ---------------- Characters CRUD ----------------

def test_character_crud_db():
    c = db.save_character(
        CharacterProfile(
            name="Rusty the Dog",
            lora_filename="rusty_ltx25_rank64.safetensors",
            trigger_word="rusty",
            style="bold line cartoon, children's TV series",
            negative_prompt="photorealistic, gritty, dark",
            notes="Episode ideas: the dog's cross-country journey",
        )
    )
    assert c.id
    chars = db.list_characters()
    assert any(x.name == "Rusty the Dog" for x in chars)
    got = db.get_character(c.id)
    assert got and got.trigger_word == "rusty"
    assert db.delete_character(c.id)
    assert not any(x.id == c.id for x in db.list_characters())


def test_characters_api():
    client = TestClient(app)
    r = client.post(
        "/api/characters",
        json={
            "name": "Host Sarah",
            "lora_filename": "sarah_host.safetensors",
            "trigger_word": "sarah",
            "style": "clean YouTube presenter look",
            "negative_prompt": "ugly faces, bad hands",
        },
    )
    assert r.status_code == 200
    cid = r.json()["id"]

    r = client.get("/api/characters")
    assert r.status_code == 200
    names = [x["name"] for x in r.json()]
    assert "Host Sarah" in names

    r = client.delete(f"/api/characters/{cid}")
    assert r.status_code == 200
    r = client.get("/api/characters")
    names = [x["name"] for x in r.json()]
    assert "Host Sarah" not in names


# ---------------- Style presets + formats ----------------

def test_new_style_presets_seeded():
    presets = {p.id: p for p in db.list_presets()}
    assert "cartoon-fun" in presets
    assert "concert-live" in presets
    # verified LTX rule: 8 steps, cfg=1.0 for distilled checkpoint
    assert presets["cartoon-fun"].ltx_steps == 8
    assert presets["cartoon-fun"].ltx_cfg == 1.0


# ---------------- Per-scene target + resolution ----------------

def test_scene_target_and_resolution_toggles():
    client = TestClient(app)
    r = client.post(
        "/api/jobs",
        json={"topic": "Per scene targeting test", "auto_approve_script": True,
              "auto_approve_scenes": True, "target_duration_seconds": 15},
    )
    job_id = r.json()["id"]
    from backend.models import Scene
    from backend.orchestrator import orchestrator
    orchestrator.update_script(job_id, scenes=[Scene(id=1, narration="hi", visual_prompt="a dog")])

    r = client.post(f"/api/jobs/{job_id}/scenes/1/target", json={"target": "runpod"})
    assert r.status_code == 200
    assert r.json()["target"] == "runpod"

    r = client.post(f"/api/jobs/{job_id}/scenes/1/target", json={"target": "local"})
    assert r.status_code == 200
    assert r.json()["target"] == "local"

    r = client.post(f"/api/jobs/{job_id}/scenes/1/resolution", json={"resolution": "preview"})
    assert r.status_code == 200
    assert r.json()["render_resolution"] == "preview"

    r = client.post(f"/api/jobs/{job_id}/scenes/1/resolution", json={"resolution": None})
    assert r.status_code == 200
    assert r.json()["render_resolution"] is None


def test_master_runpod_and_render_resolution():
    client = TestClient(app)
    r = client.post(
        "/api/jobs",
        json={"topic": "Master runpod test", "auto_approve_script": True,
              "auto_approve_scenes": True, "target_duration_seconds": 15},
    )
    job_id = r.json()["id"]

    r = client.post(f"/api/jobs/{job_id}/send-all-to-runpod", json={"value": True})
    assert r.status_code == 200
    assert r.json()["send_all_to_runpod"] is True

    r = client.post(f"/api/jobs/{job_id}/render-resolution", json={"resolution": "preview"})
    assert r.status_code == 200
    assert r.json()["render_resolution"] == "preview"


# ---------------- Native LTX wrapper ----------------

def test_native_ltx_wrapper_contract():
    avail = ltx_mod.check_available()
    assert "available" in avail
    assert "measured_seconds_per_step" in avail
    assert abs(avail["measured_seconds_per_step"] - 212.51) < 0.01

    assert ltx_mod.resolution_dims("full") == (1024, 576)
    assert ltx_mod.resolution_dims("preview") == (768, 512)
    assert ltx_mod.resolution_dims("draft") == (512, 320)
    assert ltx_mod.frame_count(6) % 8 == 1
    assert ltx_mod.frame_count(6) == 145


# ---------------- Female voice default ----------------

def test_female_voice_marked():
    voices = TestClient(app).get("/api/elevenlabs/voices").json()
    female = [v for v in voices if v.get("recommended_female")]
    assert female, "at least one voice flagged recommended_female"


# ---------------- Genre catalogue ----------------

def test_genres():
    gs = TestClient(app).get("/api/genres").json()
    keys = {g["key"] for g in gs}
    assert {"country", "rap", "rock", "pop"}.issubset(keys)
    assert all("style_suffix" in g for g in gs)


# ---------------- LoRA scanner endpoint ----------------

def test_loras_endpoint_returns_list():
    r = TestClient(app).get("/api/loras")
    assert r.status_code == 200
    assert isinstance(r.json(), list)


# ---------------- Measured speed advisory in config ----------------

def test_measured_speed_in_default_config():
    cfg = cfgmod.load_config()
    assert abs(float(cfg.get("measured_seconds_per_step", 0)) - 212.51) < 0.01
    assert cfg.get("render_engine") == "native_ltx"


# ---------------- Mock concert job ----------------

def test_concert_job_mock(tmp_path):
    import wave, struct
    song = tmp_path / "song.wav"
    with wave.open(str(song), "w") as w:
        w.setnchannels(1)
        w.setsampwidth(2)
        w.setframerate(44100)
        w.writeframes(struct.pack("<h", 0) * 44100 * 12)

    client = TestClient(app)
    with open(song, "rb") as fh:
        r = client.post(
            "/api/jobs/concert",
            files={"song": ("song.wav", fh, "audio/wav")},
            data={"genre": "country", "venue": "outdoor_festival", "drone_intro": "true"},
        )
    assert r.status_code == 200
    j = r.json()
    assert j["style_format"] == "concert"
    assert j["music_track"]
    assert len(j["scenes"]) >= 2
    prompts = "\n".join(s["visual_prompt"] for s in j["scenes"])
    assert "drone" in prompts.lower() or "sky" in prompts.lower()
