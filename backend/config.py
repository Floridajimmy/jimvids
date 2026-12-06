"""Application configuration with persistent settings stored in jimvids_config.json."""
from __future__ import annotations

import json
import os
from pathlib import Path
from typing import Literal

BASE_DIR = Path(__file__).resolve().parent.parent
CONFIG_FILE = BASE_DIR / "jimvids_config.json"
JOBS_DIR = BASE_DIR / "jobs"
ASSETS_DIR = BASE_DIR / "assets"
WORKFLOWS_DIR = BASE_DIR / "backend" / "comfy_workflows"
SFX_DIR = ASSETS_DIR / "sfx"

DEFAULT_CONFIG: dict = {
    # ComfyUI
    "comfyui_url": os.getenv("COMFYUI_URL", "http://127.0.0.1:8188"),
    "comfyui_timeout_seconds": 1800,

    # Local LLM (OpenAI-compatible: Ollama / LM Studio / vLLM / llama.cpp server)
    "llm_api_base": os.getenv("LLM_API_BASE", "http://127.0.0.1:11434/v1"),
    "llm_api_key": os.getenv("LLM_API_KEY", "ollama"),
    "llm_model": os.getenv("LLM_MODEL", "qwen2.5:14b-instruct"),
    "llm_timeout_seconds": 300,

    # ElevenLabs — female voiceover default (Rachel) per creator preference
    "elevenlabs_api_key": os.getenv("ELEVENLABS_API_KEY", ""),
    "elevenlabs_voice_id": os.getenv("ELEVENLABS_VOICE_ID", "21m00Tcm4TlvDq8ikWAM"),  # Rachel (female)
    "elevenlabs_model_id": "eleven_multilingual_v2",

    # Pipeline constraints (RTX 3090 friendly)
    "max_clip_seconds": 12.0,
    "target_scene_speech_seconds": 10.5,
    "scenes_per_video_target": 12,
    "video_width": 1280,
    "video_height": 720,
    "video_fps": 24,

    # Verified LTX 2.5 quality rules (enforced to prevent rainbow-static output)
    # CFG must be 1.0; sampler euler; scheduler normal; ~8 steps for distilled
    "ltx_frame_rate": 24,
    "ltx_motion_bucket": 127,
    "ltx_inference_steps": 8,           # distilled LTX 2.5 sweet spot (dev: 20-40)
    "ltx_cfg": 1.0,                     # ENFORCED: CFG 1.0 prevents rainbow static
    "ltx_sampler": "euler",
    "ltx_scheduler": "normal",
    "vram_headroom_gb": 4.0,

    # Renderer engine: "native_ltx" (verified CLI on this 3090) | "comfy"
    #                  | "minimax_h3" (open-weights MiniMax H3 via ComfyUI) | "mock"
    "render_engine": "native_ltx",
    # MiniMax H3 (open weights, 33.1B) — local rendering through ComfyUI >= 0.30.
    # VRAM: 8 GB works with the quantized build + system-RAM offload (slow),
    # comfortable at 12-16 GB, full quality at 24 GB+.
    # Files come from https://huggingface.co/Comfy-Org/MiniMax-H3 (~35 GB quantized).
    "h3_unet": "minimax_h3_fl2va_pruned_int8_convrot.safetensors",   # models/diffusion_models/
    "h3_clip": "qwen3vl_32b_minimax_h3_nvfp4_awq.safetensors",       # models/text_encoders/
    "h3_video_vae": "minimax_h3_video_vae_int8_convrot.safetensors", # models/vae/
    "h3_audio_vae": "minimax_h3_audio_vae_fp32.safetensors",         # models/vae/
    "h3_turbo": False,                      # 8-step turbo LoRA = much faster
    "h3_lora": "minimax_h3_fl2v_turbo_8step_v1.0_comfyui_bf16.safetensors",  # models/loras/
    "h3_steps": 20,                         # sampling steps without the turbo LoRA
    # What to do with the soundtrack H3 renders into each clip:
    #   "muted"   — drop it (narration only; matches the LTX pipeline exactly)
    #   "ambience" — mix it under narration at -12 dB (wind, room tone, footsteps)
    "h3_audio": "muted",
    # ETA estimate per clip for the H3 engine (seconds) — refined from real renders
    "minimax_seconds_per_clip": 300.0,
    "native_ltx_python": os.getenv(
        "NATIVE_LTX_PYTHON",
        r"D:\AiVidHub-LTX25-verify\LTX-2\.venv\Scripts\python.exe",
    ),
    "native_ltx_root": os.getenv(
        "NATIVE_LTX_ROOT", r"D:\AiVidHub-LTX25-verify\LTX-2"
    ),
    "native_ltx_models": os.getenv(
        "NATIVE_LTX_MODELS",
        r"D:\AiVidHub-LTX25-verify\LTX-2\models\ltx-2.5",
    ),
    # Checkpoint tier: "22b" (original BF16) | "22b_w4a8" (quantized ~1.95x fast path)
    "ltx_model_tier": "22b",
    "measured_s_per_step_w4a8": 109.0,
    # Clip resolution: "full" (768×512) | "preview" (640×360) | "draft" (512×320)
    "render_resolution": "full",
    # Measured on this RTX 3090 (212.51 s per step × 8 steps ≈ 28.3 min per clip at full res)
    "measured_seconds_per_step": 212.51,

    # RunPod cloud GPU burst rendering (serverless ComfyUI)
    "runpod_api_key": os.getenv("RUNPOD_API_KEY", ""),
    "runpod_endpoint_id": os.getenv("RUNPOD_ENDPOINT_ID", ""),
    "runpod_worker_type": os.getenv("RUNPOD_WORKER_TYPE", "auto"),
    "default_scene_target": "local",    # "local" | "runpod"

    # Presentation style/format: "full_motion" | "cartoon" | "talking_head" |
    # "slideshow" | "hybrid" | "concert"
    "default_style": "full_motion",

    # Characters & LoRAs folder
    "characters_dir": str(ASSETS_DIR / "characters"),
    "facefusion_runtime": os.getenv(
        "FACEFUSION_RUNTIME",
        r"D:\AiVidHub-LTX25-verify\FaceFusion\runtime",
    ),

    # Caption provider: "whisperx" | "faster-whisper" | "elevenlabs" | "mock"
    "caption_provider": "faster-whisper",
    "caption_style": {
        "fontsize": 36,
        "fontcolor": "&H00FFFFFF",
        "outlinecolor": "&H00101010",
        "outline": 3,
        "alignment": 2,
        "marginv": 70,
    },

    # yt-dlp research
    # Direct AI image generation (slideshows without ComfyUI): "direct" | "comfyui" | "gradient"
    "image_engine": "direct",
    "image_model": "flux-schnell",
    "image_engine_python": r"D:\AiVidHub-LTX25-verify\LTX-2\.venv\Scripts\python.exe",  # Python with torch+CUDA for GPU images
    "sdxl_models_dir": str(BASE_DIR / "models" / "sdxl"),
    "zimage_model_dir": str(BASE_DIR / "models" / "z-image-turbo"),
    "wangp_url": "http://127.0.0.1:7860",
    # Video AI model tier: "22b" (default, native LTX 2.5) | "2b" | "distilled-lora" | "wan22"
    "video_model_tier": "22b",
    "ytdlp_enabled": True,
    "research_max_videos": 8,

    # App
    "jobs_dir": str(JOBS_DIR),
    "music_dir": str(ASSETS_DIR / "music"),
    "presets_dir": str(ASSETS_DIR / "presets"),
    "auth_required": True,
    "auto_approve_scenes": False,
    "generate_shorts": True,
    "skip_intro_card": False,
    "intro_card_duration": 5.0,
    "music_duck_db": -22,
    "host": "0.0.0.0",
    "port": 8000,

    # Personal watermark overlay (bottom-right: photo + name + title/contact)
    "watermark": {
        "enabled": False,
        "photo_path": "",
        "name": "",
        "title_line": "",
        "contact": "",
        "opacity": 0.9,
    },
    # Reusable affiliate / promo paragraphs appended to every description
    "affiliate_block": "",
    # Sound effects: whoosh at scene cuts
    "sfx_enabled": True,
    # Multi-channel profiles (list of channel dicts)
    "channel_profiles": [],
    # Default intro template style
    "default_intro_style": "epic",

    # Mock / simulation mode for testing without GPU
    "mock_mode": False,
    "mock_sleep": 0.3,
    "log_level": "INFO",
}


