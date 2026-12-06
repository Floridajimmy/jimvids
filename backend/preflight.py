"""Preflight checks for storage, installed models, API credentials, and workflow compatibility."""
from __future__ import annotations

import logging
import shutil
import subprocess
from pathlib import Path
from typing import Any

from backend.clients.comfy_client import ComfyClient
from backend.clients.elevenlabs_client import ElevenLabsClient
from backend.clients.llm_client import LLMClient
from backend.clients.ltx25_cli import check_available as native_ltx_check
from backend.clients.runpod_client import check_available as runpod_check
from backend.config import WORKFLOWS_DIR, load_config, BASE_DIR
from backend.ffmpeg_utils import ffmpeg_available
from backend.gpu_manager import get_gpu_status

logger = logging.getLogger("jimvids.preflight")

REQUIRED_COMFY_NODES = ["LTXVLoader", "LTXVScheduler", "LTXVEncode", "SamplerCustom", "VAEDecode"]
NICE_COMFY_NODES = ["VHS_VideoCombine", "CheckpointLoaderSimple"]


def _format_seconds(s: float) -> str:
    s = max(0, int(s))
    h, r = divmod(s, 3600)
    m, sec = divmod(r, 60)
    if h:
        return f"{h}h {m}m"
    if m:
        return f"{m}m {sec}s"
    return f"{sec}s"


