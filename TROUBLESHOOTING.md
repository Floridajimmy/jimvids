# Troubleshooting

## Mock / Simulation mode won't turn OFF

If you click the toggle but the app stays in simulation mode, the fastest fix is to stop the server (Ctrl+C) and relaunch with `--no-mock`:

```powershell
powershell -ExecutionPolicy Bypass -File scripts\run.ps1 -Args --no-mock
```

Watch the terminal at startup — the **Mock mode** line must say `False` (no `SIMULATION` tag). Other ways to ensure it:

1. **In the UI**: open **Settings** → look for the Simulation card → click **Turn OFF (real renders)**. A green "Saved" toast confirms it. If you see a red error instead, your login token expired — log out and back in, then retry.
2. **From the create page**: click **Turn OFF for real renders** inside the amber banner at the top of the form. The banner disappears immediately once the backend confirms the change.
3. **Check your `.env`**: make sure `JIMVIDS_MOCK=0` (or remove the line). A value of `1` forces simulation back on at every launch.
4. **Edit config directly** (PowerShell, app folder):
   ```powershell
   $c = Get-Content jimvids_config.json | ConvertFrom-Json; $c.mock_mode = $false; $c | ConvertTo-Json -Depth 6 | Set-Content jimvids_config.json
   ```
5. If after that you still see the amber banner, do a **hard refresh (Ctrl+Shift+R)** so the browser loads the new files.

## Preflight says "ComfyUI reachable: ERROR"

1. Check that ComfyUI is running and listening on all interfaces:
   ```bash
   python main.py --listen 0.0.0.0 --port 8188
   ```
2. Verify the URL in **Settings → ComfyUI Server URL** (default `http://127.0.0.1:8188`).
3. If ComfyUI runs inside WSL2 or Docker, use `http://<host-ip>:8188` or `host.docker.internal`.

## Preflight says "Local Qwen LLM endpoint: WARN"

1. Start your local model server:
   - **Ollama**: `ollama serve` → in a second terminal: `ollama run qwen2.5:14b-instruct`
   - **LM Studio**: start the local server on port `1234` and set **Settings → LLM API base** to `http://127.0.0.1:1234/v1`
   - **vLLM**: `python -m vllm.entrypoints.openai.api_server --model Qwen/Qwen2.5-14B-Instruct --port 8000`
2. In JimVids Settings, pick the installed model from the dropdown. Until connected, **mock scripts** are used automatically so you're never blocked.

## ElevenLabs errors (401 / credit exhaustion)

- Paste the key in **Settings → ElevenLabs API Key** or set `ELEVENLABS_API_KEY` in `.env`.
- If credits are exhausted, JimVids falls back to mock audio and logs a warning.

## CUDA out of memory during rendering

JimVids enforces GPU rules to avoid this, but if you still see OOM:
1. Hit **Clear GPU memory** in the top navbar (or call `POST /api/gpu/clear`).
2. Close other GPU workloads (web browser tabs using GPU, extra ComfyUI workflows).
3. In **Settings**, raise *VRAM headroom guard* to `6 GB` and lower *LTX steps* to `20`.
4. Reroll failed scenes individually — the pipeline resumes without restarting.

## "No clips longer than 12 seconds" violation

- Scene clips carry a `(<=12s ✓)` compliance badge. The script stage enforces ~8–11s scenes and auto-splits anything longer. If you hand-edit a scene past ~28 words it will be flagged in amber and auto-split on save.

## FFmpeg not found

- **Windows**: `winget install Gyan.FFmpeg`, then restart your terminal so `ffmpeg` is on `PATH`.
- **Linux**: `sudo apt install ffmpeg`

## A job crashed or the machine rebooted

- JimVids saves job state after every stage.
- Open **History** → click **resume** on the paused job.
- After an unexpected crash, interrupted `running` jobs are auto-marked `paused` on next start so you can resume them with one click.

## Live logs look stuck

- Large renders can take 30–120s per clip — the progress bar and log tail update via WebSocket.
- Click **Live Logs** at the bottom of the job page for raw stage messages.

## Chapter-mode long videos (8–20 minutes)
- **Script generation takes longer** — chapter mode makes one Qwen call for the outline plus one call per chapter (~30–90 seconds total); progress messages show Chapter X/Y. If your local model is slow, raise **LLM timeout** in Settings.
- **Render time scales linearly with scenes** — an 8-minute video (~46 scenes) renders sequentially for 2.5–4 hours on an RTX 3090. You can pause anytime and resume later.
- **CPU-heavy stitching & captions** — stitching and subtitle-burning for 30+ clips can take 2–5 minutes on the CPU. This is normal; the pipeline logs progress every few seconds.
- **Shorts are always 6** — regardless of video length, Qwen picks the 6 best standalone hooks across the whole video for the vertical Shorts.
- **Want a different duration later?** Edit scenes in Script Review, or create a new job — scripts re-size automatically per duration.

