"""SQLite persistence for jobs, presets, characters, and logs.
Every pipeline stage snapshot is persisted so jobs can resume cleanly
after crashes, restarts, or out-of-memory events.
"""
from __future__ import annotations

import json
import sqlite3
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

from backend.config import BASE_DIR, JOBS_DIR
from backend.models import CharacterProfile, Job, StylePreset

DB_PATH = BASE_DIR / "jimvids.db"


def _conn() -> sqlite3.Connection:
    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA journal_mode=WAL")
    return conn


def _now() -> str:
    return datetime.now(UTC).isoformat()


def _presets_dir() -> Path:
    """Directory holding preset JSON files on disk.

    Honors cfg["presets_dir"] (falling back to the shipped assets folder) so
    callers — and tests — can redirect preset writes instead of mutating the
    repository's own files.
    """
    raw = None
    try:
        from backend import config as _config

        raw = _config.load_config().get("presets_dir")
    except Exception:
        raw = None
    d = Path(raw) if raw else (BASE_DIR / "assets" / "presets")
    d.mkdir(parents=True, exist_ok=True)
    return d


def init_db() -> None:
    with _conn() as conn:
        conn.executescript(
            """
            CREATE TABLE IF NOT EXISTS jobs (
                id TEXT PRIMARY KEY,
                topic TEXT,
                status TEXT,
                current_stage TEXT,
                progress REAL,
                data TEXT,
                created_at TEXT,
                updated_at TEXT
            );
            CREATE TABLE IF NOT EXISTS job_snapshots (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                job_id TEXT,
                stage TEXT,
                progress REAL,
                data TEXT,
                created_at TEXT
            );
            CREATE TABLE IF NOT EXISTS presets (
                id TEXT PRIMARY KEY,
                name TEXT,
                data TEXT,
                updated_at TEXT
            );
            CREATE TABLE IF NOT EXISTS characters (
                id TEXT PRIMARY KEY,
                name TEXT,
                data TEXT,
                updated_at TEXT
            );
            CREATE TABLE IF NOT EXISTS logs (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                job_id TEXT,
                level TEXT,
                stage TEXT,
                message TEXT,
                created_at TEXT
            );
            CREATE INDEX IF NOT EXISTS idx_logs_job ON logs(job_id, id DESC);
            CREATE INDEX IF NOT EXISTS idx_snap_job ON job_snapshots(job_id, id DESC);
            """
        )
    _seed_default_presets()
    _seed_default_characters()
    from backend import auth as _auth

    _auth.init_auth_tables()


def _seed_default_presets() -> None:
    defaults = [
        StylePreset(
            id="cinematic",
            name="Cinematic Documentary",
            description="Dramatic 35mm film look, moody lighting, shallow depth of field",
            character_prompt="young passionate educator, natural expressive face, casual modern attire",
            visual_style_suffix="cinematic still, 35mm film grain, anamorphic lens flare, moody volumetric lighting, detailed textures, high production value",
            motion_prompt="subtle slow camera push-in, natural movement",
            ltx_steps=8,
            ltx_cfg=1.0,
        ),
        StylePreset(
            id="neon-noir",
            name="Neon Noir",
            description="Dark cyberpunk vibe, neon edge lights, high contrast",
            character_prompt="edgy tech narrator, reflective cyber jacket, neon rim lighting",
            visual_style_suffix="cyberpunk aesthetic, neon rim light, magenta and teal palette, rainy reflections, high contrast",
            motion_prompt="dynamic slow pan, cinematic smoke",
            ltx_steps=8,
            ltx_cfg=1.0,
        ),
        StylePreset(
            id="clean-doc",
            name="Clean Documentary",
            description="Bright, honest, natural lighting, trustworthy feel",
            character_prompt="approachable subject matter expert, friendly confident demeanor",
            visual_style_suffix="bright natural documentary footage, soft diffused sunlight, clean composition, neutral color grade",
            motion_prompt="gentle handheld camera drift",
            ltx_steps=8,
            ltx_cfg=1.0,
        ),
        StylePreset(
            id="vintage-story",
            name="Vintage Storybook",
            description="Warm sepia nostalgia, textured painterly realism",
            character_prompt="storyteller figure, timeless wardrobe, expressive eyes",
            visual_style_suffix="warm vintage film look, sepia amber tones, soft edges, painterly realism, nostalgic atmosphere",
            motion_prompt="slow dreamy floating camera",
            ltx_steps=8,
            ltx_cfg=1.0,
        ),
        StylePreset(
            id="cartoon-fun",
            name="Cartoon & Animation",
            description="Bold 2D animated look — great for character series and explainer cartoons",
            character_prompt="expressive cartoon character, clean linework, vibrant flat colors",
            visual_style_suffix="2D animated film style, expressive character animation, bold outlines, vibrant saturated colors, appealing hand-drawn feel, Disney/Pixar influenced",
            motion_prompt="lively character movement, bouncy camera",
            ltx_steps=8,
            ltx_cfg=1.0,
        ),
        StylePreset(
            id="concert-live",
            name="Concert & Live Stage",
            description="Stadium lights, crowd energy, dynamic stage cameras — music-video grade",
            character_prompt="confident performer on stage, spotlight, sweat and emotion",
            visual_style_suffix="live concert footage, dynamic stage lighting, laser beams, haze and volumetric smoke, packed crowd silhouettes, lens flare, wide cinematic concert shots",
            motion_prompt="drone push-in from the sky toward the stage, rapid stage cuts, crowd pans",
            ltx_steps=8,
            ltx_cfg=1.0,
        ),
    ]
    with _conn() as conn:
        for p in defaults:
            conn.execute(
                """
                INSERT OR IGNORE INTO presets (id, name, data, updated_at) VALUES (?, ?, ?, ?)
                """,
                (p.id, p.name, p.model_dump_json(), _now()),
            )
            pdir = _presets_dir()
            f = pdir / f"{p.id}.json"
            if not f.exists():
                f.write_text(p.model_dump_json(), encoding="utf-8")


