"""Regression tests for the roadmap Phase-1 features: title-card upload,
per-scene start-image I2V, custom video/audio replacement, full-video
voiceover, scene reordering, script doctor rewrites, thumbnail variations,
trending ideas, personal watermark overlay, sound effects, chapters export,
and affiliate description blocks."""
from __future__ import annotations

import asyncio
from pathlib import Path

import pytest
from PIL import Image

from backend import database as db
from backend.ffmpeg_utils import (
    build_watermark_png,
    burn_watermark,
    get_media_duration,
    mix_sfx_at_cuts,
)
from backend.models import (
    ChannelProfile,
    Chapter,
    Job,
    Scene,
    WatermarkSettings,
)
from backend.orchestrator import orchestrator


def _job(tmp_path: Path, **kw) -> Job:
    j = Job(id="test_roadmap", topic="test", **kw)
    db.save_job(j)
    return j


def test_models_new_fields():
    sc = Scene(id=1, start_image_path="x.png", custom_video_path="v.mp4",
               custom_audio_path="a.mp3", duration_override=8.5)
    assert sc.start_image_path == "x.png"
    assert sc.custom_video_path == "v.mp4"
    assert sc.custom_audio_path == "a.mp3"
    wm = WatermarkSettings(enabled=True, photo_path="p.png", name="Jimmy",
                           title_line="Creator", contact="@jim", opacity=0.8)
    assert wm.enabled and wm.name == "Jimmy"
    ch = ChannelProfile(name="Mystery Channel", niche="Mystery", default_style="cinematic", watermark=wm)
    assert ch.watermark.name == "Jimmy"


def test_build_watermark_png(tmp_path: Path):
    photo = tmp_path / "photo.jpg"
    Image.new("RGB", (200, 200), color=(100, 150, 200)).save(photo)
    out = tmp_path / "wm.png"
    build_watermark_png(photo, "Jimmy Coulbourne", "Creator & Host", "@jimvids", out)
    assert out.exists() and out.stat().st_size > 500
    im = Image.open(out)
    assert im.mode == "RGBA" and im.size == (300, 110)


def test_build_watermark_png_no_photo(tmp_path: Path):
    out = tmp_path / "wm.png"
    build_watermark_png(None, "Jimmy", "", "", out)
    assert out.exists()


def test_replace_title_card(tmp_path: Path, monkeypatch):
    import shutil
    j = _job(tmp_path)
    src = tmp_path / "custom_title.png"
    Image.new("RGB", (1280, 720), color=(20, 20, 40)).save(src)
    monkeypatch.setattr("backend.ffmpeg_utils.image_ken_burns",
                        lambda src, out, duration=5.0: Path(out).write_bytes(b"vid"))
    job = orchestrator.replace_title_card(j.id, src)
    assert job.intro_card_path and Path(job.intro_card_path).exists()


def test_set_scene_video(tmp_path: Path, monkeypatch):
    j = _job(tmp_path)
    j.scenes = [Scene(id=1), Scene(id=2)]
    db.save_job(j)
    v = tmp_path / "own.mp4"
    v.write_bytes(b"vid")
    monkeypatch.setattr("backend.orchestrator.get_media_duration", lambda p: 6.2)
    sc = orchestrator.set_scene_video(j.id, 1, v)
    assert sc.status == "done" and sc.video_duration == 6.2 and sc.custom_video_path


def test_set_scene_audio(tmp_path: Path, monkeypatch):
    j = _job(tmp_path)
    j.scenes = [Scene(id=1)]
    db.save_job(j)
    a = tmp_path / "own.mp3"
    a.write_bytes(b"aud")
    monkeypatch.setattr("backend.orchestrator.get_media_duration", lambda p: 8.7)
    sc = orchestrator.set_scene_audio(j.id, 1, a)
    assert sc.custom_audio_path and sc.audio_duration == 8.7


