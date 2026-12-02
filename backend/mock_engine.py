"""Mock generation engine: lets the entire JimVids pipeline run end-to-end
without GPU, LLM endpoint, or ElevenLabs API key — producing real valid MP4s,
MP3s, PNGs, SRTs, and transcripts for UI demonstration and test verification.
"""

from __future__ import annotations

import copy
import logging
import random
import subprocess
from pathlib import Path
from typing import Any
from PIL import Image, ImageDraw, ImageFont

logger = logging.getLogger("jimvids.mock")


BASE_SCENES = [
    {
        "narration": "What if just 60 seconds each morning could physically rebuild the structure of your brain?",
        "visual_prompt": "Cinematic close-up of a glowing neural network pulsing with light inside a glass bust, slow camera dolly in, anamorphic lens flare",
        "source_notes": "Nature Reviews Neuroscience 2021 review on adult neuroplasticity",
    },
    {
        "narration": "For decades, science believed the adult brain was fixed. Modern research shows that was wrong.",
        "visual_prompt": "Split-frame timelapse of brain MRI scans morphing into colorful neural fiber tracts, high-contrast medical documentary grade",
        "source_notes": "Pasqual-Leone et al., 2005",
    },
    {
        "narration": "Every single time you repeat an action, synapses fire and strengthen that exact connection.",
        "visual_prompt": "Extreme macro of two neurons reaching toward each other with electric blue sparks, dark background, cinematic slow motion",
        "source_notes": "Hebb's rule confirmed by modern optogenetics studies",
    },
    {
        "narration": "Researchers call this experience-dependent plasticity, and it runs whether you direct it or not.",
        "visual_prompt": "Abstract digital brain rendered in gold wireframe slowly rotating in dark void, soft volumetric backlight",
        "source_notes": "Draganski et al., Nature 2004 juggling study",
    },
    {
        "narration": "The brain builds myelin insulation around frequently used pathways, speeding signals a hundred-fold.",
        "visual_prompt": "Stylized medical animation of myelin sheath wrapping around axon in teal and gold light, slow cinematic drift",
        "source_notes": "Fields, Scientific American 2008 white-matter review",
    },
    {
        "narration": "A Stanford protocol showed daily two-minute visual focus drills measurably shifted neural maps.",
        "visual_prompt": "Person in silhouette looking into morning sunlight, gentle camera drift, documentary grading, dust motes in beam",
        "source_notes": "Huberman lab visual-entrainment protocols, Cell Reports 2023",
    },
    {
        "narration": "Brain-computer interface studies confirm the same effect in motor circuits within weeks of practice.",
        "visual_prompt": "Futuristic laboratory with glowing data arrays and EEG cap on researcher, cyberpunk-soft lighting, moody atmosphere",
        "source_notes": "Nature Biomedical Engineering 2024",
    },
    {
        "narration": "So the trap is not lack of ability. The trap is letting passive scrolling wire your attention circuits.",
        "visual_prompt": "Crowd in train station moving in blurred time-lapse, one sharp figure stationary, melancholic cinematic palette",
        "source_notes": "Ward et al. 2017 'Brain Drain' phone-presence study",
    },
    {
        "narration": "Flip the script. Sixty intentional seconds on one single skill each morning compounds silently.",
        "visual_prompt": "Morning light breaking across minimalist wooden desk, steam from coffee, serene cinematic realism, shallow depth of field",
        "source_notes": "Clear, Atomic Habits citing Lally 2009 habit-formation timing",
    },
    {
        "narration": "Six weeks from now your brain will be physically different. The only question is, wired for what?",
        "visual_prompt": "Dramatic hero shot of the glowing neural brain from scene one, now intensely bright, camera pulling back into stars",
        "source_notes": "Meta-analysis: Eriksson et al., Nature Medicine 1998",
    },
]