async def run_preflight() -> dict[str, Any]:
    cfg = load_config()
    checks: list[dict[str, Any]] = []

    # 1. Native LTX-2.5 pipeline (verified on this machine)
    nat = native_ltx_check()
    if nat["available"]:
        tier = nat.get("tier", "22b")
        w4a8 = nat.get("w4a8_available")
        tier_label = "22B-W4A8 fast (quantized)" if tier == "22b_w4a8" else "22B distilled (original)"
        extra = " · W4A8 fast checkpoint also installed" if (w4a8 and tier != "22b_w4a8") else ""
        checks.append({
            "id": "native_ltx",
            "name": "LTX 2.5 native pipeline (verified)",
            "ok": True,
            "status": "ok",
            "message": f"Verified native pipeline ready: {tier_label}{extra} — transformer, Gemma-4, VAE, spatial upscaler at {nat['models']}",
            "hint": "Switch between original and W4A8 fast checkpoint anytime in Settings → Render Engine. Run scripts\\install_ltx25_w4a8.ps1 to install the fast one." if not w4a8 else "This is your fastest, most stable render path on this 3090.",
        })
    else:
        missing = [k for k, v in nat["components"].items() if not v]
        checks.append({
            "id": "native_ltx",
            "name": "LTX 2.5 native pipeline",
            "ok": False,
            "status": "warn",
            "message": f"Native pipeline not fully configured (missing: {', '.join(missing)}). ComfyUI will be used instead.",
            "hint": "Check native_ltx_* paths in Settings — the defaults match your AiVidHub-LTX25-verify setup.",
        })

    # 2. ComfyUI reachability
    comfy = ComfyClient()
    ok, msg = await comfy.is_reachable()
    # ComfyUI is required for the "comfy" and "minimax_h3" render engines
    engine = cfg.get("render_engine", "native_ltx")
    comfy_required = engine in ("comfy", "minimax_h3")
    checks.append({
        "id": "comfyui_reachable",
        "name": "ComfyUI reachable",
        "ok": ok or not comfy_required,
        "status": "ok" if ok or not comfy_required else "warn",
        "message": msg if ok else f"Cannot connect to {cfg['comfyui_url']}"
                   + ("" if comfy_required else " (not needed — native LTX 2.5 is the selected engine)."),
        "hint": "Start ComfyUI for the ComfyUI / MiniMax H3 render paths.",
    })

    # 2b. MiniMax H3 readiness (node support + expected model files)
    if engine == "minimax_h3":
        if ok:
            try:
                info = await comfy.get_object_info()
                has_node = "MiniMaxH3ImageToVideo" in info
            except Exception:
                has_node = False
            checks.append({
                "id": "minimax_h3_nodes",
                "name": "MiniMax H3 nodes (ComfyUI 0.30.0+)",
                "ok": has_node,
                "status": "ok" if has_node else "warn",
                "message": "MiniMaxH3ImageToVideo node available."
                           if has_node else "H3 nodes not found — update ComfyUI to 0.30.0+.",
                "hint": "git pull in your ComfyUI folder, then restart it.",
            })
            checks.append({
                "id": "minimax_h3_models",
                "name": "MiniMax H3 model files",
                "ok": True,
                "status": "warn",
                "message": f"Expecting {cfg.get('h3_unet')}, {cfg.get('h3_clip')}, "
                           f"{cfg.get('h3_video_vae')}, {cfg.get('h3_audio_vae')} in models/.",
                "hint": "Download from huggingface.co/Comfy-Org/MiniMax-H3 (~35 GB quantized set).",
            })
        else:
            checks.append({
                "id": "minimax_h3_nodes",
                "name": "MiniMax H3 readiness",
                "ok": False,
                "status": "warn",
                "message": "Cannot verify H3 support — ComfyUI is offline.",
                "hint": "Start ComfyUI to render with MiniMax H3.",
            })

    # 2c. Does the selected engine fit the GPU in this machine?
    st = get_gpu_status()
    total = float(st.vram_total_gb or 0) if st.available else 0.0
    if engine == "native_ltx" and 0 < total < 20:
        checks.append({
            "id": "engine_vram",
            "name": "Engine matches this GPU",
            "ok": False,
            "status": "warn",
            "message": f"Native LTX 2.5 is calibrated for 24 GB; this GPU reports {total:g} GB.",
            "hint": "MiniMax H3 runs from 8 GB (quantized + offload): Settings → Render Engine → MiniMax H3.",
        })
    elif engine == "minimax_h3" and 0 < total < 8:
        checks.append({
            "id": "engine_vram",
            "name": "Engine matches this GPU",
            "ok": False,
            "status": "error",
            "message": f"MiniMax H3 needs at least 8 GB VRAM; this GPU reports {total:g} GB.",
            "hint": "Use the slideshow style, mock mode, or render on RunPod instead.",
        })
    elif engine == "minimax_h3" and 8 <= total < 16:
        checks.append({
            "id": "engine_vram",
            "name": "Engine matches this GPU",
            "ok": True,
            "status": "ok",
            "message": f"{total:g} GB detected — H3 runs with quantized weights plus RAM offload (slower clips).",
            "hint": "12–16 GB is the comfortable tier; 24 GB+ adds turbo-LoRA headroom.",
        })
    elif engine == "minimax_h3" and total >= 24:
        checks.append({
            "id": "engine_vram",
            "name": "Engine matches this GPU",
            "ok": True,
            "status": "ok",
            "message": f"{total:g} GB detected — full headroom for MiniMax H3 (turbo LoRA and larger canvases fit too).",
            "hint": "Native LTX 2.5 remains available as the measured/calibrated path if you prefer it.",
        })

    # 3. Local Qwen LLM
    llm = LLMClient()
    lok, lmsg = await llm.is_reachable()
    if lok:
        models = await llm.list_models()
        has_target = any(cfg["llm_model"] in m for m in models)
        msg_extra = f" (installed: {', '.join(models[:6])} — pick one in Settings)" if models and not has_target else ""
        checks.append({
            "id": "llm_reachable",
            "name": "Local Qwen LLM endpoint",
            "ok": True,
            "status": "ok" if has_target or not models else "warn",
            "message": f"{lmsg}. Model: {cfg['llm_model']}{msg_extra}",
        })
    else:
        checks.append({
            "id": "llm_reachable",
            "name": "Local Qwen LLM endpoint",
            "ok": False,
            "status": "warn",
            "message": f"Cannot connect to {cfg['llm_api_base']}. Mock scripts will be used until connected.",
            "hint": "Start Ollama ('ollama serve') and set the LLM model in Settings.",
        })

    # 4. ElevenLabs API (female voice default)
    eleven = ElevenLabsClient()
    eok, emsg = await eleven.is_valid()
    vid = cfg.get("elevenlabs_voice_id", "")
    checks.append({
        "id": "elevenlabs_api",
        "name": "ElevenLabs API key",
        "ok": eok,
        "status": "ok" if eok else "warn",
        "message": emsg + (f" · default female voice ({vid})" if eok else ""),
        "hint": "Paste your API key in Settings → ElevenLabs API Key.",
    })

    # 5. FFmpeg
    fok, fmsg = ffmpeg_available()
    checks.append({
        "id": "ffmpeg",
        "name": "FFmpeg installed",
        "ok": fok,
        "status": "ok" if fok else "error",
        "message": fmsg,
        "hint": "winget install Gyan.FFmpeg and restart.",
    })

    # 6. GPU
    gpu = get_gpu_status()
    checks.append({
        "id": "gpu",
        "name": "NVIDIA GPU",
        "ok": gpu.available,
        "status": "ok" if gpu.available else "warn",
        "message": f"{gpu.name}: {gpu.vram_used_gb:.1f}/{gpu.vram_total_gb:.1f} GB VRAM used",
    })

    # 7. Measured render speed advisory
    per_clip = float(cfg.get("measured_seconds_per_step", 212.51)) * 8
    checks.append({
        "id": "speed_advisory",
        "name": "Render speed (measured on this 3090)",
        "ok": True,
        "status": "ok",
        "message": f"~{_format_seconds(per_clip)} per 6-second clip · 5-min video ~13.5 h · 20-min ~54 h · preview ~25 h · slideshow ~1 h · RunPod burst <1 h",
        "hint": "Use 'Slideshow' or 'Preview resolution' in Settings for fast iterations, RunPod per-scene for speed.",
    })

    # 8. Kohya LoRA trainer (character consistency)
    kohya = Path(cfg.get("kohya_root", ""))
    kohya_ok = kohya.is_dir()
    checks.append({
        "id": "kohya",
        "name": "Kohya LoRA trainer",
        "ok": kohya_ok,
        "status": "ok" if kohya_ok else "warn",
        "message": f"Found at {kohya} — train your own character LoRAs" if kohya_ok else "Not found. Characters & LoRAs works with pre-trained LoRAs either way.",
        "hint": "Install kohya_ss to train custom character LoRAs for cartoon series consistency.",
    })

    # 9. FaceFusion runtime (concert lip-sync)
    from backend.music_video import _facefusion_python
    ff = Path(cfg.get("facefusion_runtime", ""))
    if (not ff.is_dir() or not (ff / "facefusion.py").is_file()) and (BASE_DIR / "tools" / "facefusion" / "facefusion.py").is_file():
        ff = BASE_DIR / "tools" / "facefusion" 
    ff_ok = ff.is_dir() and (ff / "facefusion.py").is_file()
    ff_py = _facefusion_python(cfg, ff) if ff_ok else ""
    ff_py_ok = ff_ok and Path(ff_py).exists()
    msg = (f"Runtime at {ff} (using {Path(ff_py).name})" if ff_ok and ff_py_ok
           else f"Runtime at {ff} but python env not found" if ff_ok
           else "Not installed. Concert mode will use stage visuals without lip-sync.")
    checks.append({
        "id": "facefusion",
        "name": "FaceFusion lip-sync",
        "ok": ff_ok and ff_py_ok,
        "status": "ok" if ff_ok and ff_py_ok else "warn",
        "message": msg,
        "hint": "Run scripts\\install_facefusion.ps1 to install it, then set facefusion_runtime in Settings.",
    })

    # 10. RunPod cloud GPU (optional burst rendering)
    rp = runpod_check()
    checks.append({
        "id": "runpod",
        "name": "RunPod cloud GPU (optional)",
        "ok": rp["available"],
        "status": "ok" if rp["available"] else "warn",
        "message": f"Endpoint {rp['endpoint_id']} configured — per-scene Local/RunPod routing ready" if rp["available"] else "Not configured. Per-scene RunPod routing optional — set api_key+endpoint in Settings for 2-4 min/scene cloud burst.",
    })

    # 11. Disk space
    try:
        usage = shutil.disk_usage(cfg["jobs_dir"])
        free_gb = usage.free / (1024**3)
        ok_disk = free_gb >= 10.0
        checks.append({
            "id": "disk_space",
            "name": "Free disk space",
            "ok": ok_disk,
            "status": "ok" if ok_disk else "warn",
            "message": f"{free_gb:.1f} GB free in jobs directory (10 GB recommended for render caches).",
        })
    except Exception as exc:
        checks.append({"id": "disk_space", "name": "Free disk space", "ok": False, "status": "warn", "message": str(exc)})

    # 12. Workflow templates
    try:
        wfs = list(WORKFLOWS_DIR.glob("*.json"))
        names = [f.name for f in wfs]
        ok_wf = "ltx_t2v.json" in names and "flux_image.json" in names
        checks.append({
            "id": "workflow_templates",
            "name": "Workflow templates present",
            "ok": ok_wf,
            "status": "ok" if ok_wf else "error",
            "message": f"Found {len(wfs)} template(s): {', '.join(names)}",
        })
    except Exception as exc:
        checks.append({"id": "workflow_templates", "name": "Workflow templates", "ok": False, "status": "error", "message": str(exc)})

    # 13. yt-dlp
    try:
        r = subprocess.run(["yt-dlp", "--version"], capture_output=True, text=True, timeout=10)
        checks.append({"id": "ytdlp", "name": "yt-dlp installed", "ok": r.returncode == 0, "status": "ok", "message": f"yt-dlp {r.stdout.strip()}"})
    except Exception:
        checks.append({"id": "ytdlp", "name": "yt-dlp installed", "ok": False, "status": "warn", "message": "yt-dlp not found; pip install yt-dlp"})
    # 14. Direct AI image engine (diffusers)
    try:
        from backend.clients.direct_image import direct_image_available, installed_image_models
        cfg = load_config()
        model_name = cfg.get("image_model", "flux-schnell")
        ok_img, detail = direct_image_available()
        installed = installed_image_models()
        avail = [k for k, v in installed.items() if v["installed"]]
        checks.append({
            "id": "direct_image_engine",
            "name": "Direct AI image engine",
            "ok": ok_img,
            "status": "ok" if ok_img else "info",
            "message": (f"{model_name} ready · {len(avail)} model(s) installed" if ok_img else f"{model_name} not ready ({detail})"),
            "hint": "Install SDXL checkpoints (Juggernaut XL, CyberRealistic Pony, RealVisXL) with scripts\\install_sdxl_models.ps1, or Z-Image with scripts\\install_zimage.ps1.",
        })
    except Exception as exc:
        checks.append({"id": "direct_image_engine", "name": "Direct AI image engine", "ok": False, "status": "info", "message": str(exc)})
    # 15. SDXL checkpoints folder
    try:
        sdxl_dir = BASE_DIR / "models" / "sdxl"
        ckpts = [f.name for f in sdxl_dir.iterdir() if f.suffix.lower() == ".safetensors"] if sdxl_dir.exists() else []
        checks.append({
            "id": "sdxl_models",
            "name": "SDXL image checkpoints",
            "ok": len(ckpts) > 0,
            "status": "ok" if ckpts else "info",
            "message": (f"{len(ckpts)} checkpoint(s): {', '.join(ckpts[:3])}" if ckpts else "Not installed — FLUX.1-schnell used by default"),
            "hint": "Run scripts\\install_sdxl_models.ps1 to download Juggernaut XL, CyberRealistic Pony and RealVisXL (~17 GB).",
        })
    except Exception as exc:
        checks.append({"id": "sdxl_models", "name": "SDXL checkpoints", "ok": False, "status": "info", "message": str(exc)})
    # 16. WanGP (Wan 2.2 video testbed)
    try:
        wg = BASE_DIR / "tools" / "WanGP"
        wg_ok = wg.exists() and (wg / "app.py").exists()
        model_dirs = [d.name for d in (wg / "models").iterdir() if d.is_dir()] if (wg / "models").exists() else []
        checks.append({
            "id": "wangp",
            "name": "WanGP (Wan 2.2 video testbed)",
            "ok": wg_ok,
            "status": "ok" if wg_ok else "info",
            "message": ((f"Installed at tools\\WanGP" + (f" · models: {', '.join(model_dirs)}" if model_dirs else "")) if wg_ok else "Not installed (optional — browser UI for testing Wan video)"),
            "hint": "Run scripts\\install_wan.ps1 to clone WanGP + download the Wan 2.2 5B model, then launch with start_wangp.bat.",
        })
    except Exception as exc:
        checks.append({"id": "wangp", "name": "WanGP", "ok": False, "status": "info", "message": str(exc)})
    overall = not any(c["status"] == "error" for c in checks)
    return {"ok": overall, "checks": checks}
