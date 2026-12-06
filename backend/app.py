"""JimVids FastAPI application — local faceless-video factory dashboard."""
from __future__ import annotations

import asyncio
import json
import logging
from contextlib import asynccontextmanager
from pathlib import Path
from typing import Any

from fastapi import FastAPI, HTTPException, UploadFile, File, WebSocket, WebSocketDisconnect, Request, Response, Form, Depends
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse, JSONResponse, RedirectResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel

from backend import database as db
from backend.config import ASSETS_DIR, BASE_DIR, JOBS_DIR, load_config, save_config
from backend.gpu_manager import clear_all_memory, get_gpu_status
from backend.models import (
    BatchScenesRequest,
    Chapter,
    CharacterProfile,
    CharacterProfileCreate,
    ConcertRequest,
    Job,
    JobCreate,
    Scene,
    SceneTarget,
    StylePreset,
)
from backend.orchestrator import orchestrator
from backend.preflight import run_preflight
from backend import auth

logging.basicConfig(level=logging.INFO, format="%(asctime)s [%(levelname)s] %(name)s: %(message)s")
logger = logging.getLogger("jimvids")


@asynccontextmanager
async def lifespan(application: FastAPI):
    db.init_db()
    JOBS_DIR.mkdir(parents=True, exist_ok=True)
    ASSETS_DIR.mkdir(parents=True, exist_ok=True)
    (ASSETS_DIR / "music").mkdir(exist_ok=True)
    (ASSETS_DIR / "presets").mkdir(exist_ok=True)
    (ASSETS_DIR / "characters").mkdir(exist_ok=True)
    orchestrator.recover_interrupted()
    try:
        user, raw_pwd, created = auth.ensure_default_user()
        if created:
            logger.warning("=" * 60)
            logger.warning("JIMVIDS PRIVATE LOGIN CREDENTIALS:")
            logger.warning("  Username: %s", user.username)
            logger.warning("  Password: %s", raw_pwd)
            logger.warning("  (saved to %s)", auth.CREDENTIALS_FILE)
            logger.warning("=" * 60)
        else:
            logger.info("Auth ready — login username '%s'", user.username)
    except Exception as exc:
        logger.warning("Auth init failed: %s", exc)
    logger.info("JimVids ready — config: %s", {k: v for k, v in load_config().items() if "key" not in k.lower()})
    try:
        orchestrator.bind_loop(asyncio.get_running_loop())
    except RuntimeError:
        pass
    yield


app = FastAPI(title="JimVids", version="0.3.0", lifespan=lifespan)
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

COOKIE_NAME = "jv_session"
COOKIE_DAYS = 14

def _require_authed(request: Request) -> auth.User:
    cfg = load_config()
    if not cfg.get("auth_required", True):
        return auth.User(id=0, username="admin", role="admin", created_at="", last_login_at=None)
    user = auth.get_current_user(request)
    if not user:
        raise HTTPException(401, "Login required")
    return user

# ---------------- Auth ----------------
class LoginBody(BaseModel):
    username: str
    password: str


class ChangePasswordBody(BaseModel):
    old_password: str
    new_password: str


@app.post("/api/auth/login")
def login(body: LoginBody, request: Request, response: Response):
    user = auth.authenticate(body.username, body.password)
    if not user:
        raise HTTPException(401, "Invalid username or password")
    sess = auth.create_session(user)
    response.set_cookie(
        COOKIE_NAME, sess.token, max_age=60 * 60 * 24 * COOKIE_DAYS,
        httponly=True, samesite="lax", secure=request.url.scheme == "https",
    )
    return {"token": sess.token, "user": user, "authenticated": True}


@app.post("/api/auth/logout")
def logout(request: Request, response: Response):
    for token in [request.cookies.get(COOKIE_NAME)]:
        if token:
            auth.revoke_session(token)
    auth_h = request.headers.get("authorization", "")
    if auth_h.lower().startswith("bearer "):
        auth.revoke_session(auth_h.split(" ", 1)[1].strip())
    response.delete_cookie(COOKIE_NAME)
    return {"ok": True}


@app.get("/api/auth/me")
def me(request: Request):
    user = auth.get_current_user(request)
    cfg = load_config()
    return {
        "user": user,
        "auth_required": bool(cfg.get("auth_required", True)),
        "authenticated": user is not None,
    }


