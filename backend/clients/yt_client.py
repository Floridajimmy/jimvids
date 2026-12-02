"""yt-dlp wrapper to scout top reference videos in a niche."""

from __future__ import annotations

import json
import logging
import subprocess
from typing import Any
from backend.config import load_config
from backend.models import ResearchItem

logger = logging.getLogger("jimvids.yt")


class YTResearchClient:
    def __init__(self):
        cfg = load_config()
        self.enabled = cfg.get("ytdlp_enabled", True)
        self.max_videos = cfg.get("research_max_videos", 8)

    def scout(self, query: str) -> list[ResearchItem]:
        if not self.enabled:
            return []
        try:
            cmd = [
                "yt-dlp",
                f"ytsearch{self.max_videos}:{query}",
                "--flat-playlist",
                "--dump-single-json",
                "--no-check-certificates",
                "--socket-timeout",
                "15",
            ]
            res = subprocess.run(cmd, capture_output=True, text=True, timeout=90)
            if res.returncode != 0:
                logger.warning("yt-dlp failed (rc=%s): %s", res.returncode, res.stderr[:300])
                return []
            data = json.loads(res.stdout)
            items: list[ResearchItem] = []
            for e in data.get("entries") or []:
                if not e:
                    continue
                url = e.get("url") or (f"https://www.youtube.com/watch?v={e['id']}" if e.get("id") else None)
                if not url:
                    continue
                items.append(
                    ResearchItem(
                        title=e.get("title", ""),
                        url=url,
                        views=e.get("view_count"),
                        duration=e.get("duration"),
                        channel=e.get("uploader") or e.get("channel"),
                        description=(e.get("description") or "")[:200],
                    )
                )
            items.sort(key=lambda x: x.views or 0, reverse=True)
            return items
        except Exception as exc:
            logger.warning("yt research scout failed: %s", exc)
            return []
