"""Tests for RunPod client multi-worker-style compatibility."""
import base64
import tempfile
from pathlib import Path
import pytest
import httpx
from backend.clients import runpod_client as rpc
from backend.clients.runpod_client import _download_output, check_available, render_scene_runpod

SAMPLE_MP4 = b"\x00\x00\x00 ftypisom"


def test_download_output_base64_data_url(tmp_path):
    data_url = "data:video/mp4;base64," + base64.b64encode(SAMPLE_MP4).decode("ascii")
    out = _download_output({"video": data_url}, tmp_path / "scene.mp4")
    assert out.exists()
    assert out.read_bytes() == SAMPLE_MP4


def test_download_output_raw_base64(tmp_path):
    out = _download_output({"video": base64.b64encode(SAMPLE_MP4).decode("ascii")}, tmp_path / "scene.mp4")
    assert out.read_bytes() == SAMPLE_MP4


def test_download_output_url_based(tmp_path):
    def handler(request: httpx.Request):
        return httpx.Response(200, content=SAMPLE_MP4)

    orig = httpx.Client

    def patched(*a, **kw):
        return orig(transport=httpx.MockTransport(handler))

    httpx.Client = patched
    try:
        out = _download_output({"video_url": "https://cdn.example.com/scene.mp4"}, tmp_path / "scene.mp4")
        assert out.read_bytes() == SAMPLE_MP4
    finally:
        httpx.Client = orig


def test_check_available_shape(monkeypatch):
    monkeypatch.setattr(rpc, "load_config", lambda: {"runpod_api_key": "rpa_x", "runpod_endpoint_id": "abc123def"})
    res = check_available()
    assert res["available"] is True
    assert res["endpoint_id"] == "abc123def"


def test_mock_runpod_fallback(tmp_path, monkeypatch):
    monkeypatch.setattr(rpc, "load_config", lambda: {"mock_mode": True, "runpod_api_key": "", "runpod_endpoint_id": ""})
    out = render_scene_runpod("job1", {"nodes": {}}, tmp_path / "scene.mp4")
    assert out.exists() and out.stat().st_size > 0



def test_check_available_includes_worker_type(monkeypatch):
    monkeypatch.setattr(rpc, "load_config", lambda: {
        "runpod_api_key": "rpa_x", "runpod_endpoint_id": "abc123def", "runpod_worker_type": "prompt",
    })
    res = check_available()
    assert res["worker_type"] == "prompt"


def test_fallback_retry_and_auto_learn(tmp_path, monkeypatch):
    calls = []
    statuses = {}
    saved = {}

    def handler(request: httpx.Request):
        url = str(request.url)
        if url.endswith("/run"):
            body = request.read().decode("utf-8")
            calls.append(body)
            # workflow-based payload -> fails; prompt-based -> completes
            if "prompt" in body:
                statuses["ok"] = {"status": "COMPLETED", "output": {"video": "data:video/mp4;base64," + base64.b64encode(SAMPLE_MP4).decode("ascii")}}
                return httpx.Response(200, json={"id": "ok"})
            return httpx.Response(200, json={"id": "bad"})
        if "/status/bad" in url:
            return httpx.Response(200, json={"status": "FAILED", "error": "Missing required field: prompt"})
        if "/status/ok" in url:
            return httpx.Response(200, json=statuses["ok"])
        return httpx.Response(404)

    orig = httpx.Client
    httpx.Client = lambda *a, **kw: orig(transport=httpx.MockTransport(handler))
    monkeypatch.setattr(rpc, "load_config", lambda: {
        "runpod_api_key": "rpa_x", "runpod_endpoint_id": "ep123", "runpod_worker_type": "auto",
    })
    monkeypatch.setattr(rpc, "save_config", lambda u: saved.update(u))
    try:
        out = render_scene_runpod(
            "job1", {"w": 1}, tmp_path / "scene.mp4",
            prompt_payload={"prompt": "cinematic"},
        )
        assert out.exists()
        assert len(calls) == 2            # workflow first, then prompt retry
        assert saved.get("runpod_worker_type") == "prompt"  # auto-learned!
    finally:
        httpx.Client = orig


