# JimVids — Local Faceless-Video Factory

> One topic. A full YouTube long-form video + 6 vertical Shorts. Runs entirely on your machine.

**JimVids** is a local web application built for an NVIDIA RTX 3090 that automates the end-to-end production of faceless YouTube content: research → script → voice → character anchor → LTX 2.5 video rendering → review & reroll → title card & thumbnail → captions → long-form stitch with ducked music → 6 intentional 9:16 Shorts → packaged export.

Everything is orchestrated from a creative-studio-style dark dashboard — no separate tool juggling, no Gradio/Streamlit.

---

## Highlights

- **Queue-based, fully resumable architecture** — job state is snapshotted after every stage; crashes, restarts, and OOMs resume cleanly with one click.
- **Strict GPU sequencing** — Qwen LLM calls and video renders never collide (shared GPU mutex). ComfyUI models are explicitly unloaded and memory freed between every render.
- **12-second clip rule** — scripts enforce ~8–11s scenes; narration longer than 12s is auto-split into consecutive visual scenes.
- **Human-in-the-loop script review** — the pipeline automatically pauses after the script stage so you can review, edit narration/visual prompts, see factual sources, and only render what you approved.
- **Single-scene rerolls** — "Reroll this clip" re-renders only that scene with optional prompt tweaks, leaving approved scenes untouched, then invalidates downstream stitch/shorts so they re-run cleanly.
- **Wait-and-approve scene gate** — by default the pipeline renders every clip, then pauses before the title stage so you can preview clips and approve only the scenes you want stitched. Prefer hands-off overnight renders? Check *Auto-approve scenes for assembly* on the create form (or toggle it mid-job), and everything stitches automatically.
- **Batch scene actions** — select multiple scenes with checkboxes to approve, unapprove, or sequential-reroll them in one click.
- **AI prompt helper** — enhancer chips, negative-prompt preset dropdowns, and LTX 2.5 prompting guidance built into each scene's visual-prompt editor.
- **LTX 2.5 Image-to-Video consistency** — a reusable Character Anchor Image is generated once (or uploaded) and fed into every scene's I2V render for character consistency.
- **6 intentional vertical Shorts** — Qwen picks the 6 best standalone hooks and JimVids produces 9:16 videos with hook captions and blurred-backdrop framing (no random crop).
- **Export package** — long MP4, 6 Shorts, word-timed SRTs, intro card PNG, clickable YouTube thumbnail, title/description copy, manifest JSON, and a one-click zip download.
- **Preflight checks** — storage, installed models, API credentials, and workflow compatibility validated upfront.
- **Timeframe-driven script lengths** — pick your target duration (15s / 30s / 45s / 1 min shorts, or 2 / 5 / 8 / 10 / 15 / 20 minute long-form) before clicking Generate; Qwen automatically sizes the script to match.
- **Chapter mode for long videos** — videos 8 minutes and longer are written in chapters by the AI (outline → per-chapter scenes with continuity context), keeping the script coherent and factual end-to-end. Collapsible chapter cards, chapter word counts, and a color-coded chapter roadmap are exposed in Script Review.
- **Instant feedback & entertaining loaders** — every action confirms immediately with toast messages and spinners; rendering channel cards show rotating micro-copy so you always know what JimVids is doing.

---

## Requirements

| Component | Required | Notes |
|---|---|---|
| GPU | NVIDIA RTX 3090 (24GB) or similar | Ampere+ recommended |
| OS | Windows 10/11 or Linux | both fully supported |
| Python | 3.11 – 3.12 | 3.12 recommended |
| FFmpeg | 6.x on `PATH` | `winget install Gyan.FFmpeg` / `apt install ffmpeg` |
| ComfyUI | 0.2+ | already installed and running per your setup |
| LTX 2.5 models | installed in ComfyUI | see [WORKFLOW_SETUP.md](WORKFLOW_SETUP.md) |
| Local LLM | Ollama / LM Studio / vLLM | any OpenAI-compatible Qwen server |
| ElevenLabs | API key | free tier works; subscription recommended |

> **No GPU at the moment?** JimVids includes a first-class **mock/simulation mode** that generates real MP4/MP3/SRT/PNG assets without any GPU or API keys, so you can test the full UI flow immediately.

---

## Installation

### Windows (PowerShell)

```powershell
git clone <this-repo> jimvids
cd jimvids
powershell -ExecutionPolicy Bypass -File scripts\install.ps1
```

### Linux / macOS

```bash
git clone <this-repo> jimvids
cd jimvids
./scripts/install.sh
```

The installer creates a `.venv`, installs Python dependencies, pre-seeds `.env`, and builds the frontend. Node 18+ is required only once to build the dashboard (pre-built assets are included in `frontend/dist/`).

---

## Quickstart

**1. Copy the env file and fill in your ElevenLabs key:**

```bash
cp .env.example .env          # on Windows: copy .env.example .env
```

Edit `.env`:

```env
COMFYUI_URL=http://127.0.0.1:8188
LLM_API_BASE=http://127.0.0.1:11434/v1
LLM_MODEL=qwen2.5:14b-instruct
ELEVENLABS_API_KEY=your_key_here
ELEVENLABS_VOICE_ID=21m00Tcm4TlvDq8ikWAM
```