def load_config() -> dict:
    cfg = dict(DEFAULT_CONFIG)
    stored = {}
    if CONFIG_FILE.exists():
        try:
            stored = json.loads(CONFIG_FILE.read_text(encoding="utf-8"))
            cfg.update(stored)
        except Exception:
            pass
    # Env overrides apply as defaults ONLY when the stored config hasn't
    # chosen a value yet (so the Settings UI can persistently override them)
    for k, v in [
        ("comfyui_url", os.getenv("COMFYUI_URL")),
        ("llm_api_base", os.getenv("LLM_API_BASE")),
        ("llm_model", os.getenv("LLM_MODEL")),
        ("elevenlabs_api_key", os.getenv("ELEVENLABS_API_KEY")),
        ("elevenlabs_voice_id", os.getenv("ELEVENLABS_VOICE_ID")),
        ("render_engine", os.getenv("JIMVIDS_ENGINE")),
    ]:
        if v and k not in stored:
            cfg[k] = v
    # JIMVIDS_MOCK env default ONLY when stored config hasn't decided yet
    if "mock_mode" not in stored:
        if os.getenv("JIMVIDS_MOCK", "").lower() in ("1", "true", "yes"):
            cfg["mock_mode"] = True
    return cfg

ENV_MAP = {
    "comfyui_url": "COMFYUI_URL",
    "llm_api_base": "LLM_API_BASE",
    "llm_api_key": "LLM_API_KEY",
    "llm_model": "LLM_MODEL",
    "elevenlabs_api_key": "ELEVENLABS_API_KEY",
    "elevenlabs_voice_id": "ELEVENLABS_VOICE_ID",
    "render_engine": "JIMVIDS_ENGINE",
    "mock_mode": "JIMVIDS_MOCK",
}