@app.post("/api/auth/change-password")
def change_password_endpoint(body: ChangePasswordBody, request: Request, response: Response):
    user = _require_authed(request)
    urow = auth.get_user_by_name(user.username)
    if not urow or not auth.verify_password(body.old_password, urow[1]):
        raise HTTPException(400, "Current password incorrect")
    if len(body.new_password) < 6:
        raise HTTPException(400, "Password must be at least 6 characters")
    auth.change_password(user, body.new_password)
    sess = auth.create_session(user)
    response.set_cookie(
        COOKIE_NAME, sess.token, max_age=60 * 60 * 24 * COOKIE_DAYS,
        httponly=True, samesite="lax", secure=request.url.scheme == "https",
    )
    return {"ok": True, "token": sess.token}


@app.get("/api/auth/status")
def auth_status(request: Request):
    return {
        "auth_required": load_config().get("auth_required", True),
        "user_count": auth.count_users() if auth.get_user_by_name("admin") is not None or auth.count_users() else 0,
        "authenticated": auth.get_current_user(request) is not None,
        "default_credentials_file": auth.CREDENTIALS_FILE.name,
    }


# ---------------- Jobs ----------------
@app.get("/api/jobs")
def list_jobs():
    return db.list_jobs(limit=100)


@app.get("/api/jobs/{job_id}")
def get_job(job_id: str):
    job = db.load_job(job_id)
    if not job:
        raise HTTPException(404, "Job not found")
    return job


@app.post("/api/jobs")
async def create_job(req: JobCreate, request: Request):
    _require_authed(request)
    job = orchestrator.create_job(req)
    orchestrator.start(job.id)
    return job


@app.post("/api/jobs/{job_id}/start")
async def start_job(job_id: str, request: Request):
    _require_authed(request)
    job = db.load_job(job_id)
    if not job:
        raise HTTPException(404, "Job not found")
    orchestrator.start(job_id)
    return {"ok": True}


@app.post("/api/jobs/{job_id}/pause")
def pause_job(job_id: str, request: Request):
    _require_authed(request)
    orchestrator.pause(job_id)
    return db.load_job(job_id)


@app.post("/api/jobs/{job_id}/cancel")
def cancel_job(job_id: str, request: Request):
    _require_authed(request)
    orchestrator.cancel(job_id)
    return db.load_job(job_id)


class JobPatchBody(BaseModel):
    auto_approve_scenes: bool | None = None


@app.patch("/api/jobs/{job_id}")
def patch_job(job_id: str, body: JobPatchBody, request: Request):
    _require_authed(request)
    job = db.load_job(job_id)
    if not job:
        raise HTTPException(404, "Job not found")
    if body.auto_approve_scenes is not None:
        orchestrator.set_job_auto_approve_scenes(job_id, body.auto_approve_scenes)
    return db.load_job(job_id)


@app.delete("/api/jobs/{job_id}")
def delete_job(job_id: str, request: Request):
    _require_authed(request)
    db.delete_job(job_id)
    return {"ok": True}


# ---------------- Review gates ----------------
@app.post("/api/jobs/{job_id}/approve-script")
def approve_script(job_id: str, request: Request):
    _require_authed(request)
    try:
        return orchestrator.approve_script_and_continue(job_id)
    except KeyError:
        raise HTTPException(404, "Job not found")


class ScriptBody(BaseModel):
    script_text: str | None = None
    scenes: list[Scene] | None = None
    chapters: list[Chapter] | None = None


ScriptBody.model_rebuild()


@app.put("/api/jobs/{job_id}/script")
def update_script(job_id: str, body: ScriptBody, request: Request):
    _require_authed(request)
    try:
        return orchestrator.update_script(job_id, scenes=body.scenes, script_text=body.script_text, chapters=body.chapters)
    except KeyError:
        raise HTTPException(404, "Job not found")


# ---------------- Scene actions ----------------
class RerollBody(BaseModel):
    prompt_override: str | None = None


RerollBody.model_rebuild()


@app.post("/api/jobs/{job_id}/scenes/{scene_id}/reroll")
async def reroll_scene(job_id: str, scene_id: int, request: Request, body: RerollBody | None = None):
    _require_authed(request)
    try:
        override = body.prompt_override if body else None
        return await orchestrator.reroll_scene(job_id, scene_id, prompt_override=override)
    except KeyError as e:
        raise HTTPException(404, str(e))
    except Exception as exc:
        raise HTTPException(500, f"Reroll failed: {exc}")


