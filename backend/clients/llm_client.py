"""OpenAI-compatible client for local Qwen (Ollama, LM Studio, vLLM, llama.cpp).

All LLM calls acquire the GPU mutex so Qwen and video renders never collide.
Supports single-shot scripts, chapter-based long scripts (outline → per-chapter
scenes), and short-form scripts (15s–60s) driven by target duration.
"""

from __future__ import annotations

import json
import logging
from typing import Any
import httpx
from openai import AsyncOpenAI
from backend.config import load_config
from backend.gpu_manager import GPUWorkload

logger = logging.getLogger("jimvids.llm")


SCRIPT_SYSTEM_PROMPT = """You are a professional YouTube video producer. You write faceless documentary/explainer scripts that HOOK the viewer in the first 5 seconds and maintain tension throughout.

CRITICAL CONSTRAINTS:
1. Every scene's narration must fit ~8-11 seconds of spoken English (~20-28 words). NEVER exceed 28 words per scene.
2. If narration for a beat runs longer, split it into multiple consecutive visual scenes.
3. Every scene needs a vivid, cinematic visual prompt describing camera motion, lighting, and action (fits LTX 2.5 video generation).
4. Include real, factual source URLs/notes for claims where applicable.
5. Output PURE JSON ONLY, matching the requested schema. No markdown fences, no commentary."""


