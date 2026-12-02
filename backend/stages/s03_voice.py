"""Stage 3 — Voice: ElevenLabs API generates narration audio per scene.

Default voice is Rachel (female voiceover, per creator preference) from config.
Per-job voice_id overrides it.
"""
from __future__ import annotations

import logging
from pathlib import Path

from backend.mock_engine import make_mock_speech
from backend.models import Job
from backend.stage_context import StageContext

logger = logging.getLogger("jimvids.stage.voice")


async def run(job: Job, ctx: StageContext) -> Job:
    voice = job.voice_id or ctx.cfg.get("elevenlabs_voice_id", "21m00Tcm4TlvDq8ikWAM")
    ctx.set_stage("voice", "Generating narration with ElevenLabs…")
    ctx.report_progress(5, f"Connecting to ElevenLabs (voice: {voice})…")

    eleven_ok = False
    if not ctx.mock:
        ok, msg = await ctx.eleven.is_valid()
        eleven_ok = ok
        if not ok:
            ctx.log(f"ElevenLabs check failed: {msg}; falling back to mock audio", stage="voice", level="WARN")

    total = len(job.scenes)
    for i, sc in enumerate(job.scenes):
        pct = 5 + int(90 * (i / max(total, 1)))
        ctx.report_progress(pct, f"Narrating scene {sc.id}/{total}…")
        if sc.audio_path and sc.audio_duration > 0:
            continue  # resumable: skip scenes already voiced
        out = ctx.audio_dir / f"scene_{sc.id:03d}.mp3"
        try:
            if ctx.mock or not eleven_ok:
                dur = make_mock_speech(out, duration=max(6.0, len(sc.narration.split()) / 2.3))
                await ctx.sleep(ctx.cfg.get("mock_sleep", 0.3) / 2)
            else:
                dur = await ctx.eleven.text_to_speech(sc.narration, out, voice_id=voice)
            sc.audio_path = str(out)
            sc.audio_duration = round(dur, 2)
            if dur > 12.5:
                ctx.log(
                    f"Scene {sc.id} narration {dur:.1f}s exceeds 12s soft cap; clip will loop video",
                    stage="voice",
                    level="WARN",
                )
        except Exception as exc:
            sc.status = "failed"
            sc.error = str(exc)
            ctx.log(f"Voice generation failed for scene {sc.id}: {exc}", stage="voice", level="ERROR")
            raise

    ctx.report_progress(100, f"All {total} scenes voiced (voice: {voice})")
    ctx.log(f"Voice stage complete: {total} audio clips generated", stage="voice")
    return job
