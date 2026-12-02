"""Client for the standalone direct AI image generator (diffusers FLUX.1-schnell / SDXL).

No ComfyUI required — runs in a dedicated subprocess so it never pollutes the
main app's memory, auto-downloads the model on first use, and unloads itself.
"""
from __future__ import annotations
import asyncio
import os
import subprocess
import sys
from pathlib import Path

from backend.config import BASE_DIR, load_config
from backend.gpu_manager import GPUWorkload

MODEL_IDS = {
    "flux-schnell": "FLUX.1-schnell (4-step, fastest quality)",
    "juggernaut-xl": "Juggernaut XL Ragnarok (SDXL, realistic humans & skin)",
    "cyberrealistic-pony": "CyberRealistic Pony V14.1 (SDXL + adult LoRA ecosystem)",
    "realvisxl": "RealVisXL V5 (SDXL photoreal baseline)",
    "z-image-turbo": "Z-Image Turbo 6B (Apache-2.0, ultra fast)",
    "sdxl-turbo": "SDXL Turbo (1-step, ultra-fast)",
    "sdxl-base": "SDXL Base (25-step, classic)",
}
SDXL_NAME_HINTS = {
    "juggernaut-xl": ("juggernaut",),
    "cyberrealistic-pony": ("cyberrealistic", "pony"),
    "realvisxl": ("realvisxl",),
}


def _python() -> tuple[str, str]:
    """Return (interpreter, source) of a Python that can run direct image generation.
    Checks JimVids' own venv first, then the Native-LTX Python (which may already
    have torch+diffusers), falling back to sys.executable."""
    cfg = load_config()
    candidates = [
        (cfg.get("image_engine_python") or "", "custom image Python"),
        (sys.executable, "JimVids Python"),
        (cfg.get("native_ltx_python") or "", "Native-LTX Python"),
    ]
    for cand, label in candidates:
        if not cand:
            continue
        try:
            if not Path(cand).exists():
                continue
            r = subprocess.run(
                [cand, "-c", "import torch, diffusers"],
                capture_output=True,
                timeout=20,
            )
            if r.returncode == 0:
                return cand, label
        except Exception:
            pass
    return sys.executable, "fallback Python"


def direct_image_available() -> tuple[bool, str]:
    """Check whether direct image generation is ready (diffusers+torch available)."""
    py, label = _python()
    try:
        r = subprocess.run(
            [py, "-c", "import diffusers, torch"],
            capture_output=True,
            timeout=20,
        )
        if r.returncode == 0:
            return True, f"diffusers + torch available ({label})"
        err = r.stderr.decode(errors="ignore").strip().splitlines()
        return False, err[-1] if err else "import failed"
    except Exception as exc:
        return False, str(exc)


async def generate_image(
    prompt: str,
    out: Path,
    *,
    model: str = "flux-schnell",
    width: int = 1280,
    height: int = 720,
    steps: int | None = None,
    guidance: float = 0.0,
    seed: int | None = None,
    negative_prompt: str = "",
    ctx=None,
    timeout: int = 600,
) -> bool:
    """Generate one AI image to `out`. Returns True on success, False otherwise.

    First run downloads the model (10–15GB) — timeout is generous.
    """
    py, py_label = _python()
    cmd = [
        py,
        "-m",
        "backend.direct_image_cli",
        "--prompt",
        prompt,
        "--output",
        str(out),
        "--model",
        model,
        "--width",
        str(width),
        "--height",
        str(height),
        "--guidance",
        str(guidance),
    ]
    if steps is not None:
        cmd += ["--steps", str(steps)]
    if seed is not None:
        cmd += ["--seed", str(seed)]
    if negative_prompt:
        cmd += ["--negative-prompt", negative_prompt]

    log = (ctx.log if ctx else (lambda m, **kw: None))
    log(f"Direct image generation starting ({model}, {width}x{height})", stage="visuals")

    env = os.environ.copy()
    try:
        async with GPUWorkload("Direct AI image generation", auto_unload=True):
            proc = await asyncio.create_subprocess_exec(
                *cmd,
                cwd=str(BASE_DIR),
                env=env,
                stdout=subprocess.PIPE,
                stderr=subprocess.PIPE,
            )
            stdout, stderr = await asyncio.wait_for(proc.communicate(), timeout=timeout)
        if proc.returncode == 0 and out.exists() and out.stat().st_size > 5000:
            log(f"Direct image saved: {out.name} ({out.stat().st_size // 1024} KB)", stage="visuals")
            return True
        err = stderr.decode(errors="ignore")[-600:]
        log(f"Direct image failed (rc={proc.returncode}): {err}", stage="visuals", level="WARN")
        return False
    except asyncio.TimeoutError:
        log("Direct image timed out (first run downloads the model — retry in a few minutes)", stage="visuals", level="WARN")
        return False
    except Exception as exc:
        log(f"Direct image error: {exc}", stage="visuals", level="WARN")
        return False


def installed_image_models() -> dict[str, dict]:
    """Scan disk and return {key: {label, installed, path}} for each model."""
    out: dict[str, dict] = {}
    base = BASE_DIR
    sdxl_dir = base / "models" / "sdxl"
    zimg = base / "models" / "z-image-turbo"
    hf_cache = Path(os.environ.get("HF_HOME") or (Path.home() / ".cache" / "huggingface" / "hub"))
    for key, label in MODEL_IDS.items():
        installed = False
        path: Path | None = None
        if key in SDXL_NAME_HINTS:
            if sdxl_dir.exists():
                subs = SDXL_NAME_HINTS[key]
                for f in sdxl_dir.iterdir():
                    if f.suffix.lower() == ".safetensors" and all(s in f.name.lower() for s in subs):
                        installed, path = True, f
                        break
        elif key == "z-image-turbo":
            installed = (zimg / "model_index.json").exists()
            path = zimg if installed else None
        elif key == "flux-schnell":
            installed = (hf_cache / "models--black-forest-labs--FLUX.1-schnell" / "snapshots").exists() if hf_cache.exists() else False
        out[key] = {"label": label, "installed": installed, "path": str(path) if path else None}
    return out