**2. Start your local services:**

- ComfyUI: running on `http://127.0.0.1:8188` (default)
- Local Qwen (e.g. Ollama):

  ```bash
  ollama serve
  ollama run qwen2.5:14b-instruct
  ```

**3. Launch JimVids:**

```bash
./scripts/run.sh                # Linux
# or (Windows):
powershell -ExecutionPolicy Bypass -File scripts\run.ps1
# or direct:
python run.py
```

Open **http://127.0.0.1:8000** in your browser. API docs live at **http://127.0.0.1:8000/docs**.

**Sign-in (first run):** A default `admin` account is created on first launch. Its password is shown in the terminal and saved to `auth_credentials.json` (git-ignored). Sign in from the **Sign in** button in the navbar, then change the password from your account menu. Toggle sign-in in Settings anytime.

**4. Make your first video:**

1. Enter a topic (e.g. *"Why we procrastinate — the neuroscience explained"*)
2. Pick a style preset (Cinematic, Clean Doc, Neon Noir, Vintage Storybook)
3. Click **Generate Video**
4. Review the script, edit if you want, click **Approve script & render**
5. Preview scene clips when the review gate pauses, approve the scenes you want (or use batch approve), reroll any you don't like, then click **Assemble approved scenes** — or check *Auto-approve scenes for assembly* on the form for hands-off overnight renders
6. Download the export zip with your long video, 6 Shorts, captions, and thumbnails

---

## Pipeline (11 stages)

```
[1. Scout]      yt-dlp pulls top niche videos for reference
     ↓
[2. Script]     Local Qwen writes hook + <=11s scenes + factual sources
     ↓          → PIPELINE PAUSES for your review/edit/approval
[3. Voice]      ElevenLabs per-scene narration MP3s
     ↓
[4. Character]  Reusable Character Anchor Image generated/loaded + style preset saved
     ↓
[5. Visuals]    ComfyUI + LTX 2.5 I2V clips (<=12s, GPU clear between renders)
     ↓
[6. Review]     Clips synced to audio with "Reroll this clip" per scene
     ↓
[7. Title]      Still title card (+5s animated intro) + separate YouTube thumbnail
     ↓
[8. Captions]   Word-level timing → SRT + styled ASS subtitles (editable)
     ↓
[9. Stitch]     intro.mp4 + scenes → long.mp4 with ducked music (-22dB) + burned captions
     ↓
[10. Shorts]    Qwen picks 6 hooks → 6 intentional 9:16 vertical Shorts
     ↓
[11. Export]    Export folder + jimvids_<id>.zip with manifest
```

---

## Dashboard screenshots

| Create — timeframe selector (15s–20min) | Chapter mode explainer (8m+) |
|---|---|
| ![timeframes](docs/screenshots/create_timeframes.webp) | ![chapter mode](docs/screenshots/create_chapter_mode.webp) |

| Chapter roadmap & Script Review | Collapsible chapter cards |
|---|---|
| ![chapter review](docs/screenshots/job_chapters_review.webp) | ![collapsed chapters](docs/screenshots/job_chapters_collapsed.webp) |

| Entertaining loaders while rendering | Completed chaptered job |
|---|---|
| ![fun loaders](docs/screenshots/job_rendering_funloader.webp) | ![completed job](docs/screenshots/job_chaptered_complete.webp) |

| 30 scene clips with play/reroll controls | Export package with CHAPTERS metadata |
|---|---|
| ![scene clips](docs/screenshots/scenes_chaptered_done.webp) | ![export](docs/screenshots/export_with_chapters.webp) |

| Scene-review gate banner (wait-and-approve) | Batch select action bar |
|---|---|
| ![scene gate](docs/screenshots/scene_gate_banner.webp) | ![batch bar](docs/screenshots/batch_select_bar.webp) |

| Scenes approved (emerald badges) | AI prompt helper in visual-prompt editor |
|---|---|
| ![scenes approved](docs/screenshots/scenes_approved.webp) | ![ai prompt helper](docs/screenshots/ai_prompt_helper.webp) |

| Final assembly running | Completed job with video player |
|---|---|
| ![assembling](docs/screenshots/assembling.webp) | ![completed player](docs/screenshots/job_completed_player.webp) |

| Job history (status pills, resume/delete) | |
|---|---|
| ![history](docs/screenshots/history_four_jobs.webp) | |

| Private sign-in modal (mascot branded) | Signed-in navbar user pill |
|---|---|
| ![login modal](docs/screenshots/login_modal.webp) | ![logged in nav](docs/screenshots/logged_in_nav.webp) |

| jimvids.com landing — hero + mascot | Landing — real demo reel |
|---|---|
| ![landing hero](docs/screenshots/landing_hero.webp) | ![landing demo](docs/screenshots/landing_demo.webp) |

| Landing — 11-stage conveyor & decisions | Landing — install + FAQ + footer |
|---|---|
| ![landing features](docs/screenshots/landing_features.webp) | ![landing footer](docs/screenshots/landing_footer.webp) |

---

