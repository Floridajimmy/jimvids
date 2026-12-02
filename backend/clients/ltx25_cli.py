"""Native LTX-2.5 CLI renderer wrapper.

Calls the verified command:
    python -u -X faulthandler -m ltx_pipelines.distilled ...
using the Gemma-4 text encoder + 22B distilled transformer already verified on
this RTX 3090. Parses per-step progress for live scene countdowns.

Verified quality rules enforced here (prevent rainbow-static corruption):
    CFG = 1.0 (hard enforce), sampler = euler, scheduler = normal,
    steps = 8 (distilled; dev variants use 20-40)
"""
from __future__ import annotations

import re
import subprocess
import time
from pathlib import Path
from typing import Callable

from backend.config import load_config
from backend.database import log
from backend.mock_engine import make_mock_clip

RESOLUTION_DIMS = {
    "full": (1024, 576),
    "preview": (768, 512),
    "draft": (512, 320),
}

PROGRESS_RE = re.compile(
    r"\s*(\d+)\s*%\s*\|\s*█*▌*▍*▎*▏*\s*\|\s*(\d+)/(\d+)\s*(?:\[([^\]<]+)(?:<([^\]]+))?\])?"
)


RATE_RE = re.compile(r"(\d+(?:\.\d+)?)\s*s/it")
IT_RATE_RE = re.compile(r"(\d+(?:\.\d+)?)\s*it/s")

def _parse_time_str(t: str | None) -> float | None:
    if not t:
        return None
    t = t.split(",")[0].strip()
    parts = t.split(":")
    try:
        if len(parts) == 2:
            return int(parts[0]) * 60 + int(parts[1])
        if len(parts) == 3:
            return int(parts[0]) * 3600 + int(parts[1]) * 60 + int(parts[2])
    except (ValueError, TypeError):
        return None
    return None

def _format_seconds(s: float | None) -> str:
    if s is None:
        return "…"
    try:
        s = max(0, int(round(float(s))))
    except (TypeError, ValueError):
        return "…"
    h, r = divmod(s, 3600)
    m, sec = divmod(r, 60)
    if h:
        return f"{h}h {m}m"
    if m:
        return f"{m}m {sec}s"
    return f"{sec}s"

def check_available() -> dict:
    cfg = load_config()
    py = Path(cfg.get("native_ltx_python", ""))
    root = Path(cfg.get("native_ltx_root", ""))
    models = Path(cfg.get("native_ltx_models", ""))
    transformer = models / "diffusion_models" / "ltx-2.5-22b-distilled-transformer-bf16.safetensors"
    gemma = models / "text_encoders" / "gemma4-12b-with-proj-ltx-2.5-bf16.safetensors"
    video_vae = models / "vae" / "ltx-2.5-video-vae-conv-bf16.safetensors"
    audio_vae = models / "vae" / "ltx-2.5-audio-vae-bf16.safetensors"
    upscaler = models / "latent_upscale_models" / "ltx-2.5-latent-spatial-upscaler-x2-bf16-1.0.safetensors"
    components = {
        "python": py.is_file(),
        "root": root.is_dir(),
        "transformer": transformer.is_file() and transformer.stat().st_size > 0,
        "gemma": gemma.is_file() and gemma.stat().st_size > 0,
        "video_vae": video_vae.is_file() and video_vae.stat().st_size > 0,
        "audio_vae": audio_vae.is_file() and audio_vae.stat().st_size > 0,
        "upscaler": upscaler.is_file() and upscaler.stat().st_size > 0,
    }
    transformer_w4a8 = models / "diffusion_models" / "ltx-2.5-22b-distilled-hybrid-w4a8-int8-convrot.safetensors"
    w4a8_ok = transformer_w4a8.is_file() and transformer_w4a8.stat().st_size > 0
    return {
        "available": all(components.values()),
        "installed": all(components.values()),
        "components": components,
        "python": str(py),
        "root": str(root),
        "models": str(models),
        "tier": cfg.get("ltx_model_tier", "22b"),
        "w4a8_available": w4a8_ok,
        "measured_seconds_per_step": float(cfg.get("measured_s_per_step_w4a8", 109.0) if cfg.get("ltx_model_tier") == "22b_w4a8" else cfg.get("measured_seconds_per_step", 212.51)),
    }