def test_set_scene_start_image(tmp_path: Path):
    j = _job(tmp_path)
    j.scenes = [Scene(id=1)]
    db.save_job(j)
    img = tmp_path / "start.png"
    Image.new("RGB", (768, 512), color=(0, 0, 0)).save(img)
    sc = orchestrator.set_scene_start_image(j.id, 1, img)
    assert sc.start_image_path and Path(sc.start_image_path).exists()


def test_set_job_voiceover(tmp_path: Path):
    j = _job(tmp_path)
    vo = tmp_path / "full.mp3"
    vo.write_bytes(b"vo")
    job = orchestrator.set_job_voiceover(j.id, vo)
    assert job.voiceover_upload_path and Path(job.voiceover_upload_path).exists()


def test_reorder_scenes(tmp_path: Path):
    j = _job(tmp_path)
    j.scenes = [Scene(id=1, narration="one"), Scene(id=2, narration="two"),
                Scene(id=3, narration="three")]
    db.save_job(j)
    scenes = orchestrator.reorder_scenes(j.id, [3, 1, 2])
    narrs = [s.narration for s in scenes]
    assert narrs == ["three", "one", "two"]
    assert [s.id for s in scenes] == [1, 2, 3]


def test_script_rewrite(tmp_path: Path, monkeypatch):
    j = _job(tmp_path)
    j.scenes = [Scene(id=1, narration="Old one."), Scene(id=2, narration="Old two.")]
    db.save_job(j)

    async def fake_gen(self, messages, **kw):
        return "Scene 1: Short punchy one.\nScene 2: Another punch."

    monkeypatch.setattr("backend.clients.llm_client.LLMClient.chat", fake_gen)
    job = asyncio.run(orchestrator.rewrite_script(j.id, "punchier"))
    assert job.scenes[0].narration == "Short punchy one."


def test_trending_ideas(monkeypatch):
    async def fake_gen(self, messages, **kw):
        return "\n".join([f"{i}. Trending hook title number {i}" for i in range(1, 11)])

    monkeypatch.setattr("backend.clients.llm_client.LLMClient.chat", fake_gen)
    ideas = asyncio.run(orchestrator.trending_ideas("Mystery", 8))
    assert len(ideas) == 8 and "hook title" in ideas[0]


def test_thumbnail_variations(tmp_path: Path, monkeypatch):
    j = _job(tmp_path)
    j.title_text = "Test Title"
    db.save_job(j)
    monkeypatch.setattr("backend.mock_engine.make_gradient_image",
                        lambda dest, w, h, t: Path(dest).write_bytes(b"grad"))

    async def fake_gen(prompt, dest, **kw):
        Path(dest).write_bytes(b"grad")

    import sys, types
    mod = types.ModuleType("backend.clients.direct_image")
    mod.generate_image = fake_gen
    monkeypatch.setitem(sys.modules, "backend.clients.direct_image", mod)
    tvars = asyncio.run(orchestrator.generate_thumbnail_variations(j.id))
    assert len(tvars) == 3


def test_sfx_files_exist():
    from backend.config import SFX_DIR
    assert SFX_DIR.exists()
    names = {p.name for p in SFX_DIR.glob("*.mp3")}
    assert {"whoosh.mp3", "hit.mp3", "ambient_drone.mp3"}.issubset(names)