@app.post("/api/jobs/{job_id}/scenes/{scene_id}/approve")
def approve_scene(job_id: str, scene_id: int, request: Request):
    _require_authed(request)
    try:
        return orchestrator.set_scene_approved(job_id, scene_id, True)
    except KeyError as e:
        raise HTTPException(404, str(e))


@app.post("/api/jobs/{job_id}/scenes/{scene_id}/unapprove")
def unapprove_scene(job_id: str, scene_id: int, request: Request):
    _require_authed(request)
    try:
        return orchestrator.set_scene_approved(job_id, scene_id, False)
    except KeyError as e:
        raise HTTPException(404, str(e))


@app.post("/api/jobs/{job_id}/scenes/approve-all")
def approve_all(job_id: str, request: Request):
    _require_authed(request)
    try:
        return orchestrator.approve_all_scenes(job_id)
    except KeyError:
        raise HTTPException(404, "Job not found")


@app.post("/api/jobs/{job_id}/scenes/batch")
async def batch_scenes(job_id: str, body: BatchScenesRequest, request: Request):
    _require_authed(request)
    try:
        if body.action == "approve":
            return orchestrator.approve_scenes_batch(job_id, body.scene_ids, True)
        elif body.action == "unapprove":
            return orchestrator.approve_scenes_batch(job_id, body.scene_ids, False)
        elif body.action == "reroll":
            await orchestrator.reroll_scenes_batch(job_id, body.scene_ids)
            return db.load_job(job_id)
        else:
            raise HTTPException(400, "Unknown action")
    except KeyError as e:
        raise HTTPException(404, str(e))


class ApproveScenesBody(BaseModel):
    scene_ids: list[int] | None = None


@app.post("/api/jobs/{job_id}/approve-scenes")
def approve_scenes(job_id: str, request: Request, body: ApproveScenesBody | None = None):
    _require_authed(request)
    try:
        return orchestrator.approve_scenes_and_continue(job_id, body.scene_ids if body else None)
    except KeyError:
        raise HTTPException(404, "Job not found")


# ---------------- Per-scene RunPod routing & resolution ----------------
class SceneTargetBody(BaseModel):
    target: SceneTarget


@app.post("/api/jobs/{job_id}/scenes/{scene_id}/target")
def scene_target(job_id: str, scene_id: int, body: SceneTargetBody, request: Request):
    _require_authed(request)
    try:
        return orchestrator.set_scene_target(job_id, scene_id, body.target)
    except KeyError as e:
        raise HTTPException(404, str(e))


class SceneResBody(BaseModel):
    resolution: str | None = None


@app.post("/api/jobs/{job_id}/scenes/{scene_id}/resolution")
def scene_resolution(job_id: str, scene_id: int, body: SceneResBody, request: Request):
    _require_authed(request)
    try:
        return orchestrator.set_scene_resolution(job_id, scene_id, body.resolution)
    except KeyError as e:
        raise HTTPException(404, str(e))


class BoolVal(BaseModel):
    value: bool


@app.post("/api/jobs/{job_id}/send-all-to-runpod")
def send_all_to_runpod(job_id: str, body: BoolVal, request: Request):
    _require_authed(request)
    try:
        return orchestrator.set_send_all_to_runpod(job_id, body.value)
    except KeyError:
        raise HTTPException(404, "Job not found")


class ResolutionVal(BaseModel):
    resolution: str


@app.post("/api/jobs/{job_id}/render-resolution")
def render_resolution(job_id: str, body: ResolutionVal, request: Request):
    _require_authed(request)
    try:
        return orchestrator.set_render_resolution(job_id, body.resolution)
    except KeyError:
        raise HTTPException(404, "Job not found")


# ---------------- Concert / Music Video mode ----------------
@app.get("/api/genres")
def list_genres():
    from backend.music_video import genre_list

    return genre_list()


