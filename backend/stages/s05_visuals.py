"""Stage 5 — Visuals: LTX 2.5 video generation with verified quality rules.

Renders sequentially (<=12s clips), GPU memory cleared between renders,
ETA countdown computed per scene and overall, per-scene Local/RunPod routing.
"""
from __future__ import annotations

import json
import logging
from datetime import UTC, datetime, timedelta
from pathlib import Path
from typing import Any

from backend import database as db
from backend.config import resolve_negative_prompt
from backend.clients.comfy_client import inject_template_params, adapt_video_workflow_no_vhs
from backend.clients.ltx25_cli import check_available as ltx_available, frame_count, render_scene as native_render
from backend.clients.runpod_client import render_scene_runpod, runpod_configured
from backend.config import WORKFLOWS_DIR
from backend.ffmpeg_utils import get_media_duration, image_ken_burns, merge_scene_av
from backend.models import ETAInfo

def calc_eta(scene_step: int, total_scenes: int, done_scenes: int, scene_steps: int = 8) -> ETAInfo:
    """ETA math calibrated from the measured 212.51 s/step on this RTX 3090."""
    per_step = 212.51
    per_clip = per_step * scene_steps
    rem_in_scene = max(0, scene_steps - scene_step) * per_step
    rem_scenes = max(0, total_scenes - done_scenes - 1)
    total_eta = rem_in_scene + rem_scenes * per_clip
    fin = datetime.now(UTC) + timedelta(seconds=total_eta)
    current = min(total_scenes, done_scenes + 1)
    return ETAInfo(
        scene_current=current if total_scenes else None,
        scene_total=total_scenes,
        scene_step=scene_step,
        scene_steps_total=scene_steps,
        scene_eta_seconds=round(rem_in_scene),
        total_eta_seconds=round(total_eta),
        finishes_at=fin.strftime("%b %d, %H:%M UTC") if total_eta else None,
        speed_label=f"~{_format_seconds(per_clip)} per clip on this GPU",
    )

from backend.gpu_manager import GPUWorkload, check_vram_ok, clear_all_memory
from backend.mock_engine import make_mock_clip
from backend.models import Job, Scene
from backend.music_video import lipsync_performer
from backend.stage_context import StageContext

logger = logging.getLogger("jimvids.stage.visuals")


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


def _build_full_prompt(job: Job, sc: Scene, preset: Any) -> str:
    parts = []
    # Character/LoRA trigger word prefix
    if job.character_id:
        c = db.load_character(job.character_id)
        if c and c.trigger_word:
            parts.append(c.trigger_word)
    parts.append(sc.visual_prompt)
    if getattr(job, "visual_style_prompt", None):
        parts.append(job.visual_style_prompt)
    if preset and preset.motion_prompt:
        parts.append(preset.motion_prompt)
    if preset and preset.visual_style_suffix:
        parts.append(preset.visual_style_suffix)
    return ", ".join(p for p in parts if p)