class LLMClient:
    def __init__(self):
        cfg = load_config()
        self.api_base = cfg["llm_api_base"].rstrip("/")
        self.api_key = cfg["llm_api_key"]
        self.model = cfg["llm_model"]
        self.timeout = cfg["llm_timeout_seconds"]

    def _client(self) -> AsyncOpenAI:
        return AsyncOpenAI(base_url=self.api_base, api_key=self.api_key, timeout=self.timeout)

    async def is_reachable(self) -> tuple[bool, str]:
        try:
            async with httpx.AsyncClient(timeout=10) as c:
                r = await c.get(f"{self.api_base}/models", headers={"Authorization": f"Bearer {self.api_key}"})
                if r.is_success:
                    return True, "LLM endpoint reachable"
                return False, f"LLM returned HTTP {r.status_code}"
        except Exception as exc:
            return False, str(exc)

    async def list_models(self) -> list[str]:
        try:
            client = self._client()
            res = await client.models.list()
            return [m.id for m in res.data]
        except Exception:
            return []

    async def chat(self, messages: list[dict], temperature: float = 0.7) -> str:
        async with GPUWorkload("Local Qwen LLM", auto_unload=True):
            client = self._client()
            res = await client.chat.completions.create(
                model=self.model,
                messages=messages,
                temperature=temperature,
            )
            return res.choices[0].message.content or ""

    # ---- 1) Short-form scripts (15s–60s) -------------------------------
    async def generate_short_script(
        self, topic: str, niche: str, style_description: str, duration_seconds: int,
        intro_direction: str | None = None,
    ) -> dict[str, Any]:
        """Hook-driven script for a 15–60s vertical/horizontal video."""
        scene_count = {15: 2, 30: 3, 45: 5, 60: 6}.get(duration_seconds, max(2, round(duration_seconds / 10)))
        intro_block = f"""
Creator's intro scene direction: {intro_direction}. Make the opening scene (narration + visual prompt) match this intro concept precisely.""" if intro_direction else ""
        user_prompt = f"""Topic: {topic}
Format: {duration_seconds}-second short video ({scene_count} scenes total). Scene 1 is the cinematic hook.
Niche: {niche or 'general'}
Visual style: {style_description}{intro_block}

Write a {scene_count}-scene script. JSON only:
{{
  "title": "Punchy title (<=60 chars)",
  "description": "1-2 sentence description with #tags",
  "hook": "opening hook sentence verbatim",
  "sources": ["source url if any claim is made"],
  "scenes": [
    {{"narration": "12-24 words, punchy and spoken", "visual_prompt": "cinematic camera description", "source_notes": "optional fact note"}}
  ]
}}"""
        raw = await self.chat(
            [{"role": "system", "content": SCRIPT_SYSTEM_PROMPT}, {"role": "user", "content": user_prompt}],
            temperature=0.7,
        )
        try:
            return _parse_json(raw)
        except RuntimeError as e:
            if "refused" not in str(e):
                raise
            # retry once with wellness framing
            retry_prompt = user_prompt + "\nFraming: informative wellness/science narration for general audiences."
            raw2 = await self.chat(
                [{"role": "system", "content": SCRIPT_SYSTEM_PROMPT}, {"role": "user", "content": retry_prompt}],
                temperature=0.5,
            )
            return _parse_json(raw2)

    # ---- 2) Single-shot scripts (~2–6 min) ----------------------------
    async def generate_script(
        self,
        topic: str,
        niche: str,
        style_description: str,
        research_context: str,
        target_scene_count: int = 12,
        duration_seconds: int = 150,
        progress_cb=None,
        intro_direction: str | None = None,
    ) -> dict[str, Any]:
        """Router: picks short-form (<=60s), chaptered (>=480s / >=40 scenes), or single-shot."""
        if duration_seconds <= 60:
            return await self.generate_short_script(topic, niche, style_description, duration_seconds, intro_direction)
        if duration_seconds >= 480 or target_scene_count >= 40:
            return await self.generate_chaptered_script(
                topic, niche, style_description, research_context, duration_seconds, progress_cb, intro_direction
            )
        intro_block = f"""
INTRO HOOK GUIDANCE FOR SCENE 1: {intro_direction}
Visual and narration in Scene 1 must follow this hook concept.""" if intro_direction else ""
        user_prompt = f"""Topic: {topic}
Niche: {niche or 'general'}
Visual style to match: {style_description}{intro_block}

Top reference content from the niche:
{research_context}

Write a {target_scene_count}-scene YouTube video package. Output this exact JSON:
{{
  "title": "Punchy YouTube title (<=60 chars, curiosity gap)",
  "description": "2-3 sentence YouTube description with #tags",
  "hook": "the opening hook sentence verbatim",
  "sources": ["url1", "url2"],
  "scenes": [
    {{"narration": "20-28 words max, spoken naturally", "visual_prompt": "cinematic camera description", "source_notes": "optional fact source"}}
  ]
}}"""
        raw = await self.chat(
            [{"role": "system", "content": SCRIPT_SYSTEM_PROMPT}, {"role": "user", "content": user_prompt}],
            temperature=0.6,
        )
        data = _parse_json(raw)
        data.setdefault("chapters", [])
        return data

    # ---- 3) Chapter-based scripts (8–20+ min) -------------------------
    async def generate_outline(
        self,
        topic: str,
        niche: str,
        style_description: str,
        research_context: str,
        duration_seconds: int,
    ) -> dict[str, Any]:
        """Stage A of chaptered mode: plan title, hook, sources, and a list of chapters."""
        minutes = max(3, round(duration_seconds / 60))
        # ~10 scenes per minute, 3-6 chapters
        total_scenes = max(18, round(minutes * 6))
        chapter_count = max(3, min(6, round(minutes / 3)))
        user_prompt = f"""Topic: {topic}
Target runtime: {minutes} minutes ({total_scenes} total scenes, split across {chapter_count} chapters).
Niche: {niche or 'general'}
Style: {style_description}

Reference research:
{research_context}

Plan the full video structure. Output JSON only:
{{
  "title": "Punchy YouTube title (<=60 chars, curiosity gap)",
  "description": "2-3 sentence YouTube description with #tags",
  "hook": "the opening hook sentence verbatim",
  "sources": ["real url 1", "real url 2"],
  "chapters": [
    {{"id": 1, "title": "Chapter title", "thesis": "one-sentence argument of this chapter", "visual_motif": "recurring visual theme for this chapter", "target_scenes": 8}}
  ]
}}
Constraints: chapters should build a logical progression; target_scenes across all chapters must sum to about {total_scenes}; first chapter must include the hook."""
        raw = await self.chat(
            [{"role": "system", "content": SCRIPT_SYSTEM_PROMPT}, {"role": "user", "content": user_prompt}],
            temperature=0.6,
        )
        return _parse_json(raw)

    async def generate_chapter_scenes(
        self,
        topic: str,
        chapter: dict[str, Any],
        outline: dict[str, Any],
        chapter_index: int,
        total_chapters: int,
        prev_narration_tails: list[str],
        intro_direction: str | None = None,
    ) -> list[dict[str, Any]]:
        """Stage B of chaptered mode: write scenes for one chapter with continuity context."""
        prev_ctx = " | ".join(prev_narration_tails[-4:]) if prev_narration_tails else "(opening of the video)"
        user_prompt = f"""Topic: {topic}
We are writing Chapter {chapter_index} of {total_chapters}: "{chapter['title']}"
Thesis: {chapter['thesis']}
Visual motif: {chapter.get('visual_motif','')}
Target scene count: {chapter.get('target_scenes', 8)} scenes.

Context from previous narration (maintain narrative continuity, DO NOT repeat):
{prev_ctx}

Write the scenes for this chapter. JSON only:
{{
  "scenes": [
    {{"narration": "20-28 words max, spoken naturally", "visual_prompt": "cinematic camera description fitting the visual motif", "source_notes": "optional fact source"}}
  ]
}}"""
        raw = await self.chat(
            [{"role": "system", "content": SCRIPT_SYSTEM_PROMPT}, {"role": "user", "content": user_prompt}],
            temperature=0.6,
        )
        data = _parse_json(raw)
        return data.get("scenes", [])

    async def generate_chaptered_script(
        self,
        topic: str,
        niche: str,
        style_description: str,
        research_context: str,
        duration_seconds: int,
        progress_cb=None,
        intro_direction: str | None = None,
    ) -> dict[str, Any]:
        """Outline first, then one Qwen call per chapter, then assemble."""
        if progress_cb:
            progress_cb(12, "Planning chapter outline with Qwen…")
        outline = await self.generate_outline(topic, niche, style_description, research_context, duration_seconds)
        chapters_meta = outline.get("chapters", [])
        if not chapters_meta:
            chapters_meta = [
                {"id": 1, "title": "The Hook", "thesis": "introduce the core tension", "visual_motif": "dramatic cinematic", "target_scenes": 8},
                {"id": 2, "title": "The Evidence", "thesis": "walk through the science", "visual_motif": "scientific realism", "target_scenes": 12},
                {"id": 3, "title": "The Application", "thesis": "what the viewer should do", "visual_motif": "grounded documentary", "target_scenes": 10},
            ]
        all_scenes: list[dict[str, Any]] = []
        chapters_out: list[dict[str, Any]] = []
        prev_tails: list[str] = []
        total = len(chapters_meta)
        for i, ch in enumerate(chapters_meta, start=1):
            if progress_cb:
                pct = 12 + round(70 * (i - 1) / total)
                progress_cb(pct, f"Writing Chapter {i}/{total}: {ch.get('title','')}…")
            scenes = await self.generate_chapter_scenes(topic, ch, outline, i, total, prev_tails)
            start_id = len(all_scenes) + 1
            for s in scenes:
                s["chapter_id"] = i
                nar = (s.get("narration") or "").strip()
                if nar:
                    prev_tails.append(nar)
            all_scenes.extend(scenes)
            chapters_out.append(
                {
                    "id": i,
                    "title": ch.get("title", f"Chapter {i}"),
                    "thesis": ch.get("thesis", ""),
                    "visual_motif": ch.get("visual_motif", ""),
                    "target_scenes": ch.get("target_scenes", len(scenes)),
                    "scene_start_id": start_id,
                    "scene_count": len(scenes),
                }
            )
        return {
            "title": outline.get("title") or topic.title(),
            "description": outline.get("description") or "",
            "hook": outline.get("hook") or "",
            "sources": outline.get("sources") or [],
            "chapters": chapters_out,
            "scenes": all_scenes,
        }

    # ---- 4) Shorts picker --------------------------------------------
    async def pick_shorts(self, scenes: list[dict[str, Any]], count: int = 6) -> list[dict[str, Any]]:
        """Ask Qwen to pick the `count` strongest standalone hooks for 9:16 Shorts."""
        scenes_repr = json.dumps(
            [{"id": s["id"], "narration": s["narration"]} for s in scenes[:60]], indent=1
        )
        user_prompt = f"""Here are the scenes from our long-form video:
{scenes_repr}

Pick exactly {count} standalone hooks that would perform best as 60-second YouTube Shorts/TikTok/Reels.
Each Short must have its own rewording optimized for vertical retention.
Output JSON:
{{"shorts": [
  {{"id": 1, "title": "punchy title", "hook": "spoken opening hook for the short", "caption_text": "on-screen caption text (1-2 punchy lines)", "source_scene_ids": [1, 2]}}
]}}"""
        raw = await self.chat(
            [
                {
                    "role": "system",
                    "content": "You are a short-form video strategist. Pick only genuinely high-retention hooks. JSON only.",
                },
                {"role": "user", "content": user_prompt},
            ],
            temperature=0.5,
        )
        data = _parse_json(raw)
        return data.get("shorts", [])


REFUSAL_HINTS = ("sorry", "cannot fulfill", "can't fulfill", "policy", "harmful", "refuse", "explicit", "i am unable")

def _parse_json(raw: str) -> dict[str, Any]:
    txt = raw.strip()
    if txt.startswith("```"):
        txt = txt.split("\n", 1)[1]
        txt = txt.rsplit("```", 1)[0]
    txt = txt.strip()
    try:
        return json.loads(txt)
    except json.JSONDecodeError:
        start = txt.find("{")
        end = txt.rfind("}")
        if start != -1 and end != -1:
            try:
                return json.loads(txt[start : end + 1])
            except json.JSONDecodeError:
                pass
        lower = raw.lower()
        if any(h in lower for h in REFUSAL_HINTS):
            raise RuntimeError("Your local LLM refused this topic (adult/sensitive content guardrail). Rephrase with a more neutral/wellness angle or choose another topic.")
        raise RuntimeError(f"Local LLM returned invalid JSON for script: {raw[:200]!r}")