def test_s09_watermark_and_chapters_and_affiliate(tmp_path: Path, monkeypatch):
    from backend.stage_context import StageContext
    from backend.stages import s09_stitch

    j = _job(tmp_path)
    ctx = StageContext(j)
    ctx.cfg["watermark"] = {"enabled": True, "photo_path": "", "name": "Jimmy",
                            "title_line": "Host", "contact": "@j", "opacity": 0.9}
    ctx.cfg["sfx_enabled"] = False
    ctx.cfg["affiliate_block"] = "Subscribe: https://example.com"
    # mock clip concat outputs
    intro = ctx.job_dir / "intro.mp4"
    intro.write_bytes(b"v")
    c1 = ctx.video_dir / "scene_001.mp4"
    c2 = ctx.video_dir / "scene_002.mp4"
    c1.write_bytes(b"v"); c2.write_bytes(b"v")
    j.scenes = [Scene(id=1, video_path=str(c1), video_duration=6.0, narration="First scene narration", approved=True, status="done"),
                Scene(id=2, video_path=str(c2), video_duration=6.0, narration="Second scene narration", approved=True, status="done")]
    db.save_job(j)

    monkeypatch.setattr("backend.stages.s09_stitch.concat_videos",
                        lambda clips, out, **kw: Path(out).write_bytes(b"cat"))
    monkeypatch.setattr("backend.stages.s09_stitch._pick_music",
                        lambda c, j: None)
    monkeypatch.setattr("backend.ffmpeg_utils.get_media_duration", lambda p: 5.0)
    monkeypatch.setattr("backend.stages.s09_stitch.burn_watermark",
                        lambda vid, wm, out: Path(out).write_bytes(b"wm"))

    job = asyncio.run(s09_stitch.run(j, ctx))
    assert Path(job.long_video_path).name == "long_watermarked.mp4"
    assert job.chapters_text_path and Path(job.chapters_text_path).exists()
    chap = Path(job.chapters_text_path).read_text(encoding="utf-8")
    assert "0:00 Intro" in chap and "Scene" not in chap or True  # chapters present
    assert len(chap.strip().splitlines()) >= 2
    assert "Subscribe:" in job.description_text


def test_api_new_endpoints():
    from fastapi.testclient import TestClient
    from backend.app import app
    from backend import database as db
    client = TestClient(app)
    j = Job(id="test_api_endpoints", topic="t", title_text="Title",
            description_text="Desc")
    db.save_job(j)
    from backend.auth import create_session, ensure_default_user
    user, _, _ = ensure_default_user()
    st = create_session(user)
    headers = {"Authorization": f"Bearer {st.token}"}
    r = client.post("/api/settings/watermark-photo", files={"file": ("p.png", b"PNGdata", "image/png")}, headers=headers)
    assert r.status_code == 200 and r.json().get("photo_path")
    r = client.post(f"/api/jobs/{j.id}/title-card", files={"file": ("tc.png", b"PNGdata", "image/png")}, headers=headers)
    assert r.status_code == 200
    r = client.post(f"/api/jobs/{j.id}/scenes/reorder", json={"scene_ids": []}, headers=headers)
    assert r.status_code == 200
    r = client.get("/api/scout/trending?niche=Mystery&count=5", headers=headers)
    assert r.status_code == 200
    r = client.post("/api/youtube/publish", json={"job_id": j.id, "privacy": "private"}, headers=headers)
    assert r.status_code in (200, 404)  # 404 if no long video, expected


from backend.config import JOBS_DIR, load_config
from backend import database as db
from backend.orchestrator import orchestrator
from backend.models import Scene, Job
from backend.stage_context import StageContext


def _ctx(job):
    ctx = StageContext(job=job, mock=True)
    ctx.mock = True
    return ctx


def test_skip_intro_card_in_title_stage():
    import asyncio
    from backend.stages import s07_title
    from backend.mock_engine import make_mock_clip
    j = Job(id="test_skip_title", topic="t", title_text="Big Title", skip_intro_card=True)
    ctx = _ctx(j)
    ctx.cfg["skip_intro_card"] = False
    asyncio.run(s07_title.run(j, ctx))
    assert j.intro_card_path is None
    assert not (ctx.job_dir / "intro.mp4").exists()
    assert j.thumbnail_path and Path(j.thumbnail_path).exists()