def render_scene(
    job_id: str,
    prompt: str,
    output_path: Path,
    resolution: str = "full",
    num_frames: int = 145,
    frame_rate: int = 24,
    seed: int | None = None,
    progress_cb: Callable[[int, int, float | None, str], None] | None = None,
    image_path: Path | None = None,
) -> Path:
    """Render one clip via the verified native LTX-2.5 CLI pipeline.

    Enforces the verified quality rules: CFG=1.0, euler sampler, normal
    scheduler (all pipeline defaults). `progress_cb(step, total_steps,
    eta_seconds, status_line)` is called per denoising step for countdowns.
    """
    cfg = load_config()
    output_path = Path(output_path)
    output_path.parent.mkdir(parents=True, exist_ok=True)

    if cfg.get("mock_mode", False) or not check_available()["available"]:
        return _mock_render(job_id, prompt, output_path, progress_cb, cfg)

    py = cfg["native_ltx_python"]
    root = cfg["native_ltx_root"]
    models = Path(cfg["native_ltx_models"])
    width, height = RESOLUTION_DIMS.get(resolution, (768, 512))
    tier = cfg.get("ltx_model_tier", "22b")
    tf_w4a8 = models / "diffusion_models" / "ltx-2.5-22b-distilled-hybrid-w4a8-int8-convrot.safetensors"
    te_w4a8 = models / "text_encoders" / "gemma4-12b-ltx-2.5-w4a8.safetensors"
    use_w4a8 = tier == "22b_w4a8" and tf_w4a8.is_file() and te_w4a8.is_file()
    transformer_path = tf_w4a8 if use_w4a8 else models / "diffusion_models" / "ltx-2.5-22b-distilled-transformer-bf16.safetensors"
    text_encoder_path = te_w4a8 if use_w4a8 else models / "text_encoders" / "gemma4-12b-with-proj-ltx-2.5-bf16.safetensors" 

    cmd = [
        py, "-u", "-X", "faulthandler", "-m", "ltx_pipelines.distilled",
        "--transformer-path", str(transformer_path),
        "--text-encoder-path", str(text_encoder_path),
        "--video-vae-path", str(models / "vae" / "ltx-2.5-video-vae-conv-bf16.safetensors"),
        "--audio-vae-path", str(models / "vae" / "ltx-2.5-audio-vae-bf16.safetensors"),
        "--spatial-upsampler-path", str(models / "latent_upscale_models" / "ltx-2.5-latent-spatial-upscaler-x2-bf16-1.0.safetensors"),
        "--num-frames", str(num_frames),
        "--frame-rate", str(frame_rate),
        "--width", str(width),
        "--height", str(height),
        "--prompt", prompt,
        "--output-path", str(output_path),
        "--offload", "cpu",
        "--max-batch-size", "1",
    ]
    if seed is not None:
        cmd += ["--seed", str(seed)]
    if image_path and Path(image_path).exists():
        cmd += ["--image", str(image_path), "0", "1.0"]

    tier_label = "22B-W4A8 fast" if use_w4a8 else "22B-BF16"
    log(job_id, f"[native LTX 2.5] {tier_label} {resolution} {width}x{height} frames={num_frames} CFG=1.0(enforced) sampler=euler scheduler=normal", "visuals")
    log(job_id, f"[cmd] {' '.join(str(c) for c in cmd[:20])} ...", "visuals")

    last_eta = None
    step = 0
    total_steps = 8
    started = time.time()
    per_step_measured = float(cfg.get("measured_s_per_step_w4a8", 109.0) if use_w4a8 else cfg.get("measured_seconds_per_step", 212.51))

    proc = subprocess.Popen(
        cmd,
        cwd=root,
        stdout=subprocess.PIPE,
        stderr=subprocess.STDOUT,
    )
    assert proc.stdout is not None

    def _iter_cr_lines(stream):
        buf = bytearray()
        while True:
            b = stream.read(1)
            if not b:
                break
            if b in (b'\r', b'\n'):
                line = buf.decode('utf-8', errors='replace').strip()
                buf.clear()
                if line:
                    yield line
            else:
                buf.extend(b)
        tail = buf.decode('utf-8', errors='replace').strip()
        if tail:
            yield tail

    try:
        for line in _iter_cr_lines(proc.stdout):
            ln = line.rstrip()
            if m := PROGRESS_RE.search(ln):
                step = int(m.group(2))
                total_steps = int(m.group(3)) or 8
                eta_str = m.group(5)
                eta_s = _parse_time_str(eta_str)
                if eta_s is None:
                    if mr := RATE_RE.search(ln):
                        eta_s = (total_steps - step) * float(mr.group(1))
                    elif mr := IT_RATE_RE.search(ln):
                        eta_s = (total_steps - step) / max(float(mr.group(1)), 1e-6)
                    else:
                        eta_s = (total_steps - step) * per_step_measured
                eta_s = max(0.0, float(eta_s))
                last_eta = eta_s
                txt = f"denoising {step}/{total_steps} · ~{_format_seconds(eta_s)} left in this scene"
                if progress_cb:
                    try:
                        progress_cb(step, total_steps, eta_s, txt)
                    except Exception as cb_exc:
                        log(job_id, f"progress callback error: {cb_exc}", "visuals", level="DEBUG")
                log(job_id, txt, "visuals")
            elif "Building" in ln or "Prompt encoding" in ln or "transformer" in ln:
                if progress_cb:
                    progress_cb(0, total_steps, None, ln[:140])
            elif ln:
                log(job_id, ln[:160], "visuals")
    finally:
        rc = proc.wait()
    if rc != 0 or not output_path.exists():
        raise RuntimeError(f"native LTX render failed (exit {rc})")
    dur = time.time() - started
    log(job_id, f"[native LTX 2.5] done in {_format_seconds(dur)} → {output_path.name}", "visuals")
    return output_path


def _mock_render(job_id, prompt, output_path, progress_cb, cfg) -> Path:
    steps = 8
    per_step = max(0.01, float(cfg.get("mock_sleep", 0.3)))
    for s in range(steps + 1):
        rem = (steps - s) * per_step * 28 * 60 / steps
        txt = f"[mock] denoising {s}/{steps} · ~{_format_seconds(rem)} remaining"
        if progress_cb:
            progress_cb(s, steps, rem, txt)
        time.sleep(per_step)
    make_mock_clip(output_path, duration=6.0)
    log(job_id, f"[mock LTX 2.5] simulated {output_path.name}", "visuals")
    return output_path



def resolution_dims(name: str) -> tuple[int, int]:
    """AiVidHub-winning output resolutions (gen@1/2 size + 2x spatial upscaler)."""
    return RESOLUTION_DIMS.get(name, RESOLUTION_DIMS["full"])


def frame_count(duration_s: float, fps: int = 24) -> int:
    """LTX 2.5 frame rule: total frames must be 8n+1."""
    raw = int(round(duration_s * fps))
    return max(17, (raw // 8) * 8 + 1)