def save_config(updates: dict) -> dict:
    updates = dict(updates)
    if "runpod_endpoint_id" in updates and isinstance(updates["runpod_endpoint_id"], str):
        s = updates["runpod_endpoint_id"].strip().split("?")[0].rstrip("/")
        updates["runpod_endpoint_id"] = s.split("/")[-1]
    cfg = load_config()
    for k, v in updates.items():
        if k in DEFAULT_CONFIG and k not in (
            "jobs_dir",
            "music_dir",
            "presets_dir",
            "characters_dir",
        ):
            cfg[k] = v
    for k in updates:
        envk = ENV_MAP.get(k)
        if envk:
            os.environ.pop(envk, None)
    CONFIG_FILE.write_text(json.dumps(cfg, indent=2), encoding="utf-8")
    # Sync .env so new shell launches also pick up updated values
    dotenv = BASE_DIR / ".env"
    if dotenv.exists():
        try:
            lines = []
            for line in dotenv.read_text(encoding="utf-8").splitlines():
                if "=" in line and not line.strip().startswith("#"):
                    ek, _ = line.split("=", 1)
                    ek = ek.strip()
                    rev = {v: kk for kk, v in ENV_MAP.items()}
                    ck = rev.get(ek)
                    if ck and ck in updates:
                        v = cfg.get(ck)
                        line = f"{ek}={v}" if v is not None else ""
                lines.append(line)
            dotenv.write_text("\n".join(l for l in lines if l != "") + "\n")
        except Exception:
            pass
    return cfg


# Duration presets for the Create page timeframe picker.
# Scene estimates: ~1 scene per 10.5 s of target speech, clipped by 12 s rule.
# Measured 3090 speed: 212.5 s/step × 8 steps = 28.3 min per clip at full res,
# ~13 min in preview mode.
DURATION_PRESETS: list[dict] = [
    {"seconds": 15, "label": "15 seconds", "category": "shorts", "estimated_scenes": 3, "chapter_mode": False, "render_est": "~1–1.5h full / ~40m preview", "badge": "Short"},
    {"seconds": 30, "label": "30 seconds", "category": "shorts", "estimated_scenes": 4, "chapter_mode": False, "render_est": "~1.5–2h full / ~50m preview", "badge": "Short"},
    {"seconds": 45, "label": "45 seconds", "category": "shorts", "estimated_scenes": 5, "chapter_mode": False, "render_est": "~2–2.5h full / ~1h preview", "badge": "Short"},
    {"seconds": 60, "label": "1 minute", "category": "shorts", "estimated_scenes": 6, "chapter_mode": False, "render_est": "~3h full / ~1.3h preview", "badge": "Short"},
    {"seconds": 120, "label": "2 minutes", "category": "long", "estimated_scenes": 12, "chapter_mode": False, "render_est": "~6h full / ~2.6h preview", "badge": None},
    {"seconds": 300, "label": "5 minutes", "category": "long", "estimated_scenes": 29, "chapter_mode": False, "render_est": "~14h full / ~6h preview", "badge": None},
    {"seconds": 480, "label": "8 minutes", "category": "long", "estimated_scenes": 46, "chapter_mode": True, "render_est": "~22h full / ~10h preview", "badge": "Chapters"},
    {"seconds": 600, "label": "10 minutes", "category": "long", "estimated_scenes": 58, "chapter_mode": True, "render_est": "~27h full / ~12.5h preview", "badge": "Chapters"},
    {"seconds": 900, "label": "15 minutes", "category": "long", "estimated_scenes": 86, "chapter_mode": True, "render_est": "~40h full / ~18h preview", "badge": "Chapters"},
    {"seconds": 1200, "label": "20 minutes", "category": "long", "estimated_scenes": 114, "chapter_mode": True, "render_est": "~54h full / ~25h preview", "badge": "Chapters"},
]

