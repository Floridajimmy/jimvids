"""Tests that the mock/simulation toggle persists through config, API, and launcher."""
from __future__ import annotations
import pytest

import json
import os
import sys
from pathlib import Path
from unittest.mock import patch

from fastapi.testclient import TestClient

from backend import app as app_mod
from backend import auth
from backend import config as cfgmod
from backend.config import load_config, save_config
import run as launcher


def _auth_headers(client):
    auth.ensure_default_user()
    creds = json.loads(auth.CREDENTIALS_FILE.read_text())
    lr = client.post(
        "/api/auth/login",
        json={"username": "admin", "password": creds["password"]},
    )
    assert lr.status_code == 200, lr.text
    return {"Authorization": f"Bearer {lr.json()['token']}"}


def test_mock_toggle_persists_in_json(tmp_path, monkeypatch):
    monkeypatch.setattr(cfgmod, "CONFIG_FILE", tmp_path / "jimvids_config.json")
    save_config({"mock_mode": True})
    assert load_config()["mock_mode"] is True
    save_config({"mock_mode": False})
    assert load_config()["mock_mode"] is False
    assert json.loads((tmp_path / "jimvids_config.json").read_text())["mock_mode"] is False


def test_put_config_persists_mock_false_through_api(tmp_path, monkeypatch):
    monkeypatch.setattr(cfgmod, "CONFIG_FILE", tmp_path / "jimvids_config.json")
    save_config({"mock_mode": True})
    client = TestClient(app_mod.app)
    h = _auth_headers(client)
    r = client.put("/api/config", json={"mock_mode": False}, headers=h)
    assert r.status_code == 200
    assert r.json()["mock_mode"] is False
    assert client.get("/api/config", headers=h).json()["mock_mode"] is False
    disk = json.loads((tmp_path / "jimvids_config.json").read_text())
    assert disk["mock_mode"] is False


def test_env_var_is_default_only_and_cleared_on_mock_mode_write(tmp_path, monkeypatch):
    monkeypatch.setattr(cfgmod, "CONFIG_FILE", tmp_path / "jimvids_config.json")
    monkeypatch.setenv("JIMVIDS_MOCK", "1")
    assert load_config()["mock_mode"] is True
    save_config({"mock_mode": False})
    assert load_config()["mock_mode"] is False
    assert os.getenv("JIMVIDS_MOCK") is None


def test_launcher_no_mock_flag(tmp_path, monkeypatch):
    monkeypatch.setattr(cfgmod, "CONFIG_FILE", tmp_path / "jimvids_config.json")
    save_config({"mock_mode": True})
    monkeypatch.setattr(sys, "argv", ["run.py", "--no-mock", "--no-browser"])
    with patch("uvicorn.run"):
        launcher.main()
    assert load_config()["mock_mode"] is False


def test_launcher_mock_flag(tmp_path, monkeypatch):
    monkeypatch.setattr(cfgmod, "CONFIG_FILE", tmp_path / "jimvids_config.json")
    save_config({"mock_mode": False})
    monkeypatch.setattr(sys, "argv", ["run.py", "--mock", "--no-browser"])
    with patch("uvicorn.run"):
        launcher.main()
    assert load_config()["mock_mode"] is True


def test_launcher_ignores_empty_ps_args(tmp_path, monkeypatch):
    monkeypatch.setattr(cfgmod, "CONFIG_FILE", tmp_path / "jimvids_config.json")
    save_config({"mock_mode": False})
    # PowerShell splats an empty-string positional argument when $Args is blank
    monkeypatch.setattr(sys, "argv", ["run.py", ""])
    with patch("uvicorn.run"):
        launcher.main()
    assert load_config()["mock_mode"] is False


def test_llm_model_env_is_default_only(tmp_path, monkeypatch):
    monkeypatch.setattr(cfgmod, "CONFIG_FILE", tmp_path / "jimvids_config.json")
    monkeypatch.setenv("LLM_MODEL", "qwen2.5:14b-instruct")
    assert load_config()["llm_model"] == "qwen2.5:14b-instruct"
    save_config({"llm_model": "qwen3.8:27b-64k"})
    assert load_config()["llm_model"] == "qwen3.8:27b-64k"


def test_put_config_llm_model_through_api(tmp_path, monkeypatch):
    monkeypatch.setattr(cfgmod, "CONFIG_FILE", tmp_path / "jimvids_config.json")
    monkeypatch.setenv("LLM_MODEL", "qwen2.5:14b-instruct")
    client = TestClient(app_mod.app)
    h = _auth_headers(client)
    r = client.put("/api/config", json={"llm_model": "qwen3.8:27b-64k"}, headers=h)
    assert r.status_code == 200
    assert r.json()["llm_model"] == "qwen3.8:27b-64k"
    assert client.get("/api/config", headers=h).json()["llm_model"] == "qwen3.8:27b-64k"


def test_style_format_cinematic_accepted_and_normalized():
    from fastapi.testclient import TestClient
    from backend.app import app
    from backend.auth import create_user, create_session
    import uuid
    u, _ = create_user(f"t_{uuid.uuid4().hex[:6]}", "secret")
    tok = create_session(u)
    headers = {"Authorization": f"Bearer {tok.token}"}
    r = TestClient(app).post("/api/jobs", json={"topic": "test cinematic format", "style_format": "cinematic"}, headers=headers)
    assert r.status_code == 200, r.text
    assert r.json()["style_format"] == "full_motion"


def test_endpoint_id_sanitized_on_save():
    import backend.config as cfg
    out = cfg.save_config({"runpod_endpoint_id": "79i2pygu3e6aym?tab=builds"})
    assert out["runpod_endpoint_id"] == "79i2pygu3e6aym"


@pytest.mark.parametrize("raw, expected", [
    ("79i2pygu3e6aym?tab=builds", "79i2pygu3e6aym"),
    ("https://runpod.io/console/serverless/user/endpoint/79i2pygu3e6aym?tab=builds", "79i2pygu3e6aym"),
    ("79i2pygu3e6aym", "79i2pygu3e6aym"),
    (" 79i2pygu3e6aym/ ", "79i2pygu3e6aym"),
    ("", ""),
])
def test_clean_endpoint(raw, expected):
    from backend.clients.runpod_client import _clean_endpoint
    assert _clean_endpoint(raw) == expected



def test_job_save_load_unicode_safe(tmp_path, monkeypatch):
    monkeypatch.setattr("backend.database.DB_PATH", tmp_path / "jobs.db")
    monkeypatch.setattr("backend.database.JOBS_DIR", tmp_path / "jobs")
    from backend import database as db
    from backend.models import Job
    db.init_db()
    job = Job(
        id="unitest",
        topic="▻ Lost Civilizations Beneath Antarctica? | Mysteries ► ▼ ★ ✓ — ’",
        title_text="▻ Antarctic Secrets",
    )
    db.save_job(job)
    loaded = db.load_job("unitest")
    assert loaded is not None
    assert "▻" in loaded.topic