async def render_scene_video(job: Job, sc: Scene, ctx: StageContext, preset: Any) -> Path:
    """Render a single scene clip via the configured engine, <=12s max."""
    cfg = ctx.cfg
    fps = cfg["ltx_frame_rate"]
    max_secs = cfg["max_clip_seconds"]
    target_secs = min(max_secs, max(sc.audio_duration or cfg["target_scene_speech_seconds"], 4.0))
    length_frames = frame_count(target_secs, fps)
    out_video = ctx.video_dir / f"scene_{sc.id:03d}.mp4"
    full_prompt = _build_full_prompt(job, sc, preset)
    resolution = sc.render_resolution or job.render_resolution or "full"

    if ctx.mock:
        make_mock_clip(out_video, duration=target_secs, seed=sc.id * 7)
        await ctx.sleep(ctx.cfg.get("mock_sleep", 0.3))
        return out_video

    # Concert performer lip-sync (FaceFusion) for starring scenes
    if job.style_format == "concert" and job.character_anchor_path and Path(job.character_anchor_path).exists():
        ff = Path(cfg.get("facefusion_runtime", ""))
        performer_keywords = ("performer", "solo", "mic", "chorus", "close-up", "guitar")
        is_performer = any(k in (sc.visual_prompt or "").lower() for k in performer_keywords)
        if ff.is_dir() and (ff / "facefusion.py").is_file() and is_performer and job.music_track:
            try:
                import subprocess
                tgt = ctx.cfg.get("target_scene_speech", 10.5)
                seg = ctx.audio_dir / f"scene_{sc.id:03d}.mp3"
                if not seg.exists():
                    subprocess.run(["ffmpeg", "-y", "-ss", f"{(sc.id-1)*tgt:.1f}", "-t", f"{target_secs:.1f}",
                                    "-i", job.music_track, "-c", "copy", str(seg)], capture_output=True, timeout=60)
                if seg.exists():
                    ctx.set_stage("visuals", f"Scene {sc.id}/{len(job.scenes)} · lip-syncing performer with FaceFusion…")
                    lipsync_performer(seg, Path(job.character_anchor_path), out_video)
                    if out_video.exists():
                        return out_video
            except Exception as exc:
                ctx.log(f"FaceFusion lip-sync skipped ({exc}); rendering stage visuals instead", stage="visuals", level="WARN")

    # Slideshow scenes: ken-burns still images (seconds per scene!)
    if job.style_format == "slideshow":
        return await _render_slideshow_scene(job, sc, ctx, full_prompt, out_video, target_secs)

    # RunPod per-scene cloud routing (with master override)
    use_runpod = (sc.target == "runpod") or (
        job.send_all_to_runpod and bool(cfg.get("runpod_api_key")) and bool(cfg.get("runpod_endpoint_id"))
    )
    if use_runpod:
        return await _render_runpod(job, sc, ctx, full_prompt, out_video, length_frames, fps, resolution)

    # Native LTX-2.5 CLI (verified command on this machine)
    engine = cfg.get("render_engine", "native_ltx")
    # MiniMax H3 (open weights, runs locally in ComfyUI >= 0.30)
    if engine == "minimax_h3":
        return await _render_minimax_h3(job, sc, ctx, full_prompt, out_video, length_frames, fps, target_secs)
    if engine == "native_ltx" and ltx_available()["available"]:
        return await _render_native(job, sc, ctx, full_prompt, out_video, resolution, length_frames, fps)

    # ComfyUI fallback
    return await _render_comfy(job, sc, ctx, preset, full_prompt, out_video, length_frames, fps, target_secs)


async def _render_slideshow_scene(job, sc, ctx, full_prompt, out_video, target_secs) -> Path:
    still = ctx.video_dir / f"still_{sc.id:03d}.png"
    if ctx.mock:
        from backend.mock_engine import make_gradient_image
        make_gradient_image(still, text=f"[SIMULATION PREVIEW]\nSCENE {sc.id}\n{sc.visual_prompt[:60]}", seed=sc.id * 11)
        image_ken_burns(still, out_video, duration=target_secs, fps=ctx.cfg['ltx_frame_rate'])
        await ctx.sleep(ctx.cfg.get('mock_sleep', 0.3) / 3)
        return out_video
    engine = ctx.cfg.get("image_engine", "direct")
    # Priority 1: Standalone direct AI image generator (diffusers FLUX/SDXL — no ComfyUI needed)
    if engine == "direct" and not still.exists():
        try:
            from backend.clients.direct_image import generate_image
            model = ctx.cfg.get("image_model", "flux-schnell")
            ctx.set_stage("visuals", f"Scene {sc.id}/{len(job.scenes)} · generating AI image…")
            await generate_image(sc.visual_prompt, still, model=model, seed=sc.id * 11, negative_prompt=job.negative_prompt_custom or "", ctx=ctx)
        except Exception as exc:
            ctx.log(f"Direct AI image engine not ready ({exc}) — using placeholder slides. Run: scripts\\install_image_engine.ps1 to enable real FLUX images.", stage="visuals", level="WARN")
    # Priority 2: ComfyUI image workflow (FLUX/SDXL)
    if not still.exists():
        try:
            ok, _ = await ctx.comfy.is_reachable()
            if ok and (WORKFLOWS_DIR / "flux_image.json").exists():
                tmpl = json.loads((WORKFLOWS_DIR / "flux_image.json").read_text(encoding="utf-8"))
                wf = inject_template_params(tmpl, {
                    "PROMPT": full_prompt,
                    "NEGATIVE": resolve_negative_prompt(job),
                    "WIDTH": 1280, "HEIGHT": 720,
                    "FILENAME_PREFIX": f"jimvids_{job.id}_sc{sc.id:03d}",
                })
                async with GPUWorkload("ComfyUI Scene Image", auto_unload=True):
                    pid = await ctx.comfy.queue_prompt(wf)
                    hist = await ctx.comfy.wait_prompt(pid, client_id="jimvids-slide")
                outs = ctx.comfy.extract_outputs(hist)
                if outs:
                    fn, sub, typ = outs[0]
                    await ctx.comfy.download_output(fn, sub, typ, dest=still)
        except Exception as exc:
            ctx.log(f"ComfyUI slide image failed ({exc}); using illustrated slide fallback", stage="visuals", level="WARN")
    # Priority 2.5: RunPod cloud FLUX (works with the official runpod-workers/worker-comfyui template)
    if not still.exists() and runpod_configured() and (WORKFLOWS_DIR / "flux_image.json").exists():
        try:
            tmpl = json.loads((WORKFLOWS_DIR / "flux_image.json").read_text(encoding="utf-8"))
            wf = inject_template_params(tmpl, {
                "PROMPT": sc.visual_prompt[:600], "NEGATIVE": resolve_negative_prompt(job),
                "WIDTH": 1280, "HEIGHT": 720,
                "FILENAME_PREFIX": f"jimvids_{job.id}_sc{sc.id:03d}",
            })
            ctx.set_stage("visuals", f"Scene {sc.id}/{len(job.scenes)} · generating AI image on RunPod FLUX…")
            res = render_scene_runpod(job.id, wf, still)
            still = Path(res)
        except Exception as exc:
            ctx.log(f"RunPod slide image failed ({exc}); using illustrated slide fallback", stage="visuals", level="WARN")
    # Priority 3: honest illustrated fallback (never fake AI)
    if not still.exists():
        from backend.mock_engine import make_gradient_image
        make_gradient_image(still, text=f"SCENE {sc.id}\n\n{sc.visual_prompt[:120]}", seed=sc.id * 11)
    image_ken_burns(still, out_video, duration=target_secs, fps=ctx.cfg['ltx_frame_rate'])
    return out_video