## The pipeline paused after rendering all clips (scene-review gate)
- **Normal behavior**: with scene approval required (the default), JimVids renders every clip and then pauses before the title stage so you can review them.
- Tick **Approve** on the scenes you want (or use batch approve in the scene clips section), then click **Assemble approved scenes (X/Y) →** in the banner.
- Want fully automatic stitching? Check *Auto-approve scenes for assembly* on the create form next time, or toggle it mid-job from the job page's mode row.
- If you click Assemble with zero scenes approved, JimVids falls back to stitching all scenes so you never lose work.

## Sign-in / password recovery
- **Forgot the password?** Open `auth_credentials.json` in the app folder — the initial auto-generated password is kept there until you change it.
- **Still locked out?** Reset the admin password by running:
  ```bash
  python -c "from backend import auth, database as db; db.init_db(); import asyncio; print(asyncio.run(auth.reset_password('admin', 'YOUR_NEW_PASSWORD')))"
  ```
- **Prefer no sign-in?** Edit `jimvids_config.json` → set `"auth_required": false`, restart the app.

## Landing page images don't load
Always visit **http://127.0.0.1:8000/landing/** (with trailing slash) — relative asset paths resolve against `/landing/assets/`. Visiting `/landing` without the slash redirects automatically, but some clients drop query params.

## Cloudflare Tunnel won't connect (app.jimvids.com)
1. Verify JimVids itself is running: `curl http://127.0.0.1:8000/api/preflight` returns JSON
2. Test tunnel locally: `cloudflared tunnel run <id>` and watch its output for DNS/CNAME hints
3. Check the DNS record exists: `dig +short app.jimvids.com` should return `*.cfargotunnel.com`
4. If you see ERR_TOO_MANY_REDIRECTS, set Cloudflare SSL/TLS mode to **Full (strict)** for your zone.

### "Rendering is taking too long" — what to do

1. **Verify your render format first.** The format tiles on the **New Video** page decide the render engine:
   - **Slideshow + audio** renders one image per scene (~5–15 seconds each) → a 2-scene video finishes in **2–3 minutes**.
   - **Cartoon series / Cinematic explainer** runs the full LTX 2.5 video AI on your GPU (~8 minutes per clip with CPU offload, vs ~28 minutes without).
   If you accidentally selected a video format, you can cancel (top-right of job page) and recreate with Slideshow.

2. **Native LTX speed is calibrated from measurements.** As of this build, JimVids passes the verified AiVidHub winning flags (`--offload cpu --max-batch-size 1`) and the 1024×576 winning profile. These flags prevent CUDA memory swapping and are the reason AiVidHub ran much faster than a bare CLI run. Your next render's actual step time will be reflected in live ETAs.

3. **Cloud speed option.** Set your RunPod API key in Settings — scenes render in 2–4 minutes on cloud A100s for ~$0.02 each. Local or RunPod can be chosen per scene or globally.
### The ETA countdown timer looks off
- **Warmup phase (~30–90 seconds):** before denoising begins (loading the 22B transformer into VRAM and encoding your prompt), the timer shows a calibrated estimate. It recalibrates automatically once the first denoise step finishes, and every completed scene makes future ETAs more accurate.
- **Flicker-free countdown:** the browser now smoothly counts down every second without snapping between different numbers.
### Producing videos without the 6 Shorts
- **Per video:** uncheck **Include 6 vertical Shorts** in the options row when creating a new video.
- **Always off:** Settings → Default Workflow → uncheck **Generate vertical Shorts by default**.
- **Shorts-only format:** the checkbox stays required because that format's entire purpose is to produce only Shorts.

### The intro scene doesn't look cinematic enough

Two ways to steer it:

1. **Pick an intro style preset** on the Create page — *Epic Cinematic* (slow push-in, movie-poster composition), *Bold Minimal* (type-focused), *Documentary Hook* (grounded establishing wide), or *Comic Splash*.
2. **Type a custom intro prompt** in the *Cinematic intro scene* box — describe the opening shot in your own words (e.g. *"A stormy ocean at dawn, a 17th-century galleon sailing into a blood-red sunrise"*). The LLM will write the hook narration and scene-1 visual prompt to match it, and the title-card artwork will use the same hero concept.

