"""Tests for the direct AI image generation subsystem."""
from __future__ import annotations
import asyncio
from pathlib import Path
from unittest.mock import AsyncMock, patch
import pytest

from backend.clients.direct_image import direct_image_available, generate_image
from backend.config import load_config, save_config, BASE_DIR


def test_direct_image_config_defaults(tmp_path, monkeypatch):
    monkeypatch.chdir(tmp_path)
    import backend.config as cfg
    monkeypatch.setattr(cfg, "CONFIG_FILE", tmp_path / "jimvids_config.json")
    d = cfg.load_config()
    print("LOADED", d.get("image_engine"), "FILE", (tmp_path / "jimvids_config.json").exists())
    assert d.get("image_engine") == "direct"
    assert d.get("image_model") == "flux-schnell"
    assert d.get("video_model_tier") == "22b"


def test_direct_image_config_persist(tmp_path, monkeypatch):
    import backend.config as cfg
    monkeypatch.setattr(cfg, "CONFIG_FILE", tmp_path / "jimvids_config.json")
    saved = cfg.save_config({"image_engine": "comfyui", "image_model": "sdxl-turbo", "video_model_tier": "distilled-lora"})
    import json
    on_disk = json.loads((tmp_path / "jimvids_config.json").read_text())
    assert saved["image_engine"] == "comfyui"
    assert on_disk["image_engine"] == "comfyui"
    assert on_disk["image_model"] == "sdxl-turbo"
    assert on_disk["video_model_tier"] == "distilled-lora"


def test_direct_image_available_returns_tuple():
    ok, msg = direct_image_available()
    assert isinstance(ok, bool)
    assert isinstance(msg, str)


@pytest.mark.asyncio
async def test_generate_image_graceful_on_failure(tmp_path):
    # Running the CLI when diffusers is not installed should return False (not crash)
    out = tmp_path / "test.png"
    result = await generate_image("a red apple", out, timeout=30)
    assert result is False


@pytest.mark.asyncio
async def test_generate_image_success_mock(tmp_path, monkeypatch):
    out = tmp_path / "test.png"

    async def fake_proc(*cmd, **kw):
        out.write_bytes(b"PNG" + b"x" * 6000)
        proc = AsyncMock()
        proc.returncode = 0
        proc.communicate = AsyncMock(return_value=(b"SAVED", b""))
        return proc

    monkeypatch.setattr("asyncio.create_subprocess_exec", fake_proc)
    result = await generate_image("a red apple", out, timeout=30)
    assert result is True
    assert out.exists()