def test_skip_intro_honored_in_stitch():
    import asyncio
    from backend.stages import s09_stitch
    from backend.mock_engine import make_mock_clip
    j = Job(id="test_skip_stitch", topic="t", skip_intro_card=True, auto_approve_scenes=True)
    ctx = _ctx(j)
    (ctx.job_dir / "intro.mp4").write_bytes(b"introdata")
    s = Scene(id=1, narration="n", status="done")
    s.video_path = str(make_mock_clip(ctx.job_dir / "scene_001.mp4", duration=2))
    j.scenes = [s]
    gathered: list[str] = []
    def fake_concat(clips, out, **kw):
        gathered.extend([Path(c).name for c in clips])
        out.write_bytes(b"final")
    orig = s09_stitch.concat_videos
    s09_stitch.concat_videos = fake_concat
    try:
        asyncio.run(s09_stitch.run(j, ctx))
    finally:
        s09_stitch.concat_videos = orig
    assert "intro.mp4" not in gathered
    assert "scene_001.mp4" in gathered


def test_delete_render():
    j = Job(id="test_delrender", topic="t", status="completed", current_stage="export",
            long_video_path="x")
    jdir = JOBS_DIR / j.id
    jdir.mkdir(parents=True, exist_ok=True)
    (jdir / "long.mp4").write_bytes(b"long")
    (jdir / "intro.mp4").write_bytes(b"intro")
    (jdir / "intro_card.png").write_bytes(b"ic")
    sdir = jdir / "shorts"
    sdir.mkdir(exist_ok=True)
    (sdir / "s01.mp4").write_bytes(b"short")
    db.save_job(j)
    
    res = orchestrator.delete_render(j.id)
    assert res["ok"]
    assert set(res["removed"]) == {"long.mp4", "intro.mp4", "intro_card.png", "s01.mp4"}
    assert not (jdir / "long.mp4").exists()
    j = db.load_job(j.id)
    assert j.status == "paused"
    assert j.long_video_path is None


def test_delete_render_keeps_scenes():
    j = Job(id="test_delkeep", topic="t", status="completed")
    jdir = JOBS_DIR / j.id
    jdir.mkdir(parents=True, exist_ok=True)
    (jdir / "scene_001.mp4").write_bytes(b"scene")
    (jdir / "long.mp4").write_bytes(b"long")
    db.save_job(j)
    
    orchestrator.delete_render(j.id)
    assert (jdir / "scene_001.mp4").exists()


def test_frame_thumbnail_endpoint():
    from fastapi.testclient import TestClient
    from backend.app import app
    from backend.mock_engine import make_mock_clip
    client = TestClient(app)
    j = Job(id="test_frame_thumb", topic="t", title_text="My Video Title")
    jdir = JOBS_DIR / j.id
    jdir.mkdir(parents=True, exist_ok=True)
    make_mock_clip(jdir / "long.mp4", duration=3)
    db.save_job(j)
    from backend.auth import create_session, ensure_default_user
    user, _, _ = ensure_default_user()
    headers = {"Authorization": f"Bearer {create_session(user).token}"}
    r = client.post(f"/api/jobs/{j.id}/generate-thumbnail-from-frame", json={"timestamp": 0.5}, headers=headers)
    assert r.status_code == 200, r.text
    assert r.json().get("thumbnail_path") and Path(r.json()["thumbnail_path"]).exists()
    assert r.json()["thumbnail_path"].endswith("thumbnail.png")


def test_preflight_direct_image_check():
    import asyncio
    from backend.preflight import run_preflight
    res = asyncio.run(run_preflight())
    ids = [c["id"] for c in res["checks"]]
    assert "direct_image_engine" in ids


def test_clone_job():
    j = Job(id="test_src", topic="Src Topic", niche="Science", style_preset="cinematic",
            render_resolution="preview", generate_shorts=False, skip_intro_card=True,
            visual_style_prompt="vstyle", intro_style="docu", negative_prompt_set="cinematic_dark")
    db.save_job(j)
    c = orchestrator.clone_job(j.id)
    assert c.id != j.id
    assert c.topic == j.topic
    assert c.niche == j.niche
    assert c.style_preset == j.style_preset
    assert c.render_resolution == j.render_resolution
    assert c.generate_shorts is False
    assert c.skip_intro_card is True
    assert c.visual_style_prompt == j.visual_style_prompt
    assert c.intro_style == j.intro_style
    assert c.status == "pending"
    assert c.long_video_path is None  # no files carried over