@app.post("/api/jobs/concert")
async def create_concert(
    request: Request,
    song: UploadFile = File(...),
    genre: str = Form("country"),
    performer_character_id: str = Form(""),
    venue: str = Form(""),
    drone_intro: bool = Form(True),
    sample: bool = Form(False),
):
    _require_authed(request)
    mdir = Path(load_config()["music_dir"])
    mdir.mkdir(parents=True, exist_ok=True)
    dst = mdir / (song.filename or "song.mp3")
    dst.write_bytes(await song.read())
    req = ConcertRequest(
        song_url=str(dst), genre=genre,
        performer_character_id=performer_character_id or None,
        venue=venue, drone_intro=drone_intro, sample=sample,
    )
    job = orchestrator.create_concert_job(dst, req)
    orchestrator.start(job.id)
    return job


@app.post("/api/jobs/{job_id}/proceed-full")
def proceed_to_full_concert(job_id: str, _: None = Depends(_require_authed)):
    try:
        job = orchestrator.proceed_to_full_concert_job(job_id)
        orchestrator.start(job.id)
        return {"id": job.id, "job": job}
    except KeyError:
        raise HTTPException(status_code=404, detail="sample job not found")
    except FileNotFoundError as exc:
        raise HTTPException(status_code=410, detail=str(exc))


@app.get("/api/image-models")
def image_models_list():
    from backend.clients.direct_image import installed_image_models
    return {"models": installed_image_models()}


@app.post("/api/beats")
async def beats(request: Request, file: UploadFile = File(...)):
    _require_authed(request)
    from backend.music_video import detect_beats
    tmp = BASE_DIR / "temp"
    tmp.mkdir(exist_ok=True)
    p = tmp / f"beat_{file.filename}"
    p.write_bytes(await file.read())
    b = detect_beats(p)
    p.unlink(missing_ok=True)
    return {"beats": b}


# ---------------- Characters & LoRAs ----------------
@app.get("/api/characters")
def list_characters():
    return db.list_characters()


@app.get("/api/characters/{cid}")
def get_character(cid: str):
    c = db.load_character(cid)
    if not c:
        raise HTTPException(404, "Character not found")
    return c


@app.post("/api/characters")
def save_character(body: CharacterProfileCreate, request: Request):
    _require_authed(request)
    import re
    cid = re.sub(r"[^a-z0-9\-]+", "-", body.name.lower()).strip("-")[:40] or "char"
    existing = db.load_character(cid)
    c = CharacterProfile(
        id=cid, name=body.name, lora_filename=body.lora_filename,
        trigger_word=body.trigger_word or cid.replace("-", "_"),
        anchor_image_url=body.anchor_image_url or (existing.anchor_image_url if existing else None),
        style=body.style, negative_prompt=body.negative_prompt, notes=body.notes,
    )
    db.save_character(c)
    return c


@app.delete("/api/characters/{cid}")
def delete_character(cid: str, request: Request):
    _require_authed(request)
    db.delete_character(cid)
    return {"ok": True}


@app.post("/api/characters/{cid}/avatar")
async def character_avatar(cid: str, request: Request, file: UploadFile = File(...)):
    _require_authed(request)
    c = db.load_character(cid)
    if not c:
        raise HTTPException(404, "Character not found")
    cdir = ASSETS_DIR / "characters" / cid
    cdir.mkdir(parents=True, exist_ok=True)
    out = cdir / f"anchor{Path(file.filename or 'img').suffix.lower()}"
    out.write_bytes(await file.read())
    c.anchor_image_url = f"/media/assets/characters/{cid}/{out.name}"
    db.save_character(c)
    return {"url": c.anchor_image_url}


@app.get("/api/loras")
def list_local_loras():
    loras = []
    for base in [
        BASE_DIR.parent / "OpenClaw" / "ComfyUI" / "models" / "loras",
        BASE_DIR.parent / "OpenClaw-Video" / "ComfyUI" / "models" / "loras",
        BASE_DIR / "assets" / "loras",
        Path("D:/Manus/comfyui/ComfyUI_windows_portable/ComfyUI/models/loras"),
    ]:
        if base.is_dir():
            for f in sorted(base.glob("*.safetensors")):
                loras.append({"name": f.name, "path": str(f), "size_mb": round(f.stat().st_size / (1024**2), 1)})
    seen = {}
    for l in loras:
        seen[l["name"]] = l
    return list(seen.values())


