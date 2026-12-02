import json
import httpx
import asyncio
import pytest
from backend import gpu_manager


@pytest.mark.asyncio
async def test_gpu_lock_serializes_workloads():
    timeline = []

    async def heavy(name, dur):
        async with gpu_manager.GPUWorkload(name, auto_unload=False):
            timeline.append((name, "start"))
            await asyncio.sleep(dur)
            timeline.append((name, "end"))

    await asyncio.gather(heavy("A", 0.05), heavy("B", 0.05))
    # strictly non-overlapping
    assert timeline[0][1] == "start"
    assert timeline[1][1] == "end"
    assert timeline[2][1] == "start"
    assert timeline[3][1] == "end"
    assert timeline[0][0] != timeline[2][0]


def test_gpu_status_shape():
    st = gpu_manager.get_gpu_status()
    assert isinstance(st.available, bool)
    assert st.vram_total_gb > 0
    assert not st.busy


@pytest.mark.asyncio
async def test_unload_ollama_posts_keep_alive_zero():
    from backend import gpu_manager as gm
    seen = []

    def handler(request):
        seen.append((request.method, request.url.path, json.loads(request.content.decode() or "{}")))
        if request.url.path.endswith("/api/ps"):
            return httpx.Response(200, json={"models": [{"name": "qwen3.8:27b-64k"}]})
        return httpx.Response(200, json={})

    orig = gm.httpx.AsyncClient
    gm.httpx.AsyncClient = lambda **kw: orig(transport=httpx.MockTransport(handler))
    try:
        ok = await gm.unload_ollama("http://127.0.0.1:11434/v1")
        assert ok
        post = [s for s in seen if s[0] == "POST" and s[1].endswith("/api/generate")][0]
        assert post[2] == {"model": "qwen3.8:27b-64k", "keep_alive": 0}
    finally:
        gm.httpx.AsyncClient = orig


@pytest.mark.asyncio
async def test_clear_all_memory_unloads_comfy_and_ollama():
    from backend import gpu_manager as gm
    called = []
    gm.clear_comfy_memory = lambda *a, **k: _push(called, "comfy")
    gm.unload_ollama = lambda *a, **k: _push(called, "ollama")
    async def _push(lst, v):
        lst.append(v)
        return True
    ok = await gm.clear_all_memory()
    assert ok
    assert "comfy" in called and "ollama" in called