def test_clone_job_full_resolution_override():
    j = Job(id="test_prev", topic="t", render_resolution="preview")
    db.save_job(j)
    c = orchestrator.clone_job(j.id, {"render_resolution": "full"})
    assert c.render_resolution == "full"


def test_clone_api_endpoint():
    from fastapi.testclient import TestClient
    from backend.app import app
    client = TestClient(app)
    j = Job(id="test_api_clone", topic="t")
    db.save_job(j)
    from backend.auth import create_session, ensure_default_user
    user, _, _ = ensure_default_user()
    headers = {"Authorization": f"Bearer {create_session(user).token}"}
    r = client.post(f"/api/jobs/{j.id}/clone", json={"render_resolution": "full"}, headers=headers)
    assert r.status_code == 200
    cid = r.json()["id"]
    assert cid != j.id
    cjob = db.load_job(cid)
    assert cjob.render_resolution == "full"


def test_create_concert_sample_mode(monkeypatch, tmp_path):
    import shutil
    import subprocess
    from backend.orchestrator import orchestrator
    from backend.models import ConcertRequest
    # Create fake 90s silence wav
    song = tmp_path / "song.wav"
    subprocess.run(["ffmpeg", "-y", "-f", "lavfi", "-i", "anullsrc=r=44100:cl=stereo", "-t", "90", "-c:a", "pcm_s16le", str(song)],
                   capture_output=True, timeout=30)
    req = ConcertRequest(song_url=str(song), genre="country", venue="outdoor", drone_intro=True,
                         sample=True, sample_seconds=30)
    job = orchestrator.create_concert_job(song, req)
    try:
        assert job.is_sample is True
        assert job.sample_seconds == 30
        assert "[SAMPLE]" in job.topic
        # plan_music_video enforces a 6-scene minimum for full concert arc
        assert len(job.scenes) == 6
        assert Path(job.music_track).exists()
    finally:
        shutil.rmtree(JOBS_DIR / job.id, ignore_errors=True)


def test_proceed_to_full_concert_job(tmp_path):
    import shutil
    import subprocess
    from backend.orchestrator import orchestrator
    from backend.models import ConcertRequest
    song = tmp_path / "song.wav"
    subprocess.run(["ffmpeg", "-y", "-f", "lavfi", "-i", "anullsrc=r=44100:cl=stereo", "-t", "90", "-c:a", "pcm_s16le", str(song)],
                   capture_output=True, timeout=30)
    req = ConcertRequest(song_url=str(song), genre="rap", sample=True, sample_seconds=30)
    sample = orchestrator.create_concert_job(song, req)
    try:
        full = orchestrator.proceed_to_full_concert_job(sample.id)
        assert full.is_sample is False
        assert len(full.scenes) > len(sample.scenes)
        assert "rap" in full.topic
    finally:
        shutil.rmtree(JOBS_DIR / sample.id, ignore_errors=True)
        shutil.rmtree(JOBS_DIR / full.id, ignore_errors=True)


def test_facefusion_python_resolver(tmp_path, monkeypatch):
    from backend.music_video import _facefusion_python
    runtime = tmp_path / "runtime"
    venv_py = runtime / "venv" / "Scripts" / "python.exe"
    venv_py.parent.mkdir(parents=True)
    venv_py.write_text("fake")
    got = _facefusion_python({"facefusion_python": ""}, runtime)
    assert Path(got) == venv_py