# ---------------- Title / thumbnail regeneration ----------------
@app.post("/api/jobs/{job_id}/regenerate-title")
async def regenerate_title(job_id: str, request: Request):
    _require_authed(request)
    try:
        await orchestrator.regenerate_title_assets(job_id)
        return db.load_job(job_id)
    except KeyError:
        raise HTTPException(404, "Job not found")


@app.post("/api/jobs/{job_id}/rebuild")
async def rebuild(job_id: str, request: Request):
    _require_authed(request)
    try:
        await orchestrator.rebuild_final(job_id)
        return db.load_job(job_id)
    except KeyError:
        raise HTTPException(404, "Job not found")


# ---------------- Uploads ----------------
@app.post("/api/jobs/{job_id}/upload-anchor")
async def upload_anchor(job_id: str, request: Request, file: UploadFile = File(...)):
    _require_authed(request)
    job = db.load_job(job_id)
    if not job:
        raise HTTPException(404, "Job not found")
    out = JOBS_DIR / job_id / ("character_anchor" + Path(file.filename or "img").suffix.lower())
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_bytes(await file.read())
    job.character_anchor_path = str(out)
    db.save_job(job)
    return {"path": str(out), "filename": out.name}


# ---------------- Logs ----------------
@app.get("/api/jobs/{job_id}/logs")
def get_logs(job_id: str, limit: int = 200):
    return db.get_logs(job_id, limit)


# ---------------- Presets ----------------
@app.get("/api/duration-presets")
def duration_presets():
    from backend.config import DURATION_PRESETS

    return DURATION_PRESETS


@app.get("/api/presets")
def list_presets():
    return db.list_presets()


@app.post("/api/presets")
def save_preset_endpoint(preset: StylePreset, request: Request):
    _require_authed(request)
    db.save_preset(preset)
    return preset


@app.delete("/api/presets/{preset_id}")
def delete_preset_endpoint(preset_id: str, request: Request):
    _require_authed(request)
    db.delete_preset(preset_id)
    return {"ok": True}


# ---------------- GPU ----------------
@app.get("/api/gpu")
def gpu_status():
    return get_gpu_status()


@app.post("/api/gpu/clear")
async def clear_gpu(request: Request):
    _require_authed(request)
    ok = await clear_all_memory()
    return {"ok": ok, "gpu": get_gpu_status()}


# ---------------- Config / Settings ----------------
@app.get("/api/config")
def get_config():
    cfg = dict(load_config())
    k = cfg.get("elevenlabs_api_key", "")
    cfg["elevenlabs_api_key_masked"] = (k[:4] + "…" + k[-4:]) if len(k) > 8 else ("set" if k else "")
    k2 = cfg.get("runpod_api_key", "")
    cfg["runpod_api_key_masked"] = (k2[:4] + "…" + k2[-4:]) if len(k2) > 8 else ("set" if k2 else "")
    k3 = cfg.get("llm_api_key", "")
    cfg["llm_api_key_masked"] = (k3[:4] + "…" + k3[-4:]) if len(k3) > 8 else ("set" if k3 else "")
    return cfg


@app.put("/api/config")
def put_config(body: dict[str, Any], request: Request):
    _require_authed(request)
    return save_config(body)


# ---------------- Preflight ----------------
@app.get("/api/preflight")
async def preflight():
    return await run_preflight()


# ---------------- Helpers: voices, models, music ----------------
RECOMMENDED_FEMALE_VOICES = {"21m00Tcm4TlvDq8ikWAM", "EXAVITQu4vr4xnSDxMaL", "MF3mGyEYCl7XYWbNQTrX", "ThT5KcBeYPX3keUQqHPh"}


@app.get("/api/elevenlabs/voices")
async def voices():
    from backend.clients.elevenlabs_client import ElevenLabsClient

    vlist = await ElevenLabsClient().list_voices()
    for v in vlist:
        v["recommended_female"] = v.get("voice_id") in RECOMMENDED_FEMALE_VOICES
    return vlist


@app.get("/api/llm/models")
async def llm_models():
    from backend.clients.llm_client import LLMClient

    return await LLMClient().list_models()


@app.get("/api/music")
def music_tracks():
    mdir = Path(load_config()["music_dir"])
    tracks = []
    for f in sorted(mdir.glob("*")):
        if f.suffix.lower() in (".mp3", ".wav", ".aac", ".ogg", ".flac"):
            tracks.append({"name": f.name, "path": str(f), "size_mb": round(f.stat().st_size / (1024**2), 2)})
    return tracks