STYLE_OPTIONS: list[dict] = [
    {"id": "full_motion", "name": "Full Motion (LTX)", "desc": "Photorealistic 3D/realistic motion on the 22B model — highest quality, longest render", "speed": "slowest (~28 min/clip)"},
    {"id": "cartoon", "name": "Cartoon / 2D", "desc": "2D animated look with LoRA-styled or AnimateDiff pipelines — 2–5× faster", "speed": "medium"},
    {"id": "talking_head", "name": "Talking Head", "desc": "Audio-driven face animation puppeteering one character face across all scenes", "speed": "fast (~1–2 min/clip)"},
    {"id": "slideshow", "name": "Slideshow + Audio", "desc": "Ken-Burns animated stills + narration + captions — full 20-min video in ~1 hour", "speed": "fastest"},
    {"id": "hybrid", "name": "Hybrid", "desc": "Slideshow body with 5–10 LTX hero moments — best-of-both daily format", "speed": "medium"},
    {"id": "concert", "name": "Concert / Music Video", "desc": "Upload a song (Suno/Udio), pick a performer & genre, get drone intros, crowd shots, beat-synced cuts and lip-sync", "speed": "medium"},
]

RESOLUTION_OPTIONS: list[dict] = [
    {"id": "full", "label": "Full (768×512)", "desc": "Best quality — finals and overnight renders", "speed": "~28 min/clip"},
    {"id": "preview", "label": "Preview (640×360)", "desc": "Review resolution — 2× faster, then upscale finals", "speed": "~13 min/clip"},
    {"id": "draft", "label": "Draft (512×320)", "desc": "Fast audition quality — 3× faster", "speed": "~8 min/clip"},
]


NEGATIVE_PROMPT_SETS: dict[str, str] = {
    "default": "blurry, low quality, warped face, distorted hands, morphing artifacts, text watermark",
    "cinematic": "blurry, low quality, warped face, distorted hands, morphing artifacts, text watermark, flat lighting, oversaturated, amateur footage, jitter",
    "cartoon": "blurry, low quality, photorealism, photograph, 3D render, morphing artifacts, text watermark",
    "no_text": "blurry, low quality, text, words, letters, subtitles, watermarks, logo",
    "strict": "blurry, low quality, ugly, deformed, extra limbs, bad anatomy, morphing artifacts, jitter, flickering, text watermark, oversaturated, undersaturated",
    "clean": "blurry, low quality, noise, artifacts",
}


def resolve_negative_prompt(job) -> str:
    if getattr(job, "negative_prompt_set", "default") == "custom" and getattr(job, "negative_prompt_custom", None):
        return job.negative_prompt_custom
    return NEGATIVE_PROMPT_SETS.get(getattr(job, "negative_prompt_set", "default"), NEGATIVE_PROMPT_SETS["default"])


INTRO_STYLES: dict[str, dict[str, str]] = {
    "epic": {
        "label": "Epic Cinematic",
        "description": "dramatic cinematic lighting, slow push-in, movie-poster composition",
    },
    "minimal": {
        "label": "Bold Minimal",
        "description": "bold typographic focus, clean high-contrast graphic",
    },
    "doc": {
        "label": "Documentary Hook",
        "description": "grounded real-world wide establishing shot, slow zoom",
    },
    "comic": {
        "label": "Comic Splash",
        "description": "bold animated comic-panel pop energy, vivid colors",
    },
}

def resolve_intro_direction(job) -> str:
    custom = getattr(job, "intro_prompt", None)
    if custom:
        return custom
    style = getattr(job, "intro_style", "epic")
    return INTRO_STYLES.get(style, INTRO_STYLES["epic"])["description"]