async def _render_runpod(job, sc, ctx, full_prompt, out_video, length_frames, fps, resolution) -> Path:
    dims = {"full": (768, 512), "preview": (640, 360), "draft": (512, 320)}.get(resolution, (768, 512))
    tmpl = adapt_video_workflow_no_vhs(json.loads((WORKFLOWS_DIR / "ltx_t2v.json").read_text(encoding="utf-8")))
    neg = resolve_negative_prompt(job)
    wf = inject_template_params(tmpl, {
        "PROMPT": full_prompt, "NEGATIVE": neg,
        "WIDTH": dims[0], "HEIGHT": dims[1], "LENGTH": length_frames,
        "STEPS": 8, "FRAME_RATE": fps, "MOTION_BUCKET": ctx.cfg["ltx_motion_bucket"],
        "FILENAME_PREFIX": f"jimvids_{job.id}_sc{sc.id:03d}",
    })
    prompt_payload = {
        "prompt": full_prompt, "negative_prompt": neg,
        "width": dims[0], "height": dims[1], "num_frames": length_frames, "fps": fps,
        "seed": sc.id * 101,
    }
    def cb(txt):
        ctx.set_stage("visuals", f"Scene {sc.id}/{len(job.scenes)} · {txt}")
    res = render_scene_runpod(job.id, wf, out_video, progress_cb=cb, prompt_payload=prompt_payload)
    from backend.ffmpeg_utils import ensure_mp4
    return ensure_mp4(res)


async def _render_native(job, sc, ctx, full_prompt, out_video, resolution, length_frames, fps) -> Path:
    total_scenes = len(job.scenes)
    per_step = float(ctx.cfg.get("measured_seconds_per_step", 212.51))
    scale = {"preview": 0.5, "draft": 0.3}.get(resolution, 1.0)
    per_step_eff = per_step * scale

    def cb(step, total_steps, eta_s, txt):
        job.eta.scene_current = sc.id
        job.eta.scene_total = total_scenes
        job.eta.scene_step = step
        job.eta.scene_steps_total = total_steps
        eta = eta_s if eta_s is not None else max(0, total_steps - step) * per_step_eff
        rem_scenes = max(0, total_scenes - sc.id)
        total_eta = eta + rem_scenes * total_steps * per_step_eff
        job.eta.scene_eta_seconds = eta
        job.eta.total_eta_seconds = total_eta
        fin = datetime.now(UTC) + timedelta(seconds=total_eta)
        job.eta.finishes_at = fin.strftime("%b %d, %H:%M UTC")
        job.eta.speed_label = f"~{_format_seconds(per_step_eff * total_steps)} per clip on this GPU"
        ctx.set_stage("visuals", f"Scene {sc.id}/{total_scenes} · {txt} · finish {job.eta.finishes_at}")
        ctx.report_progress(5 + 90 * ((sc.id - 1 + step / total_steps) / total_scenes))

    start_img = (sc.start_image_path if sc.start_image_path and Path(sc.start_image_path).exists() else None) or (job.character_anchor_path if job.character_anchor_path and Path(job.character_anchor_path).exists() else None)
    return native_render(job.id, full_prompt, out_video, resolution=resolution, num_frames=length_frames, frame_rate=fps, seed=sc.id * 101, progress_cb=cb, image_path=start_img)


