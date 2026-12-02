# Wiring Your Existing ComfyUI + LTX 2.5 Workflow to JimVids

JimVids talks to ComfyUI over its HTTP + WebSocket API. The three templates in `backend/comfy_workflows/` only need to be adjusted if your node class names differ.

---

## 1. Verify your ComfyUI is reachable

Start ComfyUI on default port:

```bash
cd /path/to/ComfyUI
python main.py --listen 0.0.0.0 --port 8188
```

Then in JimVids click **Preflight** (top-right shield) — the *"ComfyUI reachable"* check should turn green.

---

## 2. Check which LTX nodes you have

The built-in template uses ComfyUI's standard nodes:

| Node | Purpose |
|---|---|
| `LTXVLoader` | loads `ltx-video-2b-v0.9.safetensors` (or your LTX checkpoint) |
| `LTXVScheduler` | shift scheduler tuned for video diffusion |
| `LTXVConditioning` | sets frame rate + motion bucket |
| `SamplerCustom` + `KSamplerSelect` | sampler graph |
| `VAEDecode` | decodes latents to frames |
| `VHS_VideoCombine` | exports the MP4 clip |
| `LTXVEncode` + `LoadImage` | encodes your character anchor image (I2V only) |

Preflight checks these for you and lists any missing classes.

---

## 3. How to use YOUR working workflow instead

1. Open your working LTX 2.5 workflow in ComfyUI GUI (make sure it renders a test video successfully).
2. Go to **Settings** (gear top-right) → enable **"Enable Dev mode Options"**.
3. A **"Save (API format)"** button now appears in the menu. Click it.
4. Rename that JSON and place it at:
   - `backend/comfy_workflows/ltx_i2v.json` (for Image-to-Video), or
   - `backend/comfy_workflows/ltx_i2v.user.json` — JimVids prefers user variants automatically.
5. In your exported JSON, replace literals with these tokens:

| Token | Meaning |
|---|---|
| `"__PROMPT__"` | scene visual prompt + style suffix |
| `"__NEGATIVE__"` | negative prompt |
| `"__IMAGE__"` | uploaded character anchor filename |
| `"__WIDTH__"` | video width (`1280` default) |
| `"__HEIGHT__"` | video height (`720` default) |
| `"__LENGTH__"` | frames (`duration × fps`, computed per scene, never > 12s) |
| `"__FRAME_RATE__"` | fps (`24` default) |
| `"__STEPS__"` | inference steps (`25` default) |
| `"__MOTION_BUCKET__"` | motion bucket ID (`127` default) |
| `"__FILENAME_PREFIX__"` | output filename prefix |

6. Run **Preflight** again — it validates that every node class referenced in your template exists in your ComfyUI.

---

## 4. RTX 3090 tuning (24 GB)

- **Default render size**: 1280×720 @ 24 fps, clips up to 12s (~288 frames). Scenes are typically 8–11s.
- **VRAM rule**: ComfyUI models are unloaded via `POST /free` (`{"unload_models": true}`) between every render, and Qwen calls acquire the same GPU mutex — they **never run concurrently**.
- **If you hit OOM**: in JimVids Settings, raise the *VRAM headroom guard* to `6.0 GB`, lower *LTX steps* to `20`, or reduce scene speech targets so clips stay shorter.
- **Precision**: fp8/bf16 checkpoints use ~10–14 GB peak; the 24 GB buffer is plenty when models are unloaded between renders.

---

## 5. Fallback Text-to-Video

If you don't supply a character anchor, JimVids falls back to `backend/comfy_workflows/ltx_t2v.json`. It's identical to the I2V workflow except it uses `LTXVEmptyLatentVideo` instead of `LoadImage + LTXVEncode`. Replace it the same way if needed.