def _seed_default_characters() -> None:
    defaults = [
        CharacterProfile(
            id="rusty-the-dog",
            name="Rusty the Beagle",
            lora_filename="rusty_the_dog.safetensors",
            trigger_word="rusty_the_dog",
            anchor_image_url=None,
            style="cartoon",
            negative_prompt="blurry, deformed, realistic dog photo, photo-realism",
            notes="Star of the cross-country dog cartoon series. Train with Kohya (15-30 character-sheet images) into models/loras/",
        ),
        CharacterProfile(
            id="jimmy-host",
            name="Jimmy (host)",
            lora_filename="jimmy_host.safetensors",
            trigger_word="jimmy_host",
            anchor_image_url="/landing/assets/logo_jimmy.png",
            style="realistic",
            negative_prompt="cartoon, anime, bad hands, deformed face",
            notes="Real-photo host LoRA for talking-head / music-video performer scenes",
        ),
    ]
    with _conn() as conn:
        for c in defaults:
            conn.execute(
                """
                INSERT OR IGNORE INTO characters (id, name, data, updated_at) VALUES (?, ?, ?, ?)
                """,
                (c.id, c.name, c.model_dump_json(), _now()),
            )
            cdir = BASE_DIR / "assets" / "characters"
            cdir.mkdir(parents=True, exist_ok=True)
            f = cdir / f"{c.id}.json"
            if not f.exists():
                f.write_text(c.model_dump_json(), encoding="utf-8")


def save_job(job: Job) -> None:
    job.updated_at = _now()
    raw = job.model_dump_json()
    with _conn() as conn:
        conn.execute(
            """
            INSERT INTO jobs (id, topic, status, current_stage, progress, data, created_at, updated_at)
            VALUES (?, ?, ?, ?, ?, ?, ?, ?)
            ON CONFLICT(id) DO UPDATE SET
                topic=excluded.topic,
                status=excluded.status,
                current_stage=excluded.current_stage,
                progress=excluded.progress,
                data=excluded.data,
                updated_at=excluded.updated_at
            """,
            (job.id, job.topic, job.status, job.current_stage, job.progress, raw, job.created_at, job.updated_at),
        )
        conn.execute(
            "INSERT INTO job_snapshots (job_id, stage, progress, data, created_at) VALUES (?, ?, ?, ?, ?)",
            (job.id, job.current_stage, job.progress, raw, job.updated_at),
        )
    out = JOBS_DIR / job.id / "state.json"
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(raw, encoding="utf-8")


def load_job(job_id: str) -> Job | None:
    with _conn() as conn:
        row = conn.execute("SELECT data FROM jobs WHERE id=?", (job_id,)).fetchone()
    if row:
        return Job.model_validate_json(row["data"])
    disk = JOBS_DIR / job_id / "state.json"
    if disk.exists():
        return Job.model_validate_json(disk.read_text(encoding="utf-8"))
    return None


def list_jobs(limit: int = 50) -> list[Job]:
    with _conn() as conn:
        rows = conn.execute(
            "SELECT data FROM jobs ORDER BY updated_at DESC LIMIT ?", (limit,)
        ).fetchall()
    return [Job.model_validate_json(r["data"]) for r in rows]


def delete_job(job_id: str) -> None:
    with _conn() as conn:
        conn.execute("DELETE FROM jobs WHERE id=?", (job_id,))
        conn.execute("DELETE FROM job_snapshots WHERE job_id=?", (job_id,))
        conn.execute("DELETE FROM logs WHERE job_id=?", (job_id,))


