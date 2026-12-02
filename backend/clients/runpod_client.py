"""RunPod serverless GPU client (burst-render scenes on A6000/H100 in ~2-4 min).
Supports both ComfyUI workflow workers (official runpod-workers/worker-comfyui)
and prompt-based workers (e.g. 199-biotechnologies/runpod-ltx2-worker).
Auto-learns which worker type your endpoint is and never repeats the wrong attempt.
"""
from __future__ import annotations

import base64
import json
import time
from pathlib import Path
from typing import Callable

import httpx

from backend.config import load_config, save_config
from backend.database import log
from backend.mock_engine import make_mock_clip


def _clean_endpoint(raw: str) -> str:
    s = (raw or "").strip().split("?")[0].rstrip("/")
    return s.split("/")[-1] if s else ""


RUNPOD_API = "https://api.runpod.ai/v2"


def check_available() -> dict:
    cfg = load_config()
    key = cfg.get("runpod_api_key", "").strip()
    ep = _clean_endpoint(cfg.get("runpod_endpoint_id", ""))
    return {
        "available": bool(key and ep),
        "endpoint_id": ep,
        "worker_type": cfg.get("runpod_worker_type", "auto"),
    }

def runpod_configured() -> bool:
    return check_available()["available"]


def render_scene_runpod(
    job_id: str,
    workflow: dict,
    output_path: Path,
    progress_cb: Callable[[str], None] | None = None,
    timeout_seconds: int = 900,
    prompt_payload: dict | None = None,
) -> Path:
    cfg = load_config()
    key = cfg.get("runpod_api_key", "").strip()
    ep = _clean_endpoint(cfg.get("runpod_endpoint_id", ""))
    if cfg.get("mock_mode", False) or not (key and ep):
        return _mock_runpod(job_id, output_path, progress_cb, cfg)

    url = f"{RUNPOD_API}/{ep}/run"
    headers = {"Authorization": f"Bearer {key}", "Content-Type": "application/json"}
    worker_type = cfg.get("runpod_worker_type", "auto")

    if worker_type == "prompt":
        order = [("prompt", prompt_payload), ("workflow", {"workflow": workflow})]
    elif worker_type == "workflow":
        order = [("workflow", {"workflow": workflow}), ("prompt", prompt_payload)]
    else:  # auto
        order = [("workflow", {"workflow": workflow}), ("prompt", prompt_payload)]

    candidates = [(k, p) for k, p in order if p is not None]
    if not candidates:
        raise RuntimeError("No RunPod payload available (workflow and prompt_payload both empty)")

    last_error: Exception | None = None
    wf_adapted_done = [False]
    for attempt_idx, (kind, payload) in enumerate(candidates):
        try:
            log(job_id, f"[runpod] submitting scene to endpoint {ep} (attempt {attempt_idx+1}/{len(candidates)}, mode={kind})", "visuals")
            if progress_cb:
                progress_cb(f"dispatching to RunPod ({kind})...")
            with httpx.Client(timeout=60) as client:
                r = client.post(url, json={"input": payload}, headers=headers)
                r.raise_for_status()
                rp_id = r.json()["id"]

            status_url = f"{RUNPOD_API}/{ep}/status/{rp_id}"
            started = time.time()
            last_status = None
            out = None
            with httpx.Client(timeout=30) as client:
                while True:
                    r = client.get(status_url, headers=headers)
                    r.raise_for_status()
                    data = r.json()
                    st = data.get("status")
                    if st != last_status:
                        txt = f"[runpod] status: {st}"
                        log(job_id, txt, "visuals")
                        if progress_cb:
                            progress_cb(f"RunPod {st}")
                        last_status = st
                    if st == "COMPLETED":
                        out = data.get("output", {})
                        break
                    if st in ("FAILED", "CANCELLED"):
                        err_str = str(data)[:300]
                        raise RuntimeError(f"RunPod job {st}: {err_str}")
                    if time.time() - started > timeout_seconds:
                        raise TimeoutError("RunPod render timed out")
                    time.sleep(4)

            if worker_type == "auto" and kind in ("prompt", "workflow"):
                try:
                    save_config({"runpod_worker_type": kind})
                    log(job_id, f"[runpod] remembered endpoint worker type: {kind}", "visuals")
                except Exception:
                    pass
            from backend.ffmpeg_utils import ensure_mp4
            res = _download_output(out, output_path)
            return ensure_mp4(res)

        except Exception as exc:
            last_error = exc
            log(job_id, f"[runpod] attempt {attempt_idx+1} ({kind}) failed: {exc}", "visuals")
            if kind == "workflow" and "VHS_VideoCombine" in str(exc) and not wf_adapted_done[0]:
                wf_adapted_done[0] = True
                from backend.clients.comfy_client import adapt_video_workflow_no_vhs
                candidates.insert(attempt_idx + 1, ("workflow", {"workflow": adapt_video_workflow_no_vhs(workflow)}))
                log(job_id, f"[runpod] worker lacks VHS_VideoCombine — retrying with built-in SaveAnimatedPNG workflow", "visuals")
                continue
            if attempt_idx + 1 < len(candidates):
                log(job_id, f"[runpod] retrying with fallback payload type...", "visuals")
                continue
            raise

    raise last_error if last_error else RuntimeError("RunPod render failed")


def _download_output(output: dict, output_path: Path) -> Path:
    output_path = Path(output_path)
    output_path.parent.mkdir(parents=True, exist_ok=True)
    # worker-comfyui shape: {"images": [{"filename": "...", "type": "base64", "data": "..."}]}
    if isinstance(output.get("images"), list) and output["images"]:
        item = output["images"][0]
        if isinstance(item, dict):
            data = item.get("data", "")
            if item.get("type") == "base64" or not data.startswith("http"):
                b64 = data.split(",", 1)[-1]
                output_path.write_bytes(base64.b64decode(b64))
                return output_path
            with httpx.Client(timeout=120) as client:
                r = client.get(data)
                r.raise_for_status()
                output_path.write_bytes(r.content)
            return output_path
        if isinstance(item, str):
            if item.startswith("http"):
                with httpx.Client(timeout=120) as client:
                    r = client.get(item)
                    r.raise_for_status()
                    output_path.write_bytes(r.content)
                return output_path
            b64 = item.split(",", 1)[-1]
            output_path.write_bytes(base64.b64decode(b64))
            return output_path
    if vid := output.get("video"):
        b64 = vid.split(",", 1)[-1]
        output_path.write_bytes(base64.b64decode(b64))
        return output_path
    url = output.get("video_url") or output.get("file_url")
    if not url and isinstance(output.get("videos"), list) and output["videos"]:
        url = output["videos"][0]
    if not url:
        raise RuntimeError(f"RunPod output contained no usable media: {json.dumps(output)[:400]}")
    with httpx.Client(timeout=120) as client:
        r = client.get(url)
        r.raise_for_status()
        output_path.write_bytes(r.content)
    return output_path


def _mock_runpod(job_id, output_path, progress_cb, cfg) -> Path:
    dur = 4
    for i in range(dur):
        if progress_cb:
            progress_cb(f"[mock runpod] cloud GPU rendering {i+1}/{dur}s")
        time.sleep(float(cfg.get("mock_sleep", 0.3)))
    make_mock_clip(output_path, duration=6.0)
    log(job_id, f"[mock runpod] simulated cloud render \u2192 {Path(output_path).name}", "visuals")
    return Path(output_path)
