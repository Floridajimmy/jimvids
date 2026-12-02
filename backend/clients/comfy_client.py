"""ComfyUI HTTP + WebSocket client for queuing workflows and streaming progress."""

from __future__ import annotations

import asyncio
import json
import logging
import uuid
from pathlib import Path
from typing import Any, AsyncIterator
import httpx
import websockets
from backend.config import load_config

logger = logging.getLogger("jimvids.comfy")


class ComfyError(RuntimeError):
    pass


class ComfyClient:
    def __init__(self, base_url: str | None = None, timeout: int | None = None):
        cfg = load_config()
        self.base_url = (base_url or cfg["comfyui_url"]).rstrip("/")
        self.timeout = timeout or cfg["comfyui_timeout_seconds"]

    # ---------------- Preflight ----------------
    async def is_reachable(self) -> tuple[bool, str]:
        try:
            async with httpx.AsyncClient(timeout=10) as c:
                r = await c.get(f"{self.base_url}/prompt")
                if r.is_success:
                    return True, "ComfyUI reachable"
                return False, f"ComfyUI returned HTTP {r.status_code}"
        except Exception as exc:
            return False, str(exc)

    async def get_object_info(self) -> dict[str, Any]:
        """Node class catalogue — used by preflight to verify LTX 2.5 custom nodes."""
        async with httpx.AsyncClient(timeout=30) as c:
            r = await c.get(f"{self.base_url}/object_info")
            r.raise_for_status()
            return r.json()

    # ---------------- Image upload ----------------
    async def upload_image(self, file_path: Path) -> str:
        """Upload an input image to ComfyUI's input directory; returns the filename."""
        url = f"{self.base_url}/upload/image"
        async with httpx.AsyncClient(timeout=60) as c:
            with open(file_path, "rb") as f:
                files = {"image": (file_path.name, f, "image/png")}
                data = {"overwrite": "true"}
                r = await c.post(url, files=files, data=data)
            r.raise_for_status()
            return r.json()["name"]

    # ---------------- Queue workflow ----------------
    async def queue_prompt(self, workflow: dict[str, Any], client_id: str | None = None) -> str:
        cid = client_id or str(uuid.uuid4())
        payload = {"prompt": workflow, "client_id": cid}
        async with httpx.AsyncClient(timeout=30) as c:
            r = await c.post(f"{self.base_url}/prompt", json=payload)
            if r.status_code == 400:
                raise ComfyError(f"ComfyUI validation error: {r.text[:500]}")
            r.raise_for_status()
            data = r.json()
            return data["prompt_id"]

    # ---------------- Wait via WebSocket with polling fallback ----------------
    async def wait_prompt(
        self,
        prompt_id: str,
        client_id: str,
        progress_cb=None,
    ) -> dict[str, Any]:
        """Stream progress and return the final history entry."""
        ws_url = (
            self.base_url.replace("http://", "ws://").replace("https://", "wss://")
            + f"/ws?clientId={client_id}"
        )
        history = None
        try:
            async with websockets.connect(ws_url, max_size=2**24, ping_interval=20) as ws:
                async for raw in ws:
                    if isinstance(raw, bytes):
                        continue  # preview image data frames
                    msg = json.loads(raw)
                    typ = msg.get("type")
                    data = msg.get("data", {})
                    if typ == "progress" and progress_cb:
                        cur, mx = data.get("value", 0), data.get("max", 1)
                        await progress_cb(min(100.0, 100.0 * cur / max(mx, 1)))
                    elif typ == "executing":
                        if data.get("node") is None and data.get("prompt_id") == prompt_id:
                            # execution finished
                            break
                    elif typ == "execution_error":
                        raise ComfyError(f"ComfyUI node error: {json.dumps(data)[:600]}")
        except ComfyError:
            raise
        except Exception as exc:
            logger.warning("WebSocket progress tracking failed (%s), falling back to polling", exc)
            await self._poll_wait(prompt_id, progress_cb)

        history = await self.get_history(prompt_id)
        if prompt_id not in history:
            # brief retry in case history wasn't written yet
            await asyncio.sleep(1.0)
            history = await self.get_history(prompt_id)
        if prompt_id not in history:
            raise ComfyError(f"Prompt {prompt_id} not found in ComfyUI history")
        return history[prompt_id]

    async def _poll_wait(self, prompt_id: str, progress_cb=None) -> None:
        deadline = asyncio.get_event_loop().time() + self.timeout
        last = 0.0
        while asyncio.get_event_loop().time() < deadline:
            hist = await self.get_history(prompt_id)
            if prompt_id in hist:
                return
            queue = await self.get_queue()
            running = {x[1] for x in queue.get("queue_running", [])}
            if prompt_id in running and progress_cb:
                last = min(95.0, last + 3.0)
                await progress_cb(last)
            await asyncio.sleep(2.0)
        raise ComfyError(f"Timed out waiting for prompt {prompt_id}")

    async def get_history(self, prompt_id: str) -> dict[str, Any]:
        async with httpx.AsyncClient(timeout=30) as c:
            r = await c.get(f"{self.base_url}/history/{prompt_id}")
            r.raise_for_status()
            return r.json()

    async def get_queue(self) -> dict[str, Any]:
        async with httpx.AsyncClient(timeout=15) as c:
            r = await c.get(f"{self.base_url}/queue")
            r.raise_for_status()
            return r.json()

    async def interrupt(self) -> None:
        async with httpx.AsyncClient(timeout=10) as c:
            await c.post(f"{self.base_url}/interrupt")

    async def download_output(
        self, filename: str, subfolder: str = "", folder_type: str = "output", dest: Path | None = None
    ) -> Path:
        params = {"filename": filename, "subfolder": subfolder, "type": folder_type}
        url = f"{self.base_url}/view"
        async with httpx.AsyncClient(timeout=120) as c:
            r = await c.get(url, params=params)
            r.raise_for_status()
            dest = dest or (Path.cwd() / filename)
            dest.parent.mkdir(parents=True, exist_ok=True)
            dest.write_bytes(r.content)
            return dest

    @staticmethod
    def extract_outputs(history_entry: dict[str, Any]) -> list[tuple[str, str, str]]:
        """Return (filename, subfolder, type) triples from all output nodes."""
        out = []
        outputs = history_entry.get("outputs", {})
        for node in outputs.values():
            for key in ("images", "videos", "gifs", "media"):
                for item in node.get(key, []):
                    out.append(
                        (item.get("filename"), item.get("subfolder", ""), item.get("type", "output"))
                    )
        return out