def log(job_id: str, message: str, stage: str = "general", level: str = "INFO") -> None:
    try:
        with _conn() as conn:
            conn.execute(
                "INSERT INTO logs (job_id, level, stage, message, created_at) VALUES (?, ?, ?, ?, ?)",
                (job_id, level, stage, message, _now()),
            )
    except Exception:
        pass


def get_logs(job_id: str, limit: int = 200) -> list[dict[str, Any]]:
    with _conn() as conn:
        rows = conn.execute(
            "SELECT id, level, stage, message, created_at FROM logs WHERE job_id=? ORDER BY id ASC LIMIT ?",
            (job_id, limit),
        ).fetchall()
    return [dict(r) for r in rows]


def save_preset(preset: StylePreset) -> None:
    raw = preset.model_dump_json()
    with _conn() as conn:
        conn.execute(
            """
            INSERT INTO presets (id, name, data, updated_at) VALUES (?, ?, ?, ?)
            ON CONFLICT(id) DO UPDATE SET name=excluded.name, data=excluded.data, updated_at=excluded.updated_at
            """,
            (preset.id, preset.name, raw, _now()),
        )
    pdir = _presets_dir()
    (pdir / f"{preset.id}.json").write_text(raw, encoding="utf-8")


def load_preset(preset_id: str) -> StylePreset | None:
    with _conn() as conn:
        row = conn.execute("SELECT data FROM presets WHERE id=?", (preset_id,)).fetchone()
    if row:
        return StylePreset.model_validate_json(row["data"])
    disk = _presets_dir() / f"{preset_id}.json"
    if disk.exists():
        return StylePreset.model_validate_json(disk.read_text(encoding="utf-8"))
    return None


def list_presets() -> list[StylePreset]:
    by_id: dict[str, StylePreset] = {}
    disk_dir = _presets_dir()
    if disk_dir.exists():
        for f in disk_dir.glob("*.json"):
            try:
                p = StylePreset.model_validate_json(f.read_text(encoding="utf-8"))
                by_id[p.id] = p
            except Exception:
                pass
    with _conn() as conn:
        rows = conn.execute("SELECT data FROM presets ORDER BY name ASC").fetchall()
    for r in rows:
        p = StylePreset.model_validate_json(r["data"])
        by_id[p.id] = p
    return sorted(by_id.values(), key=lambda p: p.name.lower())


def delete_preset(preset_id: str) -> None:
    with _conn() as conn:
        conn.execute("DELETE FROM presets WHERE id=?", (preset_id,))
    disk = _presets_dir() / f"{preset_id}.json"
    disk.unlink(missing_ok=True)


def save_character(c: CharacterProfile) -> CharacterProfile:
    raw = c.model_dump_json()
    with _conn() as conn:
        conn.execute(
            """
            INSERT INTO characters (id, name, data, updated_at) VALUES (?, ?, ?, ?)
            ON CONFLICT(id) DO UPDATE SET name=excluded.name, data=excluded.data, updated_at=excluded.updated_at
            """,
            (c.id, c.name, raw, _now()),
        )
    cdir = BASE_DIR / "assets" / "characters"
    cdir.mkdir(parents=True, exist_ok=True)
    (cdir / f"{c.id}.json").write_text(raw, encoding="utf-8")
    return c


def load_character(cid: str) -> CharacterProfile | None:
    with _conn() as conn:
        row = conn.execute("SELECT data FROM characters WHERE id=?", (cid,)).fetchone()
    if row:
        return CharacterProfile.model_validate_json(row["data"])
    disk = BASE_DIR / "assets" / "characters" / f"{cid}.json"
    if disk.exists():
        return CharacterProfile.model_validate_json(disk.read_text(encoding="utf-8"))
    return None


def list_characters() -> list[CharacterProfile]:
    by_id: dict[str, CharacterProfile] = {}
    cdir = BASE_DIR / "assets" / "characters"
    if cdir.exists():
        for f in cdir.glob("*.json"):
            try:
                c = CharacterProfile.model_validate_json(f.read_text(encoding="utf-8"))
                by_id[c.id] = c
            except Exception:
                pass
    with _conn() as conn:
        rows = conn.execute("SELECT data FROM characters ORDER BY name ASC").fetchall()
    for r in rows:
        c = CharacterProfile.model_validate_json(r["data"])
        by_id[c.id] = c
    return sorted(by_id.values(), key=lambda c: c.name.lower())


def delete_character(cid: str) -> bool:
    with _conn() as conn:
        cur = conn.execute("DELETE FROM characters WHERE id=?", (cid,))
        ok = (cur.rowcount or 0) > 0
    disk = BASE_DIR / "assets" / "characters" / f"{cid}.json"
    if disk.exists():
        disk.unlink(missing_ok=True)
        ok = True
    return ok
    disk = BASE_DIR / "assets" / "characters" / f"{cid}.json"
    disk.unlink(missing_ok=True)

get_character = load_character  # alias