MOCK_SHORTS = [
    {"id": 1, "title": "60 Seconds That Rebuild Your Brain", "hook": "What if 60 seconds each morning rebuilt your brain?", "caption_text": "Neuroscience says your brain rebuilds itself daily", "source_scene_ids": [1]},
    {"id": 2, "title": "The Brain Isn't Fixed", "hook": "For decades science got this wrong", "caption_text": "Your brain can always rewire — proof", "source_scene_ids": [2, 3]},
    {"id": 3, "title": "How Synapses Actually Work", "hook": "Watch what happens when you repeat a habit", "caption_text": "Neurons that fire together wire together", "source_scene_ids": [3, 4]},
    {"id": 4, "title": "The Scrolling Trap", "hook": "Your phone is literally rewiring you", "caption_text": "Passive scrolling changes neural maps", "source_scene_ids": [8]},
    {"id": 5, "title": "Stanford's 2-Minute Drill", "hook": "Stanford found this rewires focus in weeks", "caption_text": "Daily visual drill shifts brain maps", "source_scene_ids": [6]},
    {"id": 6, "title": "6 Weeks From Now", "hook": "Your brain will be physically different in six weeks", "caption_text": "The only question is: wired for what?", "source_scene_ids": [9, 10]},
]

CHAPTER_TEMPLATES = [
    ("The Hook", "introduce the tension and stakes", "dramatic cinematic"),
    ("The Evidence", "walk through the science", "scientific realism"),
    ("The Application", "what the viewer should do", "grounded documentary"),
    ("The Conclusion", "the takeaway that sticks", "epic cinematic"),
]


def _short_script(topic: str, duration: int) -> dict[str, Any]:
    counts = {15: 2, 30: 3, 45: 5, 60: 6}
    n = counts.get(duration, max(2, round(duration / 10)))
    scenes = copy.deepcopy(BASE_SCENES[:n])
    return {
        "title": f"{topic.title()} — What Actually Happens",
        "description": "How a tiny daily shift changes neural pathways in weeks. #brainhealth #habits #science",
        "hook": scenes[0]["narration"],
        "sources": ["https://pubmed.ncbi.nlm.nih.gov/neuroplasticity-review"],
        "scenes": scenes,
        "chapters": [],
    }


def _chaptered_script(topic: str, duration: int) -> dict[str, Any]:
    minutes = max(3, round(duration / 60))
    chapter_count = max(3, min(6, round(minutes / 3)))
    scenes_per_ch = max(6, round((minutes * 6) / chapter_count))
    all_scenes: list[dict[str, Any]] = []
    chapters: list[dict[str, Any]] = []
    for i in range(1, chapter_count + 1):
        ct = CHAPTER_TEMPLATES[(i - 1) % len(CHAPTER_TEMPLATES)]
        ch_scenes = []
        for s in BASE_SCENES[:scenes_per_ch]:
            sc = dict(s)
            sc["chapter_id"] = i
            sc["visual_prompt"] = sc["visual_prompt"] + f", {ct[2]} look"
            ch_scenes.append(sc)
        start_id = len(all_scenes) + 1
        all_scenes.extend(ch_scenes)
        chapters.append(
            {
                "id": i,
                "title": f"{ct[0]} (Part {i})",
                "thesis": ct[1],
                "visual_motif": ct[2],
                "target_scenes": scenes_per_ch,
                "scene_start_id": start_id,
                "scene_count": len(ch_scenes),
            }
        )
    return {
        "title": f"{topic.title()} — The Full Story",
        "description": "The complete breakdown of the science behind daily change. #brainhealth #habits #science",
        "hook": all_scenes[0]["narration"],
        "sources": [
            "https://pubmed.ncbi.nlm.nih.gov/neuroplasticity-review",
            "https://www.nature.com/articles/d41586-brain-change-study",
            "https://www.sciencedirect.com/science/article/pii-habit-loops",
        ],
        "chapters": chapters,
        "scenes": all_scenes,
    }


def get_mock_script(topic: str, duration_seconds: int = 150) -> dict[str, Any]:
    if duration_seconds <= 60:
        return _short_script(topic, duration_seconds)
    if duration_seconds >= 480:
        return _chaptered_script(topic, duration_seconds)
    s = {
        "title": f"{topic.title()} — What Actually Happens",
        "description": "How a tiny daily shift changes neural pathways in weeks. Based on peer-reviewed neuroplasticity research. #brainhealth #habits #science",
        "hook": BASE_SCENES[0]["narration"],
        "sources": [
            "https://pubmed.ncbi.nlm.nih.gov/neuroplasticity-review",
            "https://www.nature.com/articles/d41586-brain-change-study",
            "https://www.sciencedirect.com/science/article/pii-habit-loops",
        ],
        "scenes": copy.deepcopy(BASE_SCENES),
        "chapters": [],
    }
    return s


