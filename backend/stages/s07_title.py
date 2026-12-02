"""Stage 7 — Title / Intro Card: still title card (prepended as animated clip) + separate thumbnail.
Both are regenerable at any time from the dashboard after clips are done.
Honors `skip_intro_card`: if enabled, no intro.mp4 is prepended to the final video.
"""
from __future__ import annotations
import json
import logging
from pathlib import Path
from backend.clients.comfy_client import inject_template_params
from backend.config import WORKFLOWS_DIR, resolve_intro_direction
from backend.ffmpeg_utils import extract_frame, image_ken_burns, make_branded_thumbnail
from backend.gpu_manager import GPUWorkload
from backend.mock_engine import make_gradient_image
from backend.models import Job
from backend.stage_context import StageContext

logger = logging.getLogger("jimvids.stage.title")


def _best_scene_frame(job: Job, ctx: StageContext, out: Path) -> bool:
    """Extract a representative frame from the first completed scene video."""
    for sc in job.scenes:
        vp = sc.video_path or sc.original_video_path
        if vp and Path(vp).exists():
            if extract_frame(Path(vp), out, timestamp=1.5):
                return True
    return False


async def generate_title_card(job: Job, ctx: StageContext) -> Path:
    out = ctx.job_dir / "intro_card.png"
    direction = resolve_intro_direction(job)
    prompt = (
        f"YouTube video title card artwork for: {job.title_text}. "
        f"{direction}, high production quality, space for text overlay"
    )

    def _mock_title():
        make_gradient_image(
            out, width=1280, height=720,
            text=f"{job.title_text[:60]}\n\n{job.description_text[:120]}",
            seed=sum(ord(c) for c in job.title_text),
        )

    if ctx.mock:
        _mock_title()
        await ctx.sleep(ctx.cfg.get("mock_sleep", 0.3) / 2)
        return out

    engine = ctx.cfg.get("image_engine", "direct")
    # Priority 1: Direct AI image generator (FLUX.1-schnell / SDXL)
    if engine == "direct":
        try:
            from backend.clients.direct_image import generate_image
            model = ctx.cfg.get("image_model", "flux-schnell")
            await generate_image(prompt, out, model=model, negative_prompt=job.negative_prompt_custom or "", ctx=ctx)
        except Exception as exc:
            ctx.log(f"Direct AI image engine not ready for title card ({exc}) — run scripts\\install_image_engine.ps1 to enable FLUX images.", stage="title", level="WARN")

    # Priority 2: ComfyUI image workflow (FLUX/SDXL)
    if not out.exists():
        try:
            ok, _ = await ctx.comfy.is_reachable()
            if not ok or not (WORKFLOWS_DIR / "flux_image.json").exists():
                raise RuntimeError("ComfyUI not reachable")
            tmpl = json.loads((WORKFLOWS_DIR / "flux_image.json").read_text(encoding="utf-8"))
            wf = inject_template_params(
                tmpl,
                {
                    "PROMPT": prompt,
                    "NEGATIVE": "blurry, low quality, distorted text",
                    "WIDTH": 1280,
                    "HEIGHT": 720,
                    "FILENAME_PREFIX": f"jimvids_{job.id}_title",
                },
            )
            async with GPUWorkload("ComfyUI Title Card", auto_unload=True):
                pid = await ctx.comfy.queue_prompt(wf)
                hist = await ctx.comfy.wait_prompt(pid, client_id="jimvids-title")
            outs = ctx.comfy.extract_outputs(hist)
            if outs:
                fn, sub, typ = outs[0]
                await ctx.comfy.download_output(fn, sub, typ, dest=out)
            else:
                raise RuntimeError("No image output")
        except Exception as exc:
            ctx.log(f"ComfyUI title card failed ({exc}); using illustrated title fallback", stage="title", level="WARN")

    # Priority 3: honest illustrated fallback
    if not out.exists():
        _mock_title()
    return out