def test_prompt_first_when_configured(tmp_path, monkeypatch):
    calls = []

    def handler(request: httpx.Request):
        url = str(request.url)
        if url.endswith("/run"):
            calls.append(request.read().decode("utf-8"))
            return httpx.Response(200, json={"id": "ok"})
        return httpx.Response(200, json={"status": "COMPLETED", "output": {"video": "data:video/mp4;base64," + base64.b64encode(SAMPLE_MP4).decode("ascii")}})

    orig = httpx.Client
    httpx.Client = lambda *a, **kw: orig(transport=httpx.MockTransport(handler))
    monkeypatch.setattr(rpc, "load_config", lambda: {
        "runpod_api_key": "rpa_x", "runpod_endpoint_id": "ep123", "runpod_worker_type": "prompt",
    })
    try:
        out = render_scene_runpod("job1", {"w": 1}, tmp_path / "scene.mp4", prompt_payload={"prompt": "cinematic"})
        assert out.exists()
        assert len(calls) == 1
        assert "cinematic" in calls[0]   # prompt sent FIRST
    finally:
        httpx.Client = orig



def test_adapt_video_workflow_no_vhs():
    import json
    from backend.clients.comfy_client import adapt_video_workflow_no_vhs
    from backend.stages.s05_visuals import WORKFLOWS_DIR
    wf = json.loads((WORKFLOWS_DIR / "ltx_t2v.json").read_text())
    assert any(isinstance(v, dict) and v.get("class_type") == "VHS_VideoCombine" for v in wf.values())
    adapted = adapt_video_workflow_no_vhs(wf)
    assert not any(isinstance(v, dict) and v.get("class_type") == "VHS_VideoCombine" for v in adapted.values())
    png_nodes = [v for v in adapted.values() if isinstance(v, dict) and v.get("class_type") == "SaveAnimatedPNG"]
    assert len(png_nodes) == 1
    assert png_nodes[0]["inputs"]["fps"] == "__FRAME_RATE__"


def test_download_output_worker_comfyui_images_base64():
    import base64
    from pathlib import Path
    import tempfile
    from backend.clients.runpod_client import _download_output
    sample = b"\x00\x00\x00 ftypisom\x00\x00\x02\x00isomiso2avc1mp41"
    b64 = base64.b64encode(sample).decode()
    with tempfile.TemporaryDirectory() as td:
        out = Path(td) / "sc.mp4"
        _download_output({"images": [{"filename": "x.png", "type": "base64", "data": b64}]}, out)
        assert out.read_bytes() == sample


def test_download_output_worker_comfyui_plain_string_item():
    import base64
    from pathlib import Path
    import tempfile
    from backend.clients.runpod_client import _download_output
    sample = b"\x00\x00\x00 ftypisom\x00\x00\x02\x00isomiso2avc1mp41"
    b64 = base64.b64encode(sample).decode()
    with tempfile.TemporaryDirectory() as td:
        out = Path(td) / "sc.mp4"
        _download_output({"images": [b64]}, out)
        assert out.read_bytes() == sample


def test_ensure_mp4_converts_animated_png():
    import subprocess
    import tempfile
    from pathlib import Path
    from backend.ffmpeg_utils import ensure_mp4
    with tempfile.TemporaryDirectory() as td:
        src = Path(td) / "anim.png"
        subprocess.run(["ffmpeg", "-f", "lavfi", "-i", "testsrc=size=160x120:d=0.5:r=24", "-c:v", "apng", "-plays", "0", "-f", "apng", str(src)], check=True, capture_output=True)
        out = Path(td) / "scene.mp4"
        out.write_bytes(src.read_bytes())
        assert out.read_bytes()[:8] == b"\x89PNG\r\n\x1a\n"
        res = ensure_mp4(out)
        assert res.read_bytes()[4:8] == b"ftyp"



def test_ensure_mp4_leaves_still_images_untouched():
    import tempfile
    from pathlib import Path
    from backend.ffmpeg_utils import ensure_mp4
    with tempfile.TemporaryDirectory() as td:
        png = Path(td) / "still.png"
        png.write_text("not real png")
        res = ensure_mp4(png)
        assert res.read_text() == "not real png"
