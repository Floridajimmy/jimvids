# ComfyUI Workflow Templates

JimVids ships with three parameterizable workflow templates:

| File | Purpose | Template variables |
|---|---|---|
| `ltx_i2v.json` | LTX 2.5 Image-to-Video (preferred) | `__PROMPT__`, `__NEGATIVE__`, `__IMAGE__`, `__WIDTH__`, `__HEIGHT__`, `__LENGTH__`, `__STEPS__`, `__FRAME_RATE__`, `__MOTION_BUCKET__`, `__FILENAME_PREFIX__` |
| `ltx_t2v.json` | LTX 2.5 Text-to-Video fallback | same without `__IMAGE__` |
| `flux_image.json` | SDXL/Flux character anchor + title cards | `__PROMPT__`, `__NEGATIVE__`, `__WIDTH__`, `__HEIGHT__`, `__FILENAME_PREFIX__` |

## How to use YOUR working ComfyUI workflow instead

1. Open your working LTX 2.5 workflow in ComfyUI GUI.
2. Enable **Save (API format)** in ComfyUI Settings (top-right gear -> `Enable Dev mode Options`).
3. Click **Save (API format)** and rename the file to replace `ltx_i2v.json` (or drop it as `ltx_i2v.user.json` — JimVids will prefer it).
4. In your exported JSON, replace the literal prompt text with `__PROMPT__`, the negative prompt with `__NEGATIVE__`, the input image filename with `__IMAGE__`, width/height/length with `__WIDTH__`/`__HEIGHT__`/`__LENGTH__`, steps with `__STEPS__`, frame rate with `__FRAME_RATE__`, and filename prefix with `__FILENAME_PREFIX__`.
5. Run the JimVids preflight check from the Settings page — it verifies all node classes exist in your ComfyUI.

## 12-second clip rule
JimVids enforces a maximum clip length of **12 seconds** (the script splits narration longer than that into multiple scenes). At 24 fps, 12 seconds is 288 frames; default scenes are ~8–11 seconds (192–264 frames), well within RTX 3090 VRAM limits.