async def _render_comfy(job, sc, ctx, preset, full_prompt, out_video, length_frames, fps, target_secs) -> Path:
    cfg = ctx.cfg
    start_img = (sc.start_image_path if sc.start_image_path and Path(sc.start_image_path).exists() else None) or (job.character_anchor_path if job.character_anchor_path and Path(job.character_anchor_path).exists() else None)
    use_i2v = bool(start_img)
    tmpl = json.loads((WORKFLOWS_DIR / ("ltx_i2v.json" if use_i2v else "ltx_t2v.json")).read_text(encoding="utf-8"))
    uploaded_name = "__IMAGE__"
    if use_i2v:
        uploaded_name = await ctx.comfy.upload_image(Path(start_img))
    wf = inject_template_params(tmpl, {
        "PROMPT": full_prompt,
        "NEGATIVE": resolve_negative_prompt(job),
        "IMAGE": uploaded_name,
        "WIDTH": cfg["video_width"], "HEIGHT": cfg["video_height"],
        "LENGTH": length_frames,
        # Verified quality rules: 8 steps, cfg=1.0 for distilled LTX 2.5
        "STEPS": 8, "CFG": 1.0,
        "FRAME_RATE": fps, "MOTION_BUCKET": cfg["ltx_motion_bucket"],
        "FILENAME_PREFIX": f"jimvids_{job.id}_sc{sc.id:03d}",
    })
    total_scenes = len(job.scenes)
    per_clip = float(cfg.get("measured_seconds_per_step", 212.51)) * 8

    async def _progress(pct: float) -> None:
        rem_clip = per_clip * max(0.0, 1.0 - pct / 100.0)
        rem_scenes = max(0, total_scenes - sc.id)
        total_eta = rem_clip + rem_scenes * per_clip
        job.eta.scene_current = sc.id
        job.eta.scene_total = total_scenes
        job.eta.scene_eta_seconds = rem_clip
        job.eta.total_eta_seconds = total_eta
        fin = datetime.now(UTC) + timedelta(seconds=total_eta)
        job.eta.finishes_at = fin.strftime("%b %d, %H:%M UTC")
        ctx.set_stage("visuals", f"Scene {sc.id}/{total_scenes} · {_format_seconds(rem_clip)} left · total ~{_format_seconds(total_eta)} · finish {job.eta.finishes_at}")
        ctx.report_progress(5 + 90 * ((sc.id - 1 + pct / 100.0) / total_scenes))

    client_id = f"jimvids-sc-{sc.id}"
    async with GPUWorkload(f"LTX 2.5 Scene {sc.id}", auto_unload=True):
        try:
            pid = await ctx.comfy.queue_prompt(wf, client_id=client_id)
        except Exception as exc:
            if "VHS_VideoCombine" in str(exc):
                ctx.log("VHS_VideoCombine not installed — switching to built-in SaveAnimatedPNG workflow", stage="visuals")
                wf = adapt_video_workflow_no_vhs(wf)
                pid = await ctx.comfy.queue_prompt(wf, client_id=client_id)
            else:
                raise
        hist = await ctx.comfy.wait_prompt(pid, client_id=client_id, progress_cb=_progress)
    outs = ctx.comfy.extract_outputs(hist)
    if not outs:
        raise RuntimeError("No video output produced by ComfyUI workflow")
    fn, sub, typ = outs[0]
    await ctx.comfy.download_output(fn, sub, typ, dest=out_video)
    from backend.ffmpeg_utils import ensure_mp4
    return ensure_mp4(out_video)


