"""Pydantic data models for the JimVids pipeline."""
from __future__ import annotations
import secrets

from datetime import UTC, datetime
from typing import Any, Literal
from pydantic import BaseModel, Field, field_validator


def _now() -> str:
    return datetime.now(UTC).isoformat()


StageName = Literal[
    "idle",
    "scout",
    "script",
    "voice",
    "character",
    "visuals",
    "review",
    "title",
    "captions",
    "stitch",
    "shorts",
    "export",
    "completed",
    "failed",
]
JobStatus = Literal["pending", "running", "paused", "completed", "failed"]

StyleFormat = Literal[
    "full_motion",
    "cinematic",
    "cartoon",
    "talking_head",
    "slideshow",
    "hybrid",
    "concert",
    "shorts_only",
]
SceneTarget = Literal["local", "runpod"]
ConcertGenre = Literal["country", "rap", "rock", "pop", "edm"]


class Chapter(BaseModel):
    """Logical script section used for chapter-based long videos."""

    id: int
    title: str = ""
    thesis: str = ""  # what this chapter argues / shows
    visual_motif: str = ""
    target_scenes: int = 10
    scene_start_id: int = 1
    scene_count: int = 0


class Scene(BaseModel):
    id: int
    narration: str = ""
    visual_prompt: str = ""
    audio_path: str | None = None
    audio_duration: float = 0.0
    video_path: str | None = None
    video_duration: float = 0.0
    status: Literal["pending", "ready", "rendering", "done", "failed"] = "pending"
    error: str | None = None
    reroll_count: int = 0
    approved: bool = False
    source_notes: str | None = None  # factual source links/notes
    chapter_id: int | None = None
    target: SceneTarget = "local"  # per-scene local vs runpod routing
    render_resolution: str | None = None  # None = use job default
    start_image_path: str | None = None  # I2V first frame
    custom_video_path: str | None = None  # user-uploaded video replacement
    custom_audio_path: str | None = None  # user-uploaded voiceover
    duration_override: float | None = None


class ShortItem(BaseModel):
    id: int
    title: str = ""
    hook: str = ""
    caption_text: str = ""
    source_scene_ids: list[int] = Field(default_factory=list)
    video_path: str | None = None
    srt_path: str | None = None
    status: Literal["pending", "done", "failed"] = "pending"
    duration: float = 0.0


class StylePreset(BaseModel):
    id: str = Field(default_factory=lambda: secrets.token_hex(6))
    name: str
    description: str = ""
    character_prompt: str = ""
    visual_style_suffix: str = ""  # appended to every visual prompt
    motion_prompt: str = ""
    character_anchor_path: str | None = None
    # Verified LTX 2.5 quality rules (distilled): steps=8, cfg=1.0 (enforced)
    ltx_steps: int = 8
    ltx_cfg: float = 1.0
    music_track: str | None = None
    created_at: str = Field(default_factory=_now)


class CharacterProfile(BaseModel):
    """Named character/LoRA folder profile (e.g. 'Rusty the Dog', 'Jimmy host')."""

    id: str = Field(default_factory=lambda: secrets.token_hex(6))
    name: str
    lora_filename: str = ""
    trigger_word: str = ""
    anchor_image_url: str | None = None
    style: str = "cartoon"  # cartoon / realistic / 3d / anime
    negative_prompt: str = ""
    notes: str = ""
    created_at: str = Field(default_factory=_now)
    updated_at: str = Field(default_factory=_now)


class CharacterProfileCreate(BaseModel):
    name: str
    lora_filename: str = ""
    trigger_word: str = ""
    anchor_image_url: str | None = None
    style: str = "cartoon"
    negative_prompt: str = ""
    notes: str = ""


class ResearchItem(BaseModel):
    title: str
    url: str
    views: int | None = None
    duration: int | None = None
    channel: str | None = None
    description: str | None = None


class ETAInfo(BaseModel):
    scene_current: int = 0
    scene_total: int = 0
    scene_step: int = 0
    scene_steps_total: int = 8
    scene_eta_seconds: float = 0.0
    total_eta_seconds: float = 0.0
    finishes_at: str = ""
    speed_label: str = ""

ETA = ETAInfo  # alias for s05 ETA helpers