@app.post("/api/music/upload")
async def upload_music(request: Request, file: UploadFile = File(...)):
    _require_authed(request)
    mdir = Path(load_config()["music_dir"])
    mdir.mkdir(parents=True, exist_ok=True)
    out = mdir / (file.filename or "track.mp3")
    out.write_bytes(await file.read())
    return {"name": out.name, "path": str(out)}


# ---------------- WebSockets ----------------
@app.websocket("/ws/jobs/{job_id}")
async def ws_job(websocket: WebSocket, job_id: str):
    await websocket.accept()
    queue: asyncio.Queue[Job] = asyncio.Queue(maxsize=30)

    def _cb(job: Job):
        if job.id == job_id:
            try:
                queue.put_nowait(job)
            except Exception:
                pass

    orchestrator.on_job_update(_cb)
    init = db.load_job(job_id)
    if init:
        await websocket.send_text(init.model_dump_json())
    try:
        while True:
            job = await queue.get()
            await websocket.send_text(job.model_dump_json())
    except WebSocketDisconnect:
        pass


@app.websocket("/ws/gpu")
async def ws_gpu(websocket: WebSocket):
    await websocket.accept()
    try:
        while True:
            st = get_gpu_status()
            await websocket.send_text(st.model_dump_json())
            await asyncio.sleep(2.0)
    except WebSocketDisconnect:
        pass


# ---------------- Media serving ----------------
@app.get("/media/export/{job_id}/zip")
def download_export_zip(job_id: str):
    z = JOBS_DIR / job_id / "jimvids_export.zip"
    if not z.exists():
        raise HTTPException(404, "Export zip not ready")
    return FileResponse(z, filename=f"jimvids_{job_id}.zip", media_type="application/zip")




# ---------------- Prompt studio ----------------
class PromptPolishRequest(BaseModel):
    prompt: str


@app.post("/api/prompts/polish")
async def polish_prompt(body: PromptPolishRequest, request: Request):
    _require_authed(request)
    from backend.clients.llm_client import LLMClient
    llm = LLMClient()
    if not llm.available():
        raise HTTPException(status_code=503, detail="Local LLM endpoint not reachable")
    polished = await llm.chat(
        [
            {
                "role": "system",
                "content": (
                    "You are an AI video prompt engineer for the LTX 2.5 open-weights model. "
                    "Rewrite the user's visual style request into a compact, comma-separated "
                    "list of vivid cinematic descriptors (camera, lens, film stock, lighting, "
                    "color grade, motion). 30-60 words. No explanations, no markdown, only the prompt."
                ),
            },
            {"role": "user", "content": body.prompt},
        ],
        temperature=0.7,
    )
    return {"polished": polished.strip()}


@app.get("/api/prompts/negatives")
def negative_prompt_sets(request: Request):
    _require_authed(request)
    from backend.config import NEGATIVE_PROMPT_SETS
    return NEGATIVE_PROMPT_SETS


@app.get("/api/prompts/intro-styles")
def intro_styles(request: Request):
    _require_authed(request)
    from backend.config import INTRO_STYLES
    return INTRO_STYLES


# ---------- Roadmap upload & workflow endpoints ----------


@app.post("/api/jobs/{job_id}/title-card")
async def upload_title_card(job_id: str, request: Request, file: UploadFile = File(...)):
    _require_authed(request)
    import tempfile, shutil
    ext = Path(file.filename or "title.png").suffix or ".png"
    tmp = Path(tempfile.gettempdir()) / f"tc_{job_id}{ext}"
    try:
        tmp.write_bytes(await file.read())
        return orchestrator.replace_title_card(job_id, tmp)
    except KeyError:
        raise HTTPException(404, "Job not found")
    finally:
        tmp.unlink(missing_ok=True)


@app.post("/api/jobs/{job_id}/start-image")
async def upload_start_image(job_id: str, request: Request, file: UploadFile = File(...)):
    _require_authed(request)
    import tempfile
    ext = Path(file.filename or "anchor.png").suffix or ".png"
    tmp = Path(tempfile.gettempdir()) / f"anchor_{job_id}{ext}"
    try:
        tmp.write_bytes(await file.read())
        return orchestrator.set_job_start_image(job_id, tmp)
    except KeyError:
        raise HTTPException(404, "Job not found")
    finally:
        tmp.unlink(missing_ok=True)