def _snap32(v: int) -> int:
    """H3 canvas inputs are multiples of 32."""
    return max(32, int(round(v / 32.0)) * 32)


async def _render_minimax_h3(job, sc, ctx, full_prompt, out_video, length_frames, fps, target_secs) -> Path:
    """Local MiniMax H3 render (open weights, 33.1B) through ComfyUI.

    Produces video with native stereo audio. Needs ComfyUI >= 0.30.0 and the
    Comfy-Org/MiniMax-H3 model files; works from 8 GB VRAM with the quantized
    weights + system-RAM offload (slow), comfortable at 12-16 GB.
    """
    cfg = ctx.cfg
    start_img = (sc.start_image_path if sc.start_image_path and Path(sc.start_image_path).exists() else None) or (
        job.character_anchor_path if job.character_anchor_path and Path(job.character_anchor_path).exists() else None
    )
    tmpl = json.loads((WORKFLOWS_DIR / ("minimax_h3_i2v.json" if start_img else "minimax_h3_t2v.json")).read_text(encoding="utf-8"))
    uploaded_name = None
    if start_img:
        uploaded_name = await ctx.comfy.upload_image(Path(start_img))

    turbo = bool(cfg.get("h3_turbo"))
    params = {
        "PROMPT": full_prompt,
        "WIDTH": _snap32(cfg.get("video_width", 1280)),
        "HEIGHT": _snap32(cfg.get("video_height", 720)),
        "LENGTH": int(length_frames),          # H3 snaps to its 17k+5 frame grid
        "SEED": sc.id * 101,
        "STEPS": 8 if turbo else int(cfg.get("h3_steps", 20)),
        "FRAME_RATE": fps,
        "FILENAME_PREFIX": f"jimvids_{job.id}_sc{sc.id:03d}",
        "UNET_NAME": cfg.get("h3_unet"),
        "CLIP_NAME": cfg.get("h3_clip"),
        "VIDEO_VAE": cfg.get("h3_video_vae"),
        "AUDIO_VAE": cfg.get("h3_audio_vae"),
    }
    if uploaded_name:
        params["IMAGE"] = uploaded_name
    wf = inject_template_params(tmpl, params)
    if turbo:  # route model through the turbo LoRA
        wf["16"] = {
            "class_type": "LoraLoaderModelOnly",
            "inputs": {"lora_name": cfg.get("h3_lora"), "strength_model": 1.0, "model": ["1", 0]},
            "_meta": {"title": "MiniMax H3 turbo LoRA"},
        }
        wf["9"]["inputs"]["model"] = ["16", 0]
        wf["10"]["inputs"]["model"] = ["16", 0]

    total_scenes = len(job.scenes)
    per_clip = float(cfg.get("minimax_seconds_per_clip", 300.0))

    async def _progress(pct: float) -> None:
        rem_clip = per_clip * max(0.0, 1.0 - pct / 100.0)
        rem_scenes = max(0, total_scenes - sc.id)
        total_eta = rem_clip + rem_scenes * per_clip
        job.eta.scene_current = sc.id
        job.eta.scene_total = total_scenes
        job.eta.scene_eta_seconds = rem_clip
        job.eta.total_eta_seconds = total_eta
        fin = datetime.now(UTC) + timedelta(seconds=total_eta)
        job.eta.finishes_at = fin.strftime("%b %d, %H:%M UTC")
        job.eta.speed_label = f"~{_format_seconds(per_clip)} per clip (MiniMax H3)"
        ctx.set_stage("visuals", f"Scene {sc.id}/{total_scenes} · H3 {_format_seconds(rem_clip)} left · total ~{_format_seconds(total_eta)} · finish {job.eta.finishes_at}")
        ctx.report_progress(5 + 90 * ((sc.id - 1 + pct / 100.0) / total_scenes))

    client_id = f"jimvids-h3-sc-{sc.id}"
    async with GPUWorkload(f"MiniMax H3 Scene {sc.id}", auto_unload=True):
        pid = await ctx.comfy.queue_prompt(wf, client_id=client_id)
        hist = await ctx.comfy.wait_prompt(pid, client_id=client_id, progress_cb=_progress)
    outs = ctx.comfy.extract_outputs(hist)
    if not outs:
        raise RuntimeError("No video output produced by the MiniMax H3 workflow")
    fn, sub, typ = outs[0]
    await ctx.comfy.download_output(fn, sub, typ, dest=out_video)
    from backend.ffmpeg_utils import ensure_mp4
    return ensure_mp4(out_video)