class Job(BaseModel):
    id: str
    topic: str
    niche: str = ""
    style_preset: str = "cinematic"
    character_anchor_path: str | None = None
    character_id: str | None = None
    music_track: str | None = None
    target_duration_seconds: int = 150  # 2.5 min default
    style_format: StyleFormat = "full_motion"

    @field_validator("style_format", mode="before")
    def _normalize_format(cls, v):
        return "full_motion" if v == "cinematic" else v
    send_all_to_runpod: bool = False
    render_resolution: str = "full"
    voice_id: str | None = None
    current_stage: StageName = "idle"
    status: JobStatus = "pending"
    progress: float = 0.0  # 0..100
    progress_message: str = "Queued"
    stage_progress: float = 0.0  # 0..100 within current stage
    research_items: list[ResearchItem] = Field(default_factory=list)
    script_text: str = ""
    script_sources: list[str] = Field(default_factory=list)
    script_approved: bool = False
    # Scene-review gate (Option A): pause after rendering clips so you approve scenes before assembly
    auto_approve_scenes: bool = False
    scenes_approved: bool = False
    generate_shorts: bool = True
    skip_intro_card: bool = False
    chapters: list[Chapter] = Field(default_factory=list)
    scenes: list[Scene] = Field(default_factory=list)
    title_text: str = ""
    description_text: str = ""
    intro_card_path: str | None = None
    thumbnail_path: str | None = None
    long_video_path: str | None = None
    long_srt_path: str | None = None
    shorts: list[ShortItem] = Field(default_factory=list)
    export_dir: str | None = None
    eta: ETAInfo = Field(default_factory=ETAInfo)
    visual_style_prompt: str | None = None
    intro_prompt: str | None = None
    intro_style: str = "epic"
    negative_prompt_set: str = "default"
    negative_prompt_custom: str | None = None
    is_sample: bool = False
    sample_seconds: int = 30
    original_song_url: str | None = None
    concert_params: dict[str, Any] = Field(default_factory=dict)
    voiceover_upload_path: str | None = None
    chapters_text_path: str | None = None
    thumbnail_variations: list[str] = Field(default_factory=list)
    created_at: str = Field(default_factory=_now)
    updated_at: str = Field(default_factory=_now)
    error: str | None = None
    stage_history: list[dict[str, Any]] = Field(default_factory=list)


class JobCreate(BaseModel):
    topic: str
    niche: str = ""
    style_preset: str = "cinematic"
    character_image_path: str | None = None
    character_prompt: str | None = None
    target_duration_seconds: int = 150  # 15,30,45,60,120,300,480,600,900,1200
    auto_approve_script: bool = False
    auto_approve_scenes: bool | None = None  # None = use config default
    music_track: str | None = None
    style_format: StyleFormat = "full_motion"
    character_id: str | None = None
    send_all_to_runpod: bool = False
    render_resolution: str = "full"
    voice_id: str | None = None
    generate_shorts: bool | None = None
    skip_intro_card: bool | None = None
    visual_style_prompt: str | None = None
    intro_prompt: str | None = None
    intro_style: str = "epic"
    negative_prompt_set: str = "default"
    negative_prompt_custom: str | None = None
    start_image_path: str | None = None
    channel_profile_id: str | None = None


class ScriptUpdate(BaseModel):
    script_text: str
    scenes: list[Scene] | None = None
    chapters: list[Chapter] | None = None


class RerollRequest(BaseModel):
    scene_id: int
    prompt_override: str | None = None


class BatchScenesRequest(BaseModel):
    scene_ids: list[int]
    action: Literal["approve", "unapprove", "reroll"]


class SceneTargetUpdate(BaseModel):
    scene_id: int
    target: SceneTarget


class ConcertRequest(BaseModel):
    job_id: str | None = None
    song_url: str
    lyrics: str = ""
    genre: ConcertGenre = "country"
    performer_character_id: str | None = None
    venue: str = ""  # outdoor / indoor / stadium / warehouse
    drone_intro: bool = True
    beat_sync: bool = True
    sample: bool = False
    sample_seconds: int = 30


class GPUStatus(BaseModel):
    available: bool = False
    name: str = "none"
    vram_total_gb: float = 0.0
    vram_used_gb: float = 0.0
    vram_free_gb: float = 0.0
    busy: bool = False
    busy_reason: str = "idle"


class PreflightResult(BaseModel):
    ok: bool
    checks: list[dict[str, Any]]


class WatermarkSettings(BaseModel):
    enabled: bool = False
    photo_path: str | None = None
    name: str = ""
    title_line: str = ""
    contact: str = ""
    opacity: float = 0.9


class ChannelProfile(BaseModel):
    id: str = Field(default_factory=lambda: secrets.token_hex(6))
    name: str
    niche: str = ""
    default_style: str = "cinematic"
    voice_id: str | None = None
    intro_style: str = "epic"
    watermark: WatermarkSettings | None = None
    affiliate_block: str = ""
    youtube_upload_privacy: str = "private"
    created_at: str = Field(default_factory=_now)
    updated_at: str = Field(default_factory=_now)
