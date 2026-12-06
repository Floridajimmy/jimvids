"""Pipeline orchestrator: 11-stage resumable state machine with review gating,
per-scene Local/RunPod routing, live ETA countdowns, and Concert mode.
"""
from __future__ import annotations

import asyncio
import logging
import uuid
from datetime import UTC, datetime
from pathlib import Path
from typing import Any, Callable

from backend import database as db
from backend.config import load_config, JOBS_DIR
from backend.ffmpeg_utils import get_media_duration, merge_scene_av
from backend.models import (
    Chapter,
    ConcertRequest,
    ETAInfo,
    Job,
    JobCreate,
    JobStatus,
    Scene,
    SceneTarget,
    StageName,
)
from backend.stage_context import StageContext
from backend.stages import (
    s01_scout,
    s02_script,
    s03_voice,
    s04_character,
    s05_visuals,
    s06_review,
    s07_title,
    s08_captions,
    s09_stitch,
    s10_shorts,
    s11_export,
)

logger = logging.getLogger("jimvids.orchestrator")

STAGES: list[tuple[StageName, any]] = [
    ("scout", s01_scout),
    ("script", s02_script),
    ("voice", s03_voice),
    ("character", s04_character),
    ("visuals", s05_visuals),
    ("review", s06_review),
    ("title", s07_title),
    ("captions", s08_captions),
    ("stitch", s09_stitch),
    ("shorts", s10_shorts),
    ("export", s11_export),
]