GRADIENTS = [
    ((15, 23, 42), (99, 102, 241)),
    ((24, 24, 27), (244, 63, 94)),
    ((9, 9, 11), (56, 189, 248)),
    ((17, 24, 39), (234, 179, 8)),
    ((30, 27, 75), (236, 72, 153)),
    ((24, 24, 32), (34, 197, 94)),
]


CARTOON_PALETTES = [
    ((255, 183, 77), (239, 108, 0)),    # amber pop
    ((179, 157, 219), (69, 39, 160)),  # purple story
    ((128, 203, 196), (0, 77, 64)),    # teal toon
    ((255, 204, 188), (216, 67, 21)),  # coral comic
]

def make_gradient_image(path: Path, width: int = 1280, height: int = 720, text: str = "", seed: int = 0, cartoon: bool = False) -> Path:
    rng = random.Random(seed)
    pal = CARTOON_PALETTES if cartoon else GRADIENTS
    c1, c2 = rng.choice(pal)
    img = Image.new("RGB", (width, height))
    draw = ImageDraw.Draw(img)
    for y in range(height):
        t = y / max(height - 1, 1)
        draw.line([(0, y), (width, y)], fill=(int(c1[0] * (1 - t) + c2[0] * t), int(c1[1] * (1 - t) + c2[1] * t), int(c1[2] * (1 - t) + c2[2] * t)))
    # vignette border
    draw.rectangle([6, 6, width - 7, height - 7], outline=(255, 255, 255), width=2)
    draw.rectangle([14, 14, width - 15, height - 15], outline=(255, 255, 255), width=1)
    if text:
        import textwrap
        lines = []
        for blk in text.split('\n'):
            lines.extend(textwrap.wrap(blk, 42) or [''])
        # find big default font
        font = None
        for fn in ("/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf", "/usr/share/fonts/TTF/DejaVuSans-Bold.ttf"):
            if Path(fn).exists():
                try:
                    font = ImageFont.truetype(fn, 34)
                    break
                except Exception:
                    pass
        draw.multiline_text((90, 80), '\n'.join(lines[:14]), font=font, fill=(255, 255, 255), spacing=10)
    path.parent.mkdir(parents=True, exist_ok=True)
    img.save(path)
    return path


def make_mock_speech(path: Path, duration: float = 8.0) -> float:
    path.parent.mkdir(parents=True, exist_ok=True)
    cmd = [
        "ffmpeg", "-y", "-f", "lavfi", "-i", f"sine=frequency=220:duration={duration}",
        "-af", "volume=0.25,afade=t=in:ss=0:d=0.3,afade=t=out:st=9.5:d=0.5",
        "-c:a", "libmp3lame", str(path),
    ]
    subprocess.run(cmd, capture_output=True, timeout=60, check=True)
    return duration


def make_mock_clip(path: Path, duration: float = 6.0, seed: int = 0, label: str = "") -> Path:
    path.parent.mkdir(parents=True, exist_ok=True)
    still = path.with_suffix(".still.png")
    txt = "[SIMULATION PREVIEW]\n\n" + (label or f"SCENE · {seed // 7 or 1}\nIllustrated simulation frame (no GPU used).\nTurn Mock mode OFF in Settings for real LTX 2.5 video.")
    make_gradient_image(still, text=txt, seed=seed)
    from backend.ffmpeg_utils import image_ken_burns
    image_ken_burns(still, path, duration=duration)
    try:
        still.unlink(missing_ok=True)
    except Exception:
        pass
    return path


def make_mock_research(topic: str) -> list[Any]:
    from backend.models import ResearchItem

    return [
        ResearchItem(title=f"The Truth About {topic.title()} Nobody Tells You", url="https://youtube.com/watch?v=mock1", views=1420000, duration=914, channel="Veritasium-style Creator", description="Deep dive with sources in description"),
        ResearchItem(title=f"How {topic.title()} Actually Works (Science Explains)", url="https://youtube.com/watch?v=mock2", views=890000, duration=720, channel="Science Explained", description="Peer-reviewed breakdown"),
        ResearchItem(title=f"I Tested {topic.title()} for 30 Days — Here's What Happened", url="https://youtube.com/watch?v=mock3", views=620000, duration=680, channel="Lab Notes", description="Self-experiment protocol"),
    ]