async def generate_thumbnail(job: Job, ctx: StageContext) -> Path:
    out = ctx.job_dir / "thumbnail.png"
    prompt = (
        f"YouTube thumbnail for video titled: {job.title_text}. "
        f"Bold expressive composition, high-contrast, face with curious expression, vibrant colors, clickable"
    )

    def _mock_thumb():
        frame = ctx.job_dir / "_thumb_frame.jpg"
        if _best_scene_frame(job, ctx, frame):
            make_branded_thumbnail(frame, job.title_text or job.topic, out)
        else:
            make_gradient_image(out, width=1280, height=720,
                                text=f"THUMBNAIL\n{job.title_text[:60]}", seed=99)

    if ctx.mock:
        _mock_thumb()
        await ctx.sleep(ctx.cfg.get("mock_sleep", 0.3) / 2)
        return out

    engine = ctx.cfg.get("image_engine", "direct")
    # Priority 1: Direct AI image generator
    if engine == "direct":
        try:
            from backend.clients.direct_image import generate_image
            model = ctx.cfg.get("image_model", "flux-schnell")
            await generate_image(prompt, out, model=model, seed=99, negative_prompt=job.negative_prompt_custom or "", ctx=ctx)
        except Exception as exc:
            ctx.log(f"Direct image for thumbnail failed ({exc})", stage="title", level="WARN")

    # Priority 2: Real scene-video frame + bold title branding (never a blank gradient)
    if not out.exists():
        frame = ctx.job_dir / "_thumb_frame.jpg"
        if _best_scene_frame(job, ctx, frame):
            if make_branded_thumbnail(frame, job.title_text or job.topic, out):
                ctx.log("Thumbnail created from scene video frame + title branding", stage="title")

    # Priority 3: ComfyUI image workflow
    if not out.exists():
        try:
            ok, _ = await ctx.comfy.is_reachable()
            if not ok or not (WORKFLOWS_DIR / "flux_image.json").exists():
                raise RuntimeError("ComfyUI not reachable")
            tmpl = json.loads((WORKFLOWS_DIR / "flux_image.json").read_text(encoding="utf-8"))
            wf = inject_template_params(
                tmpl,
                {
                    "PROMPT": prompt,
                    "NEGATIVE": "blurry, low quality",
                    "WIDTH": 1280,
                    "HEIGHT": 720,
                    "FILENAME_PREFIX": f"jimvids_{job.id}_thumb",
                },
            )
            async with GPUWorkload("ComfyUI Thumbnail", auto_unload=True):
                pid = await ctx.comfy.queue_prompt(wf)
                hist = await ctx.comfy.wait_prompt(pid, client_id="jimvids-thumb")
            outs = ctx.comfy.extract_outputs(hist)
            if outs:
                fn, sub, typ = outs[0]
                await ctx.comfy.download_output(fn, sub, typ, dest=out)
            else:
                raise RuntimeError("No image output")
        except Exception as exc:
            ctx.log(f"ComfyUI thumbnail failed ({exc}); using illustrated thumbnail fallback", stage="title", level="WARN")

    # Priority 4: gradient thumbnail fallback
    if not out.exists():
        _mock_thumb()
    return out


async def run(job: Job, ctx: StageContext) -> Job:
    skip = bool(getattr(job, "skip_intro_card", False)) or bool(ctx.cfg.get("skip_intro_card", False))
    if skip:
        ctx.set_stage("title", "Skipping intro card (creating YouTube thumbnail)…")
        ctx.report_progress(50, "Creating YouTube thumbnail…")
        thumb = await generate_thumbnail(job, ctx)
        job.thumbnail_path = str(thumb)
        job.intro_card_path = None
        old_intro = ctx.job_dir / "intro.mp4"
        if old_intro.exists():
            old_intro.unlink()
        ctx.report_progress(100, "Thumbnail ready (intro card skipped)")
        ctx.log(f"Title assets saved: {thumb.name} (intro card skipped by setting)", stage="title")
        return job

    ctx.set_stage("title", "Generating title/intro card and thumbnail…")
    ctx.report_progress(20, "Creating intro card artwork…")
    intro = await generate_title_card(job, ctx)
    job.intro_card_path = str(intro)
    ctx.report_progress(50, "Creating YouTube thumbnail…")
    thumb = await generate_thumbnail(job, ctx)
    job.thumbnail_path = str(thumb)
    ctx.report_progress(80, "Animating intro card into video clip…")
    intro_vid = ctx.job_dir / "intro.mp4"
    image_ken_burns(intro, intro_vid, duration=float(ctx.cfg.get("intro_card_duration", 5.0)), fps=ctx.cfg["video_fps"])
    ctx.report_progress(100, "Title card and thumbnail ready")
    ctx.log(f"Title assets saved: {intro.name}, {thumb.name}, {intro_vid.name}", stage="title")
    return job
