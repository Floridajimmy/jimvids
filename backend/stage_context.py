"""Execution context passed to each pipeline stage."""

from __future__ import annotations

import asyncio
from pathlib import Path
from typing import Callable
from backend import database as db
from backend.clients.comfy_client import ComfyClient
from backend.clients.elevenlabs_client import ElevenLabsClient
from backend.clients.llm_client import LLMClient
from backend.clients.whisper_client import CaptionClient
from backend.clients.yt_client import YTResearchClient
from backend.config import load_config
from backend.models import Job, StageName


class StageContext:
    def __init__(self, job: Job, progress_callback: Callable[[float, str], None] | None = None, mock: bool | None = None):
        self.job = job
        self._progress_cb = progress_callback
        self.cfg = load_config()
        self.comfy = ComfyClient()
        self.eleven = ElevenLabsClient()
        self.llm = LLMClient()
        self.yt = YTResearchClient()
        self.captions = CaptionClient()
        self.mock: bool = mock if mock is not None else self.cfg.get("mock_mode", False)
        self.job_dir = Path(self.cfg["jobs_dir"]) / job.id
        self.job_dir.mkdir(parents=True, exist_ok=True)
        self.audio_dir = self.job_dir / "audio"
        self.video_dir = self.job_dir / "scenes"
        self.audio_dir.mkdir(exist_ok=True)
        self.video_dir.mkdir(exist_ok=True)

    def log(self, message: str, stage: str = "general", level: str = "INFO") -> None:
        db.log(self.job.id, message, stage=stage, level=level)

    def save(self) -> None:
        db.save_job(self.job)

    def set_stage(self, stage: StageName, msg: str = "") -> None:
        self.job.current_stage = stage
        self.job.progress_message = msg or stage
        self.job.stage_history.append({"stage": stage, "message": msg})
        self.save()

    def report_progress(self, percent: float, message: str = "") -> None:
        self.job.stage_progress = max(0.0, min(100.0, percent))
        if message:
            self.job.progress_message = message
        self.job.progress = self._overall_progress()
        self.save()
        if self._progress_cb:
            try:
                self._progress_cb(self.job.progress, message or self.job.progress_message)
            except Exception:
                pass

    STAGE_WEIGHTS: list[tuple[str, float]] = [
        ("scout", 5),
        ("script", 10),
        ("voice", 10),
        ("character", 10),
        ("visuals", 30),
        ("review", 3),
        ("title", 5),
        ("captions", 5),
        ("stitch", 10),
        ("shorts", 8),
        ("export", 4),
    ]

    def _overall_progress(self) -> float:
        total = 0.0
        for name, weight in self.STAGE_WEIGHTS:
            if name == self.job.current_stage:
                total += weight * (self.job.stage_progress / 100.0)
                break
            total += weight
        return round(min(total, 99.0), 1)

    async def sleep(self, seconds: float) -> None:
        await asyncio.sleep(seconds)