class Orchestrator:
    def __init__(self):
        self._running_tasks: dict[str, asyncio.Task] = {}
        self._cancel_flags: dict[str, bool] = {}
        self._listeners: list[Callable[[Job], None]] = []
        self._loop: asyncio.AbstractEventLoop | None = None

    def bind_loop(self, loop: asyncio.AbstractEventLoop) -> None:
        self._loop = loop

    def on_job_update(self, cb: Callable[[Job], None]) -> None:
        self._listeners.append(cb)

    def _notify(self, job: Job) -> None:
        for cb in self._listeners:
            try:
                cb(job)
            except Exception:
                pass

    # ---------------- Job lifecycle ----------------
    def create_job(self, req: JobCreate) -> Job:
        job_id = datetime.now(UTC).strftime("%Y%m%d_%H%M%S") + "_" + uuid.uuid4().hex[:6]
        cfg = load_config()
        fmt = "full_motion" if req.style_format == "cinematic" else req.style_format
        job = Job(
            id=job_id,
            topic=req.topic.strip(),
            niche=req.niche.strip(),
            style_preset=req.style_preset,
            character_anchor_path=req.character_image_path,
            character_id=req.character_id,
            style_format=fmt,
            send_all_to_runpod=req.send_all_to_runpod,
            render_resolution=req.render_resolution,
            voice_id=req.voice_id,
            script_approved=req.auto_approve_script,
            auto_approve_scenes=(
                req.auto_approve_scenes
                if req.auto_approve_scenes is not None
                else cfg.get("auto_approve_scenes", False)
            ),
            target_duration_seconds=req.target_duration_seconds,
            generate_shorts=(
                req.generate_shorts if req.generate_shorts is not None else cfg.get("generate_shorts", True)
            ),
            skip_intro_card=(
                getattr(req, "skip_intro_card", None) if getattr(req, "skip_intro_card", None) is not None else cfg.get("skip_intro_card", False)
            ),
            eta=ETAInfo(),
            visual_style_prompt=req.visual_style_prompt,
            intro_prompt=req.intro_prompt,
            intro_style=req.intro_style,
            negative_prompt_set=req.negative_prompt_set,
            negative_prompt_custom=req.negative_prompt_custom,
            status="pending",
        )
        db.save_job(job)
        self._notify(job)
        return job

    def create_concert_job(self, song_path: Path, req: ConcertRequest) -> Job:
        """Music-video mode: choreograph stage visuals around an uploaded song."""
        import shutil
        import subprocess
        from backend.music_video import plan_music_video
        job_id = datetime.now(UTC).strftime("%Y%m%d_%H%M%S") + "_" + uuid.uuid4().hex[:6]
        c = db.load_character(req.performer_character_id) if req.performer_character_id else None
        tag = "[SAMPLE] " if getattr(req, "sample", False) else ""
        job = Job(
            id=job_id,
            topic=f"{tag}Concert: {Path(song_path).stem} ({req.genre})",
            style_preset="concert-live",
            style_format="concert",
            character_id=req.performer_character_id,
            character_anchor_path=c.anchor_image_url if c else None,
            script_approved=True,
            auto_approve_scenes=True,
            is_sample=bool(getattr(req, "sample", False)),
            sample_seconds=getattr(req, "sample_seconds", 30),
            original_song_url=req.song_url,
            concert_params={"genre": req.genre, "performer_character_id": req.performer_character_id, "venue": req.venue, "drone_intro": req.drone_intro},
            status="pending",
        )
        ctx = StageContext(job)
        work_song = song_path
        if getattr(req, "sample", False):
            trimmed = ctx.audio_dir / f"sample_{song_path.name}"
            subprocess.run(["ffmpeg", "-y", "-t", str(getattr(req, "sample_seconds", 30)), "-i", str(song_path), "-c", "copy", str(trimmed)],
                           capture_output=True, timeout=60)
            work_song = trimmed if trimmed.exists() else song_path
        job.scenes = plan_music_video(
            job_id, work_song, genre=req.genre,
            character_name=c.name if c else None, venue=req.venue, drone_intro=req.drone_intro,
        )
        dest = ctx.audio_dir / f"song{song_path.suffix.lower()}"
        shutil.copy(work_song, dest)
        job.music_track = str(dest)
        db.save_job(job)
        self._notify(job)
        return job

    def proceed_to_full_concert_job(self, sample_job_id: str) -> Job:
        """Turn a 30s sample into a full-length concert render."""
        sample = db.load_job(sample_job_id)
        if not sample:
            raise KeyError(sample_job_id)
        song_path = Path(sample.original_song_url or "")
        if not song_path.exists():
            raise FileNotFoundError("Original song file no longer available")
        cp = sample.concert_params or {}
        req = ConcertRequest(
            song_url=str(song_path),
            genre=cp.get("genre", "country"),
            performer_character_id=sample.character_id,
            venue=cp.get("venue", ""),
            drone_intro=cp.get("drone_intro", True),
            sample=False,
        )
        return self.create_concert_job(song_path, req)

    def start(self, job_id: str):
        if job_id in self._running_tasks and not self._running_tasks[job_id].done():
            return
        loop = self._loop
        if loop is None:
            try:
                loop = asyncio.get_running_loop()
            except RuntimeError:
                loop = None
        if loop is not None and loop.is_running():
            t = loop.create_task(self._run(job_id))
            self._running_tasks[job_id] = t
            t.add_done_callback(lambda _: self._running_tasks.pop(job_id, None))
            return t
        return asyncio.run(self._run(job_id))

    def pause(self, job_id: str) -> None:
        self._cancel_flags[job_id] = True
        job = db.load_job(job_id)
        if job:
            job.status = "paused"
            job.progress_message = "Paused by user"
            db.save_job(job)
            self._notify(job)

    def cancel(self, job_id: str) -> None:
        self.pause(job_id)

    # ---------------- Crash recovery ----------------
    def recover_interrupted(self) -> None:
        for job in db.list_jobs(limit=100):
            if job.status == "running":
                job.status = "paused"
                job.progress_message = "Recovered after restart — resume when ready"
                db.save_job(job)
                logger.info("Recovered interrupted job %s -> paused", job.id)

    # ---------------- Main pipeline runner ----------------
    async def _run(self, job_id: str) -> None:
        job = db.load_job(job_id)
        if not job:
            return
        self._cancel_flags[job_id] = False
        ctx = StageContext(job, progress_callback=lambda p, m: self._on_progress(job_id, p, m))
        job.status = "running"
        job.error = None
        db.save_job(job)
        self._notify(job)
        try:
            start_idx = self._stage_index(job.current_stage)
            for name, module in STAGES[start_idx:]:
                if self._cancel_flags.get(job_id):
                    job.status = "paused"
                    db.save_job(job)
                    self._notify(job)
                    return
                # Concert mode skips scout/script/voice stages
                if job.style_format == "concert" and name in ("scout", "script", "voice", "character"):
                    continue
                # Human review gate after script stage
                if name == "voice" and not job.script_approved and job.style_format != "concert":
                    job.current_stage = "script"
                    job.status = "paused"
                    job.progress_message = "Review & approve the script to continue rendering"
                    db.save_job(job)
                    ctx.log("Paused at script review gate — awaiting user approval", stage="script")
                    self._notify(job)
                    return
                # Human review gate after visual scene clips rendered (Option A)
                if name == "title" and not job.auto_approve_scenes and not job.scenes_approved:
                    job.current_stage = "review"
                    job.status = "paused"
                    job.progress_message = "All clips rendered — review scene clips and approve the scenes you want stitched"
                    db.save_job(job)
                    ctx.log("Paused at scene-review gate — awaiting scene approval before assembly", stage="review")
                    self._notify(job)
                    return
                try:
                    job = await module.run(job, ctx)
                except Exception as exc:
                    ctx.log(f"Stage '{name}' crashed: {exc}", stage=name, level="ERROR")
                    job.status = "failed"
                    job.error = f"[{name}] {exc}"
                    job.progress_message = f"Failed at {name}: {str(exc)[:180]}"
                    db.save_job(job)
                    self._notify(job)
                    return
                db.save_job(job)
                self._notify(job)
            job.current_stage = "completed"
            job.status = "completed"
            job.progress = 100.0
            job.progress_message = "All done! Long video + 6 Shorts ready in the export package."
            db.save_job(job)
            self._notify(job)
        finally:
            self._running_tasks.pop(job_id, None)

    @staticmethod
    def _stage_index(stage: StageName) -> int:
        order = [s[0] for s in STAGES]
        return order.index(stage) if stage in order else 0

    def _on_progress(self, job_id: str, percent: float, message: str) -> None:
        job = db.load_job(job_id)
        if job:
            job.progress = percent
            job.progress_message = message
            db.save_job(job)
            self._notify(job)

    # ---------------- Review gate actions ----------------
    def approve_script_and_continue(self, job_id: str) -> Job:
        job = db.load_job(job_id)
        if not job:
            raise KeyError(job_id)
        job.script_approved = True
        job.current_stage = "voice"
        job.status = "running"
        job.progress_message = "Script approved — starting voice generation"
        db.save_job(job)
        self._notify(job)
        self.start(job_id)
        return job

    def approve_scenes_and_continue(self, job_id: str, scene_ids: list[int] | None = None) -> Job:
        job = db.load_job(job_id)
        if not job:
            raise KeyError(job_id)
        if scene_ids is not None:
            approved_set = set(scene_ids)
            for sc in job.scenes:
                sc.approved = sc.id in approved_set
        job.scenes_approved = True
        job.current_stage = "title"
        job.status = "running"
        approved_cnt = sum(1 for sc in job.scenes if sc.approved)
        total_cnt = len(job.scenes)
        job.progress_message = (
            "Starting final assembly" if job.auto_approve_scenes
            else f"Assembling {approved_cnt}/{total_cnt} approved scenes"
        )
        db.save_job(job)
        self._notify(job)
        self.start(job_id)
        return job

    def update_script(
        self, job_id: str, scenes: list[Scene] | None,
        script_text: str | None = None, chapters: list[Chapter] | None = None,
    ) -> Job:
        job = db.load_job(job_id)
        if not job:
            raise KeyError(job_id)
        if chapters is not None:
            job.chapters = chapters
        if scenes is not None:
            job.scenes = scenes
            job.script_text = "\n\n".join(
                f"[{sc.id}] {sc.narration}\nVISUAL: {sc.visual_prompt}" for sc in scenes
            )
        if script_text:
            job.script_text = script_text
        job.current_stage = "script"
        db.save_job(job)
        self._notify(job)
        return job

    # ---------------- Scene approval (per-scene & batch) ----------------
    def set_scene_approved(self, job_id: str, scene_id: int, approved: bool) -> Scene:
        job = db.load_job(job_id)
        if not job:
            raise KeyError(job_id)
        sc = next((s for s in job.scenes if s.id == scene_id), None)
        if not sc:
            raise KeyError(f"scene {scene_id}")
        sc.approved = approved
        db.save_job(job)
        self._notify(job)
        return sc

    def approve_scenes_batch(self, job_id: str, scene_ids: list[int], approved: bool) -> Job:
        job = db.load_job(job_id)
        if not job:
            raise KeyError(job_id)
        target = set(scene_ids)
        for sc in job.scenes:
            if sc.id in target:
                sc.approved = approved
        db.save_job(job)
        self._notify(job)
        return job

    def approve_all_scenes(self, job_id: str) -> Job:
        job = db.load_job(job_id)
        if not job:
            raise KeyError(job_id)
        for sc in job.scenes:
            sc.approved = True
        db.save_job(job)
        self._notify(job)
        return job

    # ---------------- Per-scene RunPod routing & resolution ----------------
    def set_scene_target(self, job_id: str, scene_id: int, target: SceneTarget) -> Scene:
        job = db.load_job(job_id)
        if not job:
            raise KeyError(job_id)
        sc = next((s for s in job.scenes if s.id == scene_id), None)
        if not sc:
            raise KeyError(f"scene {scene_id}")
        sc.target = target
        db.save_job(job)
        self._notify(job)
        return sc

    def set_scene_resolution(self, job_id: str, scene_id: int, resolution: str | None) -> Scene:
        job = db.load_job(job_id)
        if not job:
            raise KeyError(job_id)
        sc = next((s for s in job.scenes if s.id == scene_id), None)
        if not sc:
            raise KeyError(f"scene {scene_id}")
        sc.render_resolution = resolution
        db.save_job(job)
        self._notify(job)
        return sc

    def set_send_all_to_runpod(self, job_id: str, value: bool) -> Job:
        job = db.load_job(job_id)
        if not job:
            raise KeyError(job_id)
        job.send_all_to_runpod = value
        db.save_job(job)
        self._notify(job)
        return job

    def set_render_resolution(self, job_id: str, resolution: str) -> Job:
        job = db.load_job(job_id)
        if not job:
            raise KeyError(job_id)
        job.render_resolution = resolution
        db.save_job(job)
        self._notify(job)
        return job

    # ---------------- Single-scene reroll ----------------
    async def reroll_scene(self, job_id: str, scene_id: int, prompt_override: str | None = None) -> Scene:
        """Reroll ONLY this scene without redoing the rest of the video."""
        job = db.load_job(job_id)
        if not job:
            raise KeyError(job_id)
        sc = next((s for s in job.scenes if s.id == scene_id), None)
        if not sc:
            raise KeyError(f"scene {scene_id}")
        ctx = StageContext(job)
        preset = db.load_preset(job.style_preset)
        if prompt_override:
            sc.visual_prompt = prompt_override
        sc.reroll_count += 1
        sc.status = "rendering"
        sc.approved = False
        if not job.auto_approve_scenes:
            job.scenes_approved = False
        ctx.log(f"Rerolling scene {scene_id} (attempt #{sc.reroll_count})", stage="visuals")
        db.save_job(job)
        try:
            raw_vid = await s05_visuals.render_scene_video(job, sc, ctx, preset)
            if sc.audio_path and Path(sc.audio_path).exists():
                synced = ctx.video_dir / f"scene_{sc.id:03d}_synced.mp4"
                merge_scene_av(
                    raw_vid, Path(sc.audio_path), synced,
                    ambience=(ctx.cfg.get("h3_audio", "muted") == "ambience"),
                )
                sc.video_path = str(synced)
            else:
                sc.video_path = str(raw_vid)
            sc.video_duration = round(get_media_duration(Path(sc.video_path)), 2)
            sc.status = "done"
            sc.error = None
        except Exception as exc:
            sc.status = "failed"
            sc.error = str(exc)[:400]
            ctx.log(f"Scene {scene_id} reroll failed: {exc}", stage="visuals", level="ERROR")
            raise
        finally:
            db.save_job(job)
            self._notify(job)
        job.long_video_path = None
        job.shorts = []
        job.export_dir = None
        db.save_job(job)
        return sc

    async def reroll_scenes_batch(self, job_id: str, scene_ids: list[int]) -> list[Scene]:
        results: list[Scene] = []
        for sid in scene_ids:
            try:
                results.append(await self.reroll_scene(job_id, sid))
            except Exception:
                pass
        return results

    def set_job_auto_approve_scenes(self, job_id: str, value: bool) -> Job:
        job = db.load_job(job_id)
        if not job:
            raise KeyError(job_id)
        job.auto_approve_scenes = value
        db.save_job(job)
        self._notify(job)
        return job

    # ---------------- Intro card / thumbnail regeneration ----------------
    async def regenerate_title_assets(self, job_id: str) -> None:
        job = db.load_job(job_id)
        if not job:
            raise KeyError(job_id)
        ctx = StageContext(job)
        ctx.log("Regenerating intro card and thumbnail", stage="title")
        await s07_title.run(job, ctx)
        db.save_job(job)
        self._notify(job)

    # ---------------- Re-run stitch + shorts + export only ----------------
    async def rebuild_final(self, job_id: str) -> None:
        job = db.load_job(job_id)
        if not job:
            raise KeyError(job_id)
        ctx = StageContext(job)
        job.current_stage = "stitch"
        job.status = "running"
        db.save_job(job)
        self._notify(job)
        for name, module in [("captions", s08_captions), ("stitch", s09_stitch), ("shorts", s10_shorts), ("export", s11_export)]:
            job = await module.run(job, ctx)
            db.save_job(job)
            self._notify(job)
        job.current_stage = "completed"
        job.status = "completed"
        job.progress = 100.0
        job.progress_message = "Rebuild complete!"
        db.save_job(job)
        self._notify(job)


    def replace_title_card(self, job_id: str, image_file: Path) -> Job:
        """User uploaded their own title card image — rebuilds intro.mp4."""
        job = db.load_job(job_id)
        if not job:
            raise KeyError(job_id)
        import shutil
        from backend.ffmpeg_utils import image_ken_burns
        ctx = StageContext(job)
        dest = ctx.job_dir / "intro_card.png"
        shutil.copyfile(image_file, dest)
        job.intro_card_path = str(dest)
        intro_vid = ctx.job_dir / "intro.mp4"
        try:
            image_ken_burns(dest, intro_vid, duration=5.0)
            ctx.log("Custom title card applied and animated intro rebuilt", stage="title")
        except Exception as exc:
            ctx.log(f"Custom title card applied (intro clip build failed: {exc})", stage="title", level="WARN")
        db.save_job(job)
        self._notify(job)
        return job

    def set_scene_video(self, job_id: str, scene_id: int, video_file: Path) -> Scene:
        """User replaces a scene with their own video clip."""
        job = db.load_job(job_id)
        if not job:
            raise KeyError(job_id)
        sc = next((s for s in job.scenes if s.id == scene_id), None)
        if not sc:
            raise KeyError(f"scene {scene_id}")
        import shutil
        ctx = StageContext(job)
        dest = ctx.video_dir / f"scene_{scene_id:03d}.mp4"
        shutil.copyfile(video_file, dest)
        sc.video_path = str(dest)
        sc.custom_video_path = str(dest)
        sc.video_duration = round(get_media_duration(dest), 2)
        sc.status = "done"
        sc.error = None
        ctx.log(f"Scene {scene_id} replaced with user-uploaded video ({sc.video_duration:.1f}s)", stage="visuals")
        db.save_job(job)
        self._notify(job)
        return sc

    def set_scene_audio(self, job_id: str, scene_id: int, audio_file: Path) -> Scene:
        """User supplies their own voiceover per scene."""
        job = db.load_job(job_id)
        if not job:
            raise KeyError(job_id)
        sc = next((s for s in job.scenes if s.id == scene_id), None)
        if not sc:
            raise KeyError(f"scene {scene_id}")
        import shutil
        ctx = StageContext(job)
        dest = ctx.audio_dir / f"scene_{scene_id:03d}.mp3"
        shutil.copyfile(audio_file, dest)
        sc.audio_path = str(dest)
        sc.custom_audio_path = str(dest)
        sc.audio_duration = round(get_media_duration(dest), 2)
        ctx.log(f"Scene {scene_id} narration replaced with user voiceover ({sc.audio_duration:.1f}s)", stage="voice")
        db.save_job(job)
        self._notify(job)
        return sc

    def set_scene_start_image(self, job_id: str, scene_id: int, image_file: Path) -> Scene:
        """Per-scene start image for image-to-video animation."""
        job = db.load_job(job_id)
        if not job:
            raise KeyError(job_id)
        sc = next((s for s in job.scenes if s.id == scene_id), None)
        if not sc:
            raise KeyError(f"scene {scene_id}")
        import shutil
        ctx = StageContext(job)
        dest = ctx.job_dir / f"start_image_scene_{scene_id:03d}{image_file.suffix.lower() or '.png'}"
        shutil.copyfile(image_file, dest)
        sc.start_image_path = str(dest)
        ctx.log(f"Scene {scene_id} start image set — next render will animate from this first frame", stage="visuals")
        db.save_job(job)
        self._notify(job)
        return sc

    def set_job_start_image(self, job_id: str, image_file: Path) -> Job:
        """Whole-video start image anchor."""
        job = db.load_job(job_id)
        if not job:
            raise KeyError(job_id)
        import shutil
        ctx = StageContext(job)
        dest = ctx.job_dir / "character_anchor.png"
        shutil.copyfile(image_file, dest)
        job.character_anchor_path = str(dest)
        ctx.log("Video start-image anchor saved — used as visual seed for all scenes", stage="character")
        db.save_job(job)
        self._notify(job)
        return job

    def set_job_voiceover(self, job_id: str, audio_file: Path) -> Job:
        """Whole-video user voiceover track (replaces per-scene narration at stitch)."""
        job = db.load_job(job_id)
        if not job:
            raise KeyError(job_id)
        import shutil
        ctx = StageContext(job)
        dest = ctx.job_dir / "voiceover.mp3"
        shutil.copyfile(audio_file, dest)
        job.voiceover_upload_path = str(dest)
        ctx.log("Full-video voiceover attached — will replace per-scene narration at final stitch", stage="voice")
        db.save_job(job)
        self._notify(job)
        return job

    def reorder_scenes(self, job_id: str, scene_ids: list[int]) -> list[Scene]:
        """Reorder scene list; scene_ids contains ids in desired new order."""
        job = db.load_job(job_id)
        if not job:
            raise KeyError(job_id)
        by_id = {s.id: s for s in job.scenes}
        new_scenes: list[Scene] = []
        for sid in scene_ids:
            if sid in by_id:
                new_scenes.append(by_id[sid])
        for s in job.scenes:
            if s.id not in scene_ids:
                new_scenes.append(s)
        for i, sc in enumerate(new_scenes, start=1):
            sc.id = i
        job.scenes = new_scenes
        db.save_job(job)
        self._notify(job)
        return new_scenes

    async def rewrite_script(self, job_id: str, style: str) -> Job:
        """Script doctor: punchier, dramatic, simplify, hook."""
        job = db.load_job(job_id)
        if not job:
            raise KeyError(job_id)
        ctx = StageContext(job)
        style_prompts = {
            "punchier": "Rewrite this video narration to be short, punchy, and TikTok-fast. Cut filler words, every sentence must land a point, max 10 words per sentence. Preserve the factual meaning.",
            "dramatic": "Rewrite this video narration with movie-trailer gravity. Build suspense scene by scene, use rhetorical questions and cliffhanger phrasing. Cinematic tone.",
            "simplify": "Rewrite this narration at a 5th-grade reading level. Simple words, clear analogies, one idea per sentence, friendly conversational tone.",
            "hook": "Keep the body scenes exactly as-is but replace scene 1 with a radically stronger curiosity-gap opening hook that stops the scroll in the first 3 seconds.",
        }
        instr = style_prompts.get(style, style_prompts["punchier"])
        prompt = f"""{instr}

CURRENT SCRIPT ({len(job.scenes)} scenes, topic: {job.topic}):
""" + "\n".join(f"Scene {s.id}: {s.narration}" for s in job.scenes) + """

Return the rewritten script in the exact same format: one 'Scene N: <narration>' line per scene."""
        try:
            raw = await ctx.llm.chat([{"role": "user", "content": prompt}])
            import re
            lines = [l.strip() for l in raw.strip().splitlines() if l.strip()]
            new_narrations: list[str] = []
            for ln in lines:
                m = re.match(r"^Scene\s*\d+\s*:\s*(.+)$", ln, re.IGNORECASE)
                if m:
                    new_narrations.append(m.group(1).strip())
            if new_narrations and len(new_narrations) == len(job.scenes):
                for sc, narr in zip(job.scenes, new_narrations):
                    sc.narration = narr
                job.script_text = "\n\n".join(new_narrations)
                job.script_approved = False
                ctx.log(f"Script rewritten with preset '{style}' — review and approve when ready", stage="script")
            else:
                ctx.log("Script rewrite response had unexpected shape; keeping original", stage="script", level="WARN")
        except Exception as exc:
            ctx.log(f"Script rewrite failed ({exc})", stage="script", level="WARN")
        db.save_job(job)
        self._notify(job)
        return job

    async def generate_thumbnail_variations(self, job_id: str) -> list[str]:
        """Generate 3 distinct thumbnail compositions for A/B testing."""
        job = db.load_job(job_id)
        if not job:
            raise KeyError(job_id)
        ctx = StageContext(job)
        from backend.stages.s07_title import generate_thumbnail
        from backend.mock_engine import make_gradient_image
        tvars: list[str] = []
        bases = [
            ("A — Curiosity face", f"YouTube thumbnail for video titled: {job.title_text}. Extreme close-up face with shocked curious expression, bold golden-hour lighting, high contrast, vibrant cinematic colors, clickable curiosity gap composition"),
            ("B — Epic object/scene", f"YouTube thumbnail for video titled: {job.title_text}. Dramatic central object glowing against dark atmospheric background, movie poster composition, deep shadows, cinematic lighting, ultra-detailed"),
            ("C — Graphic minimal", f"YouTube thumbnail for video titled: {job.title_text}. Bold minimalist graphic composition, vivid flat contrasting colors, strong silhouette, clean modern typography-friendly layout, instantly readable at small size"),
        ]
        for label, prompt in bases:
            dest = ctx.job_dir / f"thumbnail_var_{label[:1]}.png"
            try:
                if ctx.mock:
                    make_gradient_image(dest, 1280, 720, label + "\n" + job.title_text[:60])
                else:
                    from backend.clients.direct_image import generate_image
                    await generate_image(prompt, dest, model=ctx.cfg.get("image_model", "flux-schnell"), seed=hash(label) % 99999, ctx=ctx)
                tvars.append(str(dest))
            except Exception as exc:
                ctx.log(f"Thumbnail variation {label[:1]} failed ({exc})", stage="title", level="WARN")
        job.thumbnail_variations = tvars
        ctx.log(f"{len(tvars)} thumbnail variations generated — pick your favorite", stage="title")
        db.save_job(job)
        self._notify(job)
        return tvars

    async def trending_ideas(self, niche: str = "", count: int = 10) -> list[str]:
        """Generate trending video idea hooks for the given niche."""
        cfg = load_config()
        from backend.clients.llm_client import LLMClient
        llm = LLMClient()
        n = niche or "General YouTube trending"
        prompt = f"""Generate {count} high-CTR YouTube faceless video titles for the '{n}' niche. Each title must:
- Have a strong curiosity gap or contrarian angle
- Sound like a real trending documentary/explainer channel
- Be under 70 characters
Return ONLY a numbered list, one title per line, nothing else."""
        try:
            raw = await llm.chat([{"role": "user", "content": prompt}])
            lines = []
            for ln in raw.strip().splitlines():
                ln = ln.strip()
                import re
                ln = re.sub(r"^\\d+[\\).\\-]\\s*", "", ln)
                if ln and len(ln) > 10:
                    lines.append(ln)
            return lines[:count]
        except Exception:
            return [
                "The 2-minute morning habit that rewires focus",
                "Why we procrastinate (and the science to stop)",
                "Is coffee secretly ruining your sleep architecture?",
                "What really happens to your brain on 5 hours of sleep",
                "The hidden architecture of everyday things",
                "Why motivation is a trap (and what actually works)",
                "The science of why certain people never get tired",
                "How ultra-wealthy people actually think about time",
                "The forgotten inventions that shaped everything",
                "What lies beneath Antarctica's ice (science edition)",
            ][:count]

    def delete_render(self, job_id: str) -> dict[str, Any]:
        """Delete only the assembled render files (long video, intro, shorts),
        keeping the job's scenes, audio, and script so the user can re-stitch.
        Fulfills: "needs a way to delete videos under the latest render section."""
        job = db.load_job(job_id)
        if not job:
            raise KeyError(job_id)
        jdir = JOBS_DIR / job_id
        removed: list[str] = []
        candidates = [
            jdir / "long.mp4",
            jdir / "long_watermarked.mp4",
            jdir / "intro.mp4",
            jdir / "intro_card.png",
        ]
        shorts_dir = jdir / "shorts"
        if shorts_dir.is_dir():
            for f in list(shorts_dir.iterdir()):
                candidates.append(f)
        for f in candidates:
            try:
                if f.is_file():
                    f.unlink()
                    removed.append(f.name)
            except Exception:
                pass
        job.long_video_path = None
        if hasattr(job, "shorts"):
            for s in getattr(job, "shorts", []) or []:
                s.file_path = None
        job.status = "paused"
        job.current_stage = "export"
        db.save_job(job)
        self._notify(job)
        return {"ok": True, "removed": removed}

    def clone_job(self, source_job_id: str, overrides: dict[str, Any] | None = None) -> Job:
        """Clone a job's creative settings into a brand-new job ready to run.
        Useful for "rerun at full resolution" after a preview draft."""
        src = db.load_job(source_job_id)
        if not src:
            raise KeyError(source_job_id)
        over = overrides or {}
        req = JobCreate(
            topic=over.get("topic", src.topic),
            niche=over.get("niche", src.niche),
            style_preset=over.get("style_preset", src.style_preset),
            style_format=over.get("style_format", getattr(src, "style_format", "full_motion")),
            character_image_path=over.get("character_image_path", src.character_anchor_path),
            character_id=over.get("character_id", src.character_id),
            target_duration_seconds=over.get("target_duration_seconds", src.target_duration_seconds),
            render_resolution=over.get("render_resolution", getattr(src, "render_resolution", "full")),
            voice_id=over.get("voice_id", src.voice_id),
            send_all_to_runpod=over.get("send_all_to_runpod", getattr(src, "send_all_to_runpod", False)),
            auto_approve_script=over.get("auto_approve_script", getattr(src, "script_approved", False)),
            auto_approve_scenes=over.get("auto_approve_scenes", src.auto_approve_scenes),
            generate_shorts=over.get("generate_shorts", src.generate_shorts),
            skip_intro_card=over.get("skip_intro_card", getattr(src, "skip_intro_card", False)),
            visual_style_prompt=over.get("visual_style_prompt", src.visual_style_prompt),
            intro_prompt=over.get("intro_prompt", src.intro_prompt),
            intro_style=over.get("intro_style", src.intro_style),
            negative_prompt_set=over.get("negative_prompt_set", src.negative_prompt_set),
            negative_prompt_custom=over.get("negative_prompt_custom", src.negative_prompt_custom),
        )
        return self.create_job(req)


orchestrator = Orchestrator()