@app.post("/api/jobs/{job_id}/scenes/{scene_id}/start-image")
async def upload_scene_start_image(job_id: str, scene_id: int, request: Request, file: UploadFile = File(...)):
    _require_authed(request)
    import tempfile
    ext = Path(file.filename or "start.png").suffix or ".png"
    tmp = Path(tempfile.gettempdir()) / f"start_{job_id}_{scene_id}{ext}"
    try:
        tmp.write_bytes(await file.read())
        return orchestrator.set_scene_start_image(job_id, scene_id, tmp)
    except KeyError as e:
        raise HTTPException(404, str(e))
    finally:
        tmp.unlink(missing_ok=True)


@app.post("/api/jobs/{job_id}/scenes/{scene_id}/video")
async def upload_scene_video(job_id: str, scene_id: int, request: Request, file: UploadFile = File(...)):
    _require_authed(request)
    import tempfile
    tmp = Path(tempfile.gettempdir()) / f"vid_{job_id}_{scene_id}.mp4"
    try:
        tmp.write_bytes(await file.read())
        return orchestrator.set_scene_video(job_id, scene_id, tmp)
    except KeyError as e:
        raise HTTPException(404, str(e))
    finally:
        tmp.unlink(missing_ok=True)


@app.post("/api/jobs/{job_id}/scenes/{scene_id}/audio")
async def upload_scene_audio(job_id: str, scene_id: int, request: Request, file: UploadFile = File(...)):
    _require_authed(request)
    import tempfile
    ext = Path(file.filename or "a.mp3").suffix or ".mp3"
    tmp = Path(tempfile.gettempdir()) / f"aud_{job_id}_{scene_id}{ext}"
    try:
        tmp.write_bytes(await file.read())
        return orchestrator.set_scene_audio(job_id, scene_id, tmp)
    except KeyError as e:
        raise HTTPException(404, str(e))
    finally:
        tmp.unlink(missing_ok=True)


@app.post("/api/jobs/{job_id}/voiceover")
async def upload_voiceover(job_id: str, request: Request, file: UploadFile = File(...)):
    _require_authed(request)
    import tempfile
    ext = Path(file.filename or "vo.mp3").suffix or ".mp3"
    tmp = Path(tempfile.gettempdir()) / f"vo_{job_id}{ext}"
    try:
        tmp.write_bytes(await file.read())
        return orchestrator.set_job_voiceover(job_id, tmp)
    except KeyError:
        raise HTTPException(404, "Job not found")
    finally:
        tmp.unlink(missing_ok=True)


@app.post("/api/jobs/{job_id}/scenes/reorder")
async def reorder_scenes(job_id: str, request: Request):
    _require_authed(request)
    body = await request.json()
    ids = body.get("scene_ids", [])
    try:
        return orchestrator.reorder_scenes(job_id, ids)
    except KeyError:
        raise HTTPException(404, "Job not found")


@app.post("/api/jobs/{job_id}/script/rewrite")
async def rewrite_script_endpoint(job_id: str, request: Request):
    _require_authed(request)
    body = await request.json()
    try:
        return await orchestrator.rewrite_script(job_id, body.get("style", "punchier"))
    except KeyError:
        raise HTTPException(404, "Job not found")


@app.post("/api/jobs/{job_id}/thumbnails/variations")
async def thumbnail_variations(job_id: str, request: Request):
    _require_authed(request)
    try:
        return await orchestrator.generate_thumbnail_variations(job_id)
    except KeyError:
        raise HTTPException(404, "Job not found")


@app.get("/api/scout/trending")
async def trending(request: Request, niche: str = "", count: int = 10):
    _require_authed(request)
    return await orchestrator.trending_ideas(niche=niche, count=min(count, 30))


@app.post("/api/settings/watermark-photo")
async def watermark_photo(request: Request, file: UploadFile = File(...)):
    _require_authed(request)
    dest = ASSETS_DIR / "branding" / ("watermark_photo" + (Path(file.filename or ".png").suffix or ".png"))
    dest.parent.mkdir(parents=True, exist_ok=True)
    dest.write_bytes(await file.read())
    return {"photo_path": str(dest), "url": f"/media/assets/branding/{dest.name}"}


