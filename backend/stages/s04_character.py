"""Stage 4 — Character & Style: create/load reusable Character Anchor Image and save style preset."""

from __future__ import annotations

import logging
from pathlib import Path
from backend import database as db
from backend.clients.comfy_client import inject_template_params
from backend.config import WORKFLOWS_DIR
from backend.mock_engine import make_gradient_image
from backend.models import Job, StylePreset
from backend.stage_context import StageContext

logger = logging.getLogger("jimvids.stage.character")


async def run(job: Job, ctx: StageContext) -> Job:
    ctx.set_stage("character", "Preparing Character Anchor Image and style preset…")
    ctx.report_progress(10, "Loading style preset…")

    preset = db.load_preset(job.style_preset)
    if preset is None:
        preset = StylePreset(id=job.style_preset, name=job.style_preset.title())

    # 1) If the preset or job already has a character anchor image, reuse it
    anchor = (
        (job.character_anchor_path and Path(job.character_anchor_path).exists() and Path(job.character_anchor_path))
        or (preset.character_anchor_path and Path(preset.character_anchor_path).exists() and Path(preset.character_anchor_path))
    )
    anchor_out = ctx.job_dir / "character_anchor.png"

    if anchor:
        ctx.log(f"Reusing existing Character Anchor Image from {anchor}", stage="character")
        job.character_anchor_path = str(anchor)
    else:
        ctx.report_progress(30, "Generating Character Anchor Image via ComfyUI…")
        prompt = (
            preset.character_prompt
            or "cinematic portrait of the video host narrator, expressive face, dramatic key lighting, 8k quality"
        )
        if ctx.mock:
            make_gradient_image(anchor_out, text="CHARACTER ANCHOR\n" + prompt[:40])
            await ctx.sleep(ctx.cfg.get("mock_sleep", 0.3))
        else:
            try:
                import json

                tmpl = json.loads((WORKFLOWS_DIR / "flux_image.json").read_text(encoding="utf-8"))
                wf = inject_template_params(
                    tmpl,
                    {
                        "PROMPT": prompt + ", " + preset.visual_style_suffix,
                        "NEGATIVE": "blurry, low quality, distorted hands, bad face",
                        "WIDTH": 1024,
                        "HEIGHT": 1024,
                        "FILENAME_PREFIX": f"jimvids_{job.id}_anchor",
                    },
                )
                from backend.gpu_manager import GPUWorkload

                async with GPUWorkload("ComfyUI Character Anchor", auto_unload=True):
                    pid = await ctx.comfy.queue_prompt(wf)
                    hist = await ctx.comfy.wait_prompt(pid, client_id="jimvids-anchor")
                outs = ctx.comfy.extract_outputs(hist)
                if outs:
                    fn, sub, typ = outs[0]
                    await ctx.comfy.download_output(fn, sub, typ, dest=anchor_out)
                else:
                    raise RuntimeError("No image output from character workflow")
            except Exception as exc:
                ctx.log(f"ComfyUI anchor generation failed ({exc}); falling back to mock anchor", stage="character", level="WARN")
                make_gradient_image(anchor_out, text="CHARACTER ANCHOR")
        job.character_anchor_path = str(anchor_out)
        ctx.log(f"Character Anchor Image saved at {anchor_out}", stage="character")

    # 2) Save/refresh preset for reuse across future videos
    preset.character_anchor_path = job.character_anchor_path
    preset.character_prompt = (
        preset.character_prompt
        or f"cinematic portrait of the video host, {preset.name.lower()} aesthetic"
    )
    db.save_preset(preset)
    ctx.log(f"Style preset '{preset.name}' saved and reusable across videos", stage="character")

    ctx.report_progress(100, "Character anchor ready")
    return job