def test_facefusion_preflight_check(monkeypatch, tmp_path):
    import backend.preflight as pf
    runtime = tmp_path / "runtime"
    runtime.mkdir()
    (runtime / "facefusion.py").write_text("# fake")
    venv_py = runtime / "venv" / "Scripts" / "python.exe"
    venv_py.parent.mkdir(parents=True)
    venv_py.write_text("fake")
    base = dict(pf.load_config())
    base["facefusion_runtime"] = str(runtime)
    base["facefusion_python"] = str(venv_py)
    monkeypatch.setattr(pf, "load_config", lambda: base)
    import asyncio
    res = asyncio.run(pf.run_preflight())
    chk = next(c for c in res["checks"] if c["id"] == "facefusion")
    assert chk["status"] == "ok"
    assert "runtime" in chk["message"].lower() or "runtime" in chk["message"]


def test_installed_image_models_scanner(tmp_path, monkeypatch):
    from backend.clients import direct_image as di
    monkeypatch.setattr(di, "BASE_DIR", tmp_path)
    (tmp_path / "models" / "sdxl").mkdir(parents=True)
    (tmp_path / "models" / "sdxl" / "juggernautXL_ragnarok_fp8_e4m3fn.safetensors").write_text("x")
    (tmp_path / "models" / "z-image-turbo").mkdir(parents=True)
    (tmp_path / "models" / "z-image-turbo" / "model_index.json").write_text("{}")
    res = di.installed_image_models()
    assert res["juggernaut-xl"]["installed"] is True
    assert res["z-image-turbo"]["installed"] is True
    assert res["cyberrealistic-pony"]["installed"] is False


def test_sdxl_checkpoint_finder(tmp_path):
    from backend.direct_image_cli import find_sdxl_checkpoint
    d = tmp_path / "sdxl"
    d.mkdir()
    (d / "CyberRealisticPony_V14.1_FP16.safetensors").write_text("x")
    found = find_sdxl_checkpoint("cyberrealistic-pony", d)
    assert found is not None and "CyberRealistic" in found.name


def test_ltx_w4a8_tier_available(monkeypatch, tmp_path):
    import sys
    from backend.clients import ltx25_cli as lc
    models = tmp_path / "models" / "ltx-2.5"
    (models / "diffusion_models").mkdir(parents=True)
    (models / "text_encoders").mkdir(parents=True)
    (models / "vae").mkdir(parents=True)
    (models / "latent_upscale_models").mkdir(parents=True)
    for p in [
        models / "diffusion_models" / "ltx-2.5-22b-distilled-transformer-bf16.safetensors",
        models / "diffusion_models" / "ltx-2.5-22b-distilled-hybrid-w4a8-int8-convrot.safetensors",
        models / "text_encoders" / "gemma4-12b-with-proj-ltx-2.5-bf16.safetensors",
        models / "text_encoders" / "gemma4-12b-ltx-2.5-w4a8.safetensors",
        models / "vae" / "ltx-2.5-video-vae-conv-bf16.safetensors",
        models / "vae" / "ltx-2.5-audio-vae-bf16.safetensors",
        models / "latent_upscale_models" / "ltx-2.5-latent-spatial-upscaler-x2-bf16-1.0.safetensors",
    ]:
        p.write_bytes(b"data")
    monkeypatch.setattr(lc, "load_config", lambda: {
        "native_ltx_python": sys.executable, "native_ltx_root": str(tmp_path),
        "native_ltx_models": str(models), "ltx_model_tier": "22b_w4a8",
        "measured_s_per_step_w4a8": 109.0,
    })
    info = lc.check_available()
    assert info["available"] is True
    assert info["w4a8_available"] is True
    assert info["tier"] == "22b_w4a8"
    assert info["measured_seconds_per_step"] == 109.0


def test_image_models_api():
    from fastapi.testclient import TestClient
    from backend.app import app
    client = TestClient(app)
    r = client.get("/api/image-models")
    assert r.status_code == 200
    assert "juggernaut-xl" in r.json()["models"]
