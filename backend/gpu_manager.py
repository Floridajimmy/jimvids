"""GPU mutex, VRAM monitoring, and model unloading.

Critical rules enforced here:
1. Qwen LLM calls and video renders NEVER run concurrently (gpu_lock).
2. ComfyUI models are explicitly unloaded and memory freed between renders.
3. VRAM headroom is checked before heavy stages with controlled OOM recovery.
"""

from __future__ import annotations

import asyncio
import logging
import subprocess
import httpx
import time
from typing import Any
import httpx
from backend.config import load_config
from backend.models import GPUStatus

logger = logging.getLogger("jimvids.gpu")

# Single GPU mutex: only one heavy workload may hold the GPU at a time.
gpu_lock = asyncio.Lock()
_current_owner: str = "idle"


def _parse_nvidia_smi() -> GPUStatus:
    try:
        out = subprocess.check_output(
            [
                "nvidia-smi",
                "--query-gpu=name,memory.total,memory.used,memory.free",
                "--format=csv,noheader,nounits",
            ],
            text=True,
            timeout=5,
        ).strip()
        lines = [ln.strip() for ln in out.splitlines() if ln.strip()]
        if not lines:
            return GPUStatus()
        name, total, used, free = [c.strip() for c in lines[0].split(",")]
        return GPUStatus(
            available=True,
            name=name,
            vram_total_gb=round(float(total) / 1024, 2),
            vram_used_gb=round(float(used) / 1024, 2),
            vram_free_gb=round(float(free) / 1024, 2),
            busy=gpu_lock.locked(),
            busy_reason=_current_owner if gpu_lock.locked() else "idle",
        )
    except Exception:
        # Mock mode or no GPU: report simulated device so UI works
        return GPUStatus(
            available=False,
            name="Simulated GPU",
            vram_total_gb=24.0,
            vram_used_gb=3.5,
            vram_free_gb=20.5,
            busy=gpu_lock.locked(),
            busy_reason=_current_owner if gpu_lock.locked() else "idle",
        )


def get_gpu_status() -> GPUStatus:
    return _parse_nvidia_smi()


async def clear_comfy_memory(comfy_url: str | None = None) -> bool:
    """Explicitly tell ComfyUI to unload all models and free CUDA memory."""
    url = (comfy_url or load_config()["comfyui_url"]).rstrip("/")
    try:
        async with httpx.AsyncClient(timeout=30) as client:
            resp = await client.post(
                f"{url}/free", json={"unload_models": True, "free_memory": True}
            )
            logger.info("ComfyUI /free returned %s", resp.status_code)
            return resp.is_success
    except Exception as exc:
        logger.warning("ComfyUI /free failed: %s", exc)
        return False


async def unload_ollama(api_base: str | None = None, model: str | None = None) -> bool:
    """Ask Ollama to unload resident LLM models so VRAM is free for rendering."""
    base = (api_base or load_config()["llm_api_base"]).rstrip("/")
    if base.endswith("/v1"):
        base = base[:-3]
    try:
        async with httpx.AsyncClient(timeout=15) as client:
            names: list[str] = []
            try:
                ps = await client.get(f"{base}/api/ps")
                if ps.is_success:
                    names = [m["name"] for m in ps.json().get("models", []) if m.get("name")]
            except Exception:
                pass
            if not names:
                m = model or load_config()["llm_model"]
                names = [m] if m else []
            ok = True
            for n in names:
                resp = await client.post(
                    f"{base}/api/generate", json={"model": n, "keep_alive": 0}
                )
                logger.info("Ollama unload '%s' -> %s", n, resp.status_code)
                ok = ok and resp.is_success
            return ok
    except Exception as exc:
        logger.warning("Ollama unload failed: %s", exc)
        return False


async def clear_all_memory() -> bool:
    """Unload both ComfyUI and Ollama models so the GPU is free."""
    a = await clear_comfy_memory()
    b = await unload_ollama()
    return a or b


async def check_vram_ok(headroom_gb: float | None = None) -> tuple[bool, str]:
    st = get_gpu_status()
    if not st.available:
        return True, "no real GPU detected (mock mode active)"
    limit = headroom_gb if headroom_gb is not None else load_config()["vram_headroom_gb"]
    if st.vram_free_gb < limit:
        await clear_all_memory()
        st = get_gpu_status()
        if st.vram_free_gb < limit:
            return (
                False,
                f"Only {st.vram_free_gb:.1f} GB VRAM free, need at least {limit:.1f} GB. "
                "Close other apps using the GPU and retry.",
            )
    return True, f"{st.vram_free_gb:.1f} GB free"


class GPUWorkload:
    """Async context manager that sequences all GPU-heavy workloads.

    Usage:
        async with GPUWorkload("LTX 2.5 render scene 3"):
            ...
        # models are automatically unloaded on exit
    """

    def __init__(self, owner: str, auto_unload: bool = True):
        self.owner = owner
        self.auto_unload = auto_unload

    async def __aenter__(self):
        global _current_owner
        t0 = time.time()
        await gpu_lock.acquire()
        _current_owner = self.owner
        logger.info("GPU acquired by '%s' after %.1fs wait", self.owner, time.time() - t0)
        return self

    async def __aexit__(self, exc_type, exc, tb):
        global _current_owner
        try:
            if self.auto_unload:
                await clear_all_memory()
        finally:
            _current_owner = "idle"
            gpu_lock.release()
            logger.info("GPU released by '%s'", self.owner)
