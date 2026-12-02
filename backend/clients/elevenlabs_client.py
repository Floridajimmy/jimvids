"""ElevenLabs text-to-speech client with per-scene narration generation and word timestamps."""
from __future__ import annotations

import base64
import json
import logging
from pathlib import Path
from typing import Any

import httpx

from backend.config import load_config
from backend.ffmpeg_utils import get_media_duration

logger = logging.getLogger("jimvids.elevenlabs")

API_BASE = "https://api.elevenlabs.io/v1"

FALLBACK_VOICES: list[dict[str, Any]] = [
    {"voice_id": "21m00Tcm4TlvDq8ikWAM", "name": "Rachel", "category": "premade"},
    {"voice_id": "AZnzlk1XvdvUeBnXmlld", "name": "Domi", "category": "premade"},
    {"voice_id": "EXAVITQu4vr4xnSDxMaL", "name": "Bella", "category": "premade"},
    {"voice_id": "ErXwobaYiN019PkySvjV", "name": "Antoni", "category": "premade"},
    {"voice_id": "MF3mGyEYCl7XYWbNQTrX", "name": "Elli", "category": "premade"},
    {"voice_id": "TxGEqnHWrfWFTfGW9XjX", "name": "Josh", "category": "premade"},
    {"voice_id": "VR6AewLTigWG4xSOukaG", "name": "Arnold", "category": "premade"},
    {"voice_id": "pNInz6obpgDQGcFmaJgB", "name": "Adam", "category": "premade"},
    {"voice_id": "yoZ06aMxZJJ28mfd3POQ", "name": "Sam", "category": "premade"},
]


class ElevenLabsClient:
    def __init__(self):
        cfg = load_config()
        self.api_key = cfg["elevenlabs_api_key"]
        self.default_voice_id = cfg["elevenlabs_voice_id"]
        self.model_id = cfg["elevenlabs_model_id"]

    def _headers(self) -> dict[str, str]:
        return {"xi-api-key": self.api_key}

    async def is_valid(self) -> tuple[bool, str]:
        if not self.api_key:
            return False, "ElevenLabs API key is not set"
        try:
            async with httpx.AsyncClient(timeout=15) as c:
                r = await c.get(f"{API_BASE}/user", headers=self._headers())
                if r.is_success:
                    data = r.json()
                    sub = data.get("subscription", {})
                    left = sub.get("character_count", 0)
                    limit = sub.get("character_limit", 0)
                    return True, f"ElevenLabs OK ({left}/{limit} chars used)"
                return False, f"ElevenLabs HTTP {r.status_code}: {r.text[:200]}"
        except Exception as exc:
            return False, str(exc)

    async def list_voices(self) -> list[dict[str, Any]]:
        if not self.api_key:
            return FALLBACK_VOICES
        try:
            async with httpx.AsyncClient(timeout=15) as c:
                r = await c.get(f"{API_BASE}/voices", headers=self._headers())
                r.raise_for_status()
                return [
                    {
                        "voice_id": v["voice_id"],
                        "name": v["name"],
                        "category": v.get("category"),
                        "preview_url": v.get("preview_url"),
                    }
                    for v in r.json().get("voices", [])
                ]
        except Exception as exc:
            logger.warning("Failed to list ElevenLabs voices: %s", exc)
            return FALLBACK_VOICES

    async def text_to_speech(
        self,
        text: str,
        out_path: Path,
        voice_id: str | None = None,
        voice_settings: dict | None = None,
    ) -> float:
        """Generate narration audio and return its duration in seconds."""
        vid = voice_id or self.default_voice_id
        url = f"{API_BASE}/text-to-speech/{vid}"
        payload: dict[str, Any] = {
            "text": text,
            "model_id": self.model_id,
            "voice_settings": voice_settings
            or {"stability": 0.5, "similarity_boost": 0.75, "style": 0.15, "use_speaker_boost": True},
        }
        async with httpx.AsyncClient(timeout=90) as c:
            r = await c.post(
                url,
                json=payload,
                headers={**self._headers(), "Accept": "audio/mpeg"},
            )
            r.raise_for_status()
            out_path.parent.mkdir(parents=True, exist_ok=True)
            out_path.write_bytes(r.content)
        dur = get_media_duration(out_path)
        logger.info("ElevenLabs generated %s (%.1fs) for '%s'", out_path.name, dur, text[:30])
        return dur

    async def text_to_speech_with_timestamps(
        self,
        text: str,
        out_path: Path,
        voice_id: str | None = None,
    ) -> tuple[float, list[dict[str, Any]]]:
        """Generate audio AND word-level timestamps in one call."""
        vid = voice_id or self.default_voice_id
        url = f"{API_BASE}/text-to-speech/{vid}/with-timestamps"
        payload = {
            "text": text,
            "model_id": self.model_id,
            "voice_settings": {"stability": 0.5, "similarity_boost": 0.75, "use_speaker_boost": True},
        }
        async with httpx.AsyncClient(timeout=90) as c:
            r = await c.post(
                url,
                json=payload,
                headers={**self._headers(), "Content-Type": "application/json"},
            )
            r.raise_for_status()
            data = r.json()
        audio_b64 = data.get("audio_base64", "")
        out_path.parent.mkdir(parents=True, exist_ok=True)
        out_path.write_bytes(base64.b64decode(audio_b64))
        alignment = data.get("alignment", {})
        chars = alignment.get("characters", [])
        char_starts = alignment.get("character_start_times_seconds", [])
        char_ends = alignment.get("character_end_times_seconds", [])
        words = _chars_to_words(chars, char_starts, char_ends)
        dur = get_media_duration(out_path)
        return dur, words


def _chars_to_words(chars: list[str], starts: list[float], ends: list[float]) -> list[dict[str, Any]]:
    words = []
    buf = []
    w_start = None
    w_end = None
    for ch, s, e in zip(chars, starts, ends):
        if ch.isspace():
            if buf and w_start is not None:
                words.append({"word": "".join(buf), "start": w_start, "end": w_end or s})
                buf, w_start, w_end = [], None, None
            continue
        if w_start is None:
            w_start = s
        buf.append(ch)
        w_end = e
    if buf and w_start is not None:
        words.append({"word": "".join(buf), "start": w_start, "end": w_end or starts[-1]})
    return words