## Simulation / Mock mode

Run the entire app offline without a GPU — every stage returns real artifacts (valid MP4 preview slides, real audio, valid SRTs, cards) so the full UI, review gates, reroll, pause/resume, and export can be tested:

```bash
python run.py --mock        # simulation mode (no GPU)
python run.py --no-mock     # real rendering mode (clears any stored mock preference)
```

On Windows with the launcher script:

```powershell
powershell -ExecutionPolicy Bypass -File scripts\run.ps1 -Args --no-mock
```

You can also flip the toggle in **Settings → Simulation card**, where the mode persists immediately without a second Save click, or click **Turn OFF for real renders** inside the amber banner on the Create page. The launcher prints a loud `SIMULATION` tag when simulation is active so you never guess.

---

## Connecting YOUR ComfyUI workflow

JimVids ships three workflow templates under `backend/comfy_workflows/`:

- `ltx_i2v.json` — LTX 2.5 Image-to-Video (preferred)
- `ltx_t2v.json` — LTX 2.5 Text-to-Video fallback
- `flux_image.json` — SDXL/Flux image generation for the character anchor & title cards

If your ComfyUI installation uses different node names, open your working workflow in ComfyUI, **enable Dev mode**, click **Save (API format)**, replace placeholder fields with the template tokens listed in [WORKFLOW_SETUP.md](WORKFLOW_SETUP.md), and swap the file. The dashboard's **Preflight** button validates your templates against your live ComfyUI node catalogue.

---

## Branding & mascot
All branding assets live in `assets/branding/`:
- `mascot_athletic.png` — muscular cartoon mascot edition (used on the landing page)
- `mascot_jimmy.png` / `mascot_cowboy.png` — creator likeness & western editions
- `logo_jimmy.png` — app logo icon with headphones, used in navbar and landing page
- `hero_illustration.png` — studio hero artwork

## jimvids.com — marketing landing page
A self-contained, eye-catching landing page with embedded real video demos, the 11-stage conveyor visual, decision cards, FAQ, waitlist form, and a mascot Easter egg sits at `landing/index.html` and is served live at **http://127.0.0.1:8000/landing/**. Its asset folder `landing/assets/` is portable — deploy it standalone to **Vercel** or **Cloudflare Pages** pointing `jimvids.com` at it (see [LANDING_DEPLOY.md](LANDING_DEPLOY.md)).

## Remote access — app.jimvids.com
Run a free [Cloudflare Tunnel](https://developers.cloudflare.com/cloudflare-one/connections/connect-networks/) on the machine hosting JimVids and route `app.jimvids.com` to `http://localhost:8000`. Keep `auth_required: true` (the default) so all mutating actions require sign-in, queue jobs from your phone, and let the RTX 3090 at home do the rendering overnight.

## Authentication reference
- Sign-in is **on by default**; toggle it in Settings (`auth_required: true/false`)
- PBKDF2-HMAC-SHA256 password hashing (100,000 rounds), HMAC-SHA256 signed sessions, bearer token + HTTP-only cookie support
- Defaults: username `admin`, password generated into `auth_credentials.json`
- `auth_credentials.json`, `.session_secret`, and `config.json` are git-ignored

## Configuration reference

Settings can be edited live in the dashboard (gear icon) — no JSON editing required — and persist in `jimvids_config.json`:

| Key | Default | Description |
|---|---|---|
| `comfyui_url` | `http://127.0.0.1:8188` | ComfyUI base URL |
| `llm_api_base` | `http://127.0.0.1:11434/v1` | Local LLM endpoint |
| `llm_model` | `qwen2.5:14b-instruct` | Model name |
| `elevenlabs_api_key` | `""` | ElevenLabs key |
| `elevenlabs_voice_id` | `21m00Tcm4TlvDq8ikWAM` | Default narrator voice |
| `max_clip_seconds` | `12.0` | Enforced max clip length |
| `target_scene_speech_seconds` | `10.5` | Target speech per scene |
| `vram_headroom_gb` | `4.0` | Free-VRAM guard before renders |
| `music_duck_db` | `-22` | Music volume under voice |

---

## Architecture

- **Backend**: FastAPI (async REST + WebSockets + media static mounting), SQLite WAL storage, per-stage snapshot persistence, GPU mutex.
- **Frontend**: React 18 + TypeScript + Vite + Tailwind CSS, dark "creative studio" design, real-time WebSocket job/GPU updates, video players, editable script reviewer, presets manager.
- **Processing**: FFmpeg (video concat, music ducking, ASS subtitle burning, 9:16 vertical crop with blurred backdrop, Ken-Burns animations), yt-dlp, faster-whisper/word-alignment fallback.

---

## Running the tests

```bash
JIMVIDS_MOCK=1 pytest -v backend/tests/ -W ignore
```

The test suite covers: full 11-stage pipeline end-to-end, the 12-second rule, script review gating, crash recovery, single-scene reroll isolation, GPU mutex serialization, concat with audio-less clips, and all API endpoints.

---

## License & safety

MIT. Generated content should comply with the terms of your LLM/TTS/media providers. All processing stays local unless you use the ElevenLabs API or yt-dlp.