@app.post("/api/youtube/publish")
async def youtube_publish_scaffold(request: Request):
    """Scaffolds a YouTube publish package (metadata + file refs). Full OAuth publish is a one-time credential setup away."""
    _require_authed(request)
    body = await request.json()
    job_id = body.get("job_id")
    job = db.load_job(job_id) if job_id else None
    if not job or not job.long_video_path:
        raise HTTPException(404, "No finished video to publish")
    return {
        "status": "ready",
        "title": body.get("title") or job.title_text,
        "description": body.get("description") or job.description_text,
        "tags": body.get("tags") or ["#Documentary", "#Shorts", "#JimVids"],
        "video_path": job.long_video_path,
        "thumbnail_path": job.thumbnail_path,
        "chapters": job.chapters_text_path,
        "privacy": body.get("privacy", "private"),
        "guide": "To complete real one-click upload: add your Google client_secrets.json in Settings → Publishing and grant youtube.upload scope once.",
    }


@app.delete("/api/jobs/{job_id}/render")
def delete_render(job_id: str, _: None = Depends(_require_authed)):
    try:
        return orchestrator.delete_render(job_id)
    except KeyError:
        raise HTTPException(status_code=404, detail="job not found")


@app.post("/api/jobs/{job_id}/clone")
def clone_job(job_id: str, body: dict[str, Any] | None = None, _: None = Depends(_require_authed)):
    try:
        job = orchestrator.clone_job(job_id, body)
        return {"id": job.id, "job": job}
    except KeyError:
        raise HTTPException(status_code=404, detail="job not found")


@app.post("/api/jobs/{job_id}/generate-thumbnail-from-frame")
def generate_thumbnail_from_frame(job_id: str, body: dict[str, Any] | None = None, _: None = Depends(_require_authed)):
    from backend.ffmpeg_utils import extract_frame, make_branded_thumbnail
    job = db.load_job(job_id)
    if not job:
        raise HTTPException(status_code=404, detail="job not found")
    ts = float((body or {}).get("timestamp", 1.5))
    src = None
    for cand in [Path(JOBS_DIR / job_id / "long.mp4")] + [Path(sc.video_path or "") for sc in job.scenes]:
        if cand and cand.exists():
            src = cand
            break
    if not src:
        raise HTTPException(status_code=400, detail="no rendered video found to extract a thumbnail from")
    out = Path(JOBS_DIR / job_id / "thumbnail.png")
    frame = Path(JOBS_DIR / job_id / "_thumb_pick_frame.jpg")
    if not extract_frame(src, frame, timestamp=ts):
        raise HTTPException(status_code=500, detail="frame extraction failed")
    if not make_branded_thumbnail(frame, job.title_text or job.topic, out):
        raise HTTPException(status_code=500, detail="thumbnail branding failed")
    job.thumbnail_path = str(out)
    db.save_job(job)
    return {"ok": True, "thumbnail_path": str(out)}


app.mount("/media/jobs", StaticFiles(directory=str(JOBS_DIR), html=False), name="media_jobs")
app.mount("/media/assets", StaticFiles(directory=str(ASSETS_DIR), html=False), name="media_assets")

LANDING_DIR = BASE_DIR / "landing"
if (LANDING_DIR / "index.html").exists():
    app.mount("/landing/assets", StaticFiles(directory=str(LANDING_DIR / "assets")), name="landing_assets")

    @app.get("/landing")
    def landing_redir():
        return RedirectResponse("/landing/", status_code=307)

    @app.get("/landing/")
    def landing_page():
        return FileResponse(LANDING_DIR / "index.html")

DIST_DIR = BASE_DIR / "frontend" / "dist"
if DIST_DIR.exists():
    app.mount("/assets", StaticFiles(directory=str(DIST_DIR / "assets")), name="fe_assets")

    @app.get("/{full_path:path}")
    def spa(full_path: str):
        p = DIST_DIR / full_path
        if p.is_file():
            return FileResponse(p)
        return FileResponse(DIST_DIR / "index.html")
else:
    @app.get("/")
    def no_fe():
        return JSONResponse(
            {"name": "JimVids API", "version": "0.3.0", "docs": "/docs", "frontend": "run `npm run dev` or `npm run build`"},
            status_code=200,
        )