def inject_template_params(workflow: dict[str, Any], params: dict[str, Any]) -> dict[str, Any]:
    """Replace string placeholder tokens (e.g. '__PROMPT__') in a workflow JSON."""
    raw = json.dumps(workflow)
    for k, v in params.items():
        placeholder = f"__{k.upper()}__"
        if isinstance(v, (int, float, bool)):
            # If the placeholder was quoted in JSON, keep as number if possible
            raw = raw.replace(f'"{placeholder}"', json.dumps(v))
        raw = raw.replace(placeholder, str(v))
    return json.loads(raw)



def adapt_video_workflow_no_vhs(workflow: dict[str, Any]) -> dict[str, Any]:
    """Replace VHS_VideoCombine output nodes with the built-in SaveAnimatedPNG node
    so the workflow runs on any ComfyUI install that lacks VideoHelperSuite (cloud workers)."""
    wf = json.loads(json.dumps(workflow))
    for nid, node in list(wf.items()):
        if isinstance(node, dict) and node.get("class_type") == "VHS_VideoCombine":
            src = node.get("inputs", {})
            wf[nid] = {
                "class_type": "SaveAnimatedPNG",
                "inputs": {
                    "images": src.get("images", ["11", 0]),
                    "filename_prefix": src.get("filename_prefix", "__FILENAME_PREFIX__"),
                    "fps": "__FRAME_RATE__",
                    "compress_level": 4,
                },
            }
    return wf
