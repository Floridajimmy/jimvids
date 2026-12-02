"""Word-level caption generation via faster-whisper / whisperx with naive fallback."""

from __future__ import annotations

import logging
from pathlib import Path
from typing import Any
from backend.config import load_config
from backend.ffmpeg_utils import get_media_duration

logger = logging.getLogger("jimvids.captions")


class CaptionClient:
    def __init__(self):
        cfg = load_config()
        self.provider = cfg.get("caption_provider", "faster-whisper")

    def transcribe_words(self, audio_path: Path, expected_text: str | None = None) -> list[dict[str, Any]]:
        if self.provider == "mock":
            return self._mock(audio_path, expected_text)
        try:
            return self._faster_whisper(audio_path)
        except Exception as exc:
            logger.warning("faster-whisper unavailable (%s), falling back to uniform words", exc)
            return self._mock(audio_path, expected_text)

    def _faster_whisper(self, audio_path: Path) -> list[dict[str, Any]]:
        from faster_whisper import WhisperModel  # type: ignore

        model = WhisperModel("base", device="cpu", compute_type="int8")
        segments, _ = model.transcribe(str(audio_path), word_timestamps=True)
        words: list[dict[str, Any]] = []
        for seg in segments:
            for w in seg.words or []:
                words.append({"word": w.word.strip(), "start": w.start, "end": w.end})
        return words

    def _mock(self, audio_path: Path, expected_text: str | None) -> list[dict[str, Any]]:
        dur = get_media_duration(audio_path)
        words = (expected_text or "").split()
        if not words:
            return []
        step = max(dur / len(words), 0.25)
        return [{"word": w, "start": i * step, "end": (i + 1) * step} for i, w in enumerate(words)]


def format_srt_time(seconds: float) -> str:
    seconds = max(seconds, 0.0)
    ms = int(round((seconds - int(seconds)) * 1000))
    s = int(seconds) % 60
    m = (int(seconds) // 60) % 60
    h = int(seconds) // 3600
    return f"{h:02d}:{m:02d}:{s:02d},{ms:03d}"


def words_to_srt(words: list[dict[str, Any]], out_path: Path, words_per_line: int = 5) -> Path:
    out_path.parent.mkdir(parents=True, exist_ok=True)
    lines: list[str] = []
    idx = 1
    for i in range(0, len(words), words_per_line):
        chunk = words[i : i + words_per_line]
        start = format_srt_time(chunk[0]["start"])
        end = format_srt_time(chunk[-1]["end"])
        text = " ".join(w["word"] for w in chunk)
        lines.append(f"{idx}\n{start} --> {end}\n{text}\n")
        idx += 1
    out_path.write_text("\n".join(lines), encoding="utf-8")
    return out_path


def format_ass_time(seconds: float) -> str:
    seconds = max(seconds, 0.0)
    cs = int(round((seconds - int(seconds)) * 100))
    s = int(seconds) % 60
    m = (int(seconds) // 60) % 60
    h = int(seconds) // 3600
    return f"{h}:{m:02d}:{s:02d}.{cs:02d}"


def words_to_ass(words: list[dict[str, Any]], out_path: Path, words_per_line: int = 5) -> Path:
    cfg = load_config()
    style = cfg.get("caption_style", {})
    head = f"""[Script Info]
ScriptType: v4.00+
PlayResX: 1920
PlayResY: 1080
ScaledBorderAndShadow: yes

[V4+ Styles]
Format: Name, Fontname, Fontsize, PrimaryColour, SecondaryColour, OutlineColour, BackColour, Bold, Italic, Underline, StrikeOut, ScaleX, ScaleY, Spacing, Angle, BorderStyle, Outline, Shadow, Alignment, MarginL, MarginR, MarginV, Encoding
Style: Default,Arial,{style.get('fontsize', 36)},{style.get('fontcolor', '&H00FFFFFF')},&H000000FF,{style.get('outlinecolor', '&H00101010')},&H80000000,1,0,0,0,100,100,0,0,1,{style.get('outline', 3)},1,{style.get('alignment', 2)},20,20,{style.get('marginv', 70)},1

[Events]
Format: Layer, Start, End, Style, Name, MarginL, MarginR, MarginV, Effect, Text
"""
    events: list[str] = []
    for i in range(0, len(words), words_per_line):
        chunk = words[i : i + words_per_line]
        st = format_ass_time(chunk[0]["start"])
        et = format_ass_time(chunk[-1]["end"])
        text = " ".join(w["word"] for w in chunk)
        events.append(f"Dialogue: 0,{st},{et},Default,,0,0,0,,{text}")
    out_path.parent.mkdir(parents=True, exist_ok=True)
    out_path.write_text(head + "\n".join(events) + "\n", encoding="utf-8")
    return out_path