async def run(job: Job, ctx: StageContext) -> Job:
    ctx.set_stage("visuals", "Rendering visual clips with LTX 2.5…")
    ctx.report_progress(5, "Checking VRAM and render readiness…")
    ctx.log("Visual render stage started (sequential, GPU memory cleared between renders)", stage="visuals")
    preset = db.load_preset(job.style_preset)
    total = len(job.scenes)
    # Seed a realistic baseline ETA immediately so the countdown is never "0s"
    per_step_seed = float(ctx.cfg.get("measured_seconds_per_step", 212.51))
    scale_seed = {"preview": 0.5, "draft": 0.3}.get(job.render_resolution, 1.0)
    per_clip_seed = per_step_seed * scale_seed * 8
    job.eta = ETAInfo(
        scene_current=1 if total else 0,
        scene_total=total,
        scene_step=0,
        scene_steps_total=8,
        scene_eta_seconds=round(per_clip_seed),
        total_eta_seconds=round(per_clip_seed * total),
        finishes_at=(datetime.now(UTC) + timedelta(seconds=per_clip_seed * total)).strftime("%b %d, %H:%M UTC"),
        speed_label=f"~{_format_seconds(per_clip_seed)} per clip on this GPU",
    )
    for sc in job.scenes:
        if sc.video_path and Path(sc.video_path).exists() and sc.status == "done":
            continue
        ok, reason = await check_vram_ok()
        if not ok:
            ctx.log(f"VRAM check: {reason}; unloading and retrying", stage="visuals", level="WARN")
            await clear_all_memory()
            await ctx.sleep(2)
            ok, reason = await check_vram_ok(headroom_gb=2.0)
            if not ok:
                raise RuntimeError(reason)
        sc.status = "rendering"
        # Seed scene ETA before denoise starts so warmup/load phase shows a real number
        per_clip_seed = float(ctx.cfg.get("measured_seconds_per_step", 212.51)) * {"preview": 0.5, "draft": 0.3}.get(getattr(sc, "render_resolution", None) or job.render_resolution, 1.0) * 8
        job.eta.scene_current = sc.id
        job.eta.scene_total = total
        job.eta.scene_step = 0
        job.eta.scene_steps_total = 8
        job.eta.scene_eta_seconds = per_clip_seed
        job.eta.total_eta_seconds = per_clip_seed * max(1, total - sc.id + 1)
        job.eta.finishes_at = (datetime.now(UTC) + timedelta(seconds=job.eta.total_eta_seconds)).strftime("%b %d, %H:%M UTC")
        job.eta.speed_label = f"~{_format_seconds(per_clip_seed)} per clip on this GPU"
        ctx.report_progress(5 + 90 * ((sc.id - 1) / max(total, 1)), f"Rendering scene {sc.id}/{total}…")
        try:
            raw_vid = await render_scene_video(job, sc, ctx, preset)
            dur = get_media_duration(raw_vid)
            if dur > 12.1:
                ctx.log(f"Scene {sc.id} raw video is {dur:.1f}s (>12s cap); trim recommended", stage="visuals", level="WARN")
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
            ctx.log(f"Scene {sc.id} rendered ({sc.video_duration:.1f}s)", stage="visuals")
            # Recalibrate future ETA from this real scene's measured step time
            step_time = dur / 8.0
            if step_time > 10:
                cfg_dict = dict(ctx.cfg)
                cfg_dict["measured_seconds_per_step"] = round(step_time, 2)
                from backend.config import save_config
                try:
                    save_config({"measured_seconds_per_step": cfg_dict["measured_seconds_per_step"]})
                    ctx.log(f"ETA recalibrated from live measurement: {cfg_dict['measured_seconds_per_step']:.1f} s/step", stage="visuals")
                except Exception:
                    pass
        except Exception as exc:
            sc.status = "failed"
            sc.error = str(exc)[:400]
            ctx.log(f"Scene {sc.id} render failed: {exc}", stage="visuals", level="ERROR")
        finally:
            try:
                await clear_all_memory()
            except Exception:
                pass
            ctx.save()
    done = sum(1 for s in job.scenes if s.status == "done")
    ctx.report_progress(100, f"{done}/{total} scenes rendered")
    ctx.log(f"Visual stage finished: {done}/{total} scenes rendered", stage="visuals")
    return job
