# Community AI Stack — External Research & Model Inventory

Gathered 2026-11-09 from user recommendations (from an AI video/creative community):

## SDXL Realistic Checkpoints (uncensored image generation)
- **Juggernaut XL Ragnarok (FP8)** — https://huggingface.co/Kandoo/Juggernaut-XL-Ragnarok (~4.2 GB FP8), photorealism + realistic skin; installed to `models/sdxl/juggernautXL_ragnarok_fp8_e4m3fn.safetensors`
- **CyberRealistic Pony V14.1** — https://huggingface.co/cyberdelia/CyberRealisticPony (6.5 GB FP16), adult/nsfw ecosystem compatibility (Pony LoRAs); installed to `models/sdxl/CyberRealisticPony_V14.1_FP16.safetensors`
- **RealVisXL V5.0** — https://huggingface.co/SG161222/RealVisXL_V5.0 (6.5 GB FP16), general photoreal; installed to `models/sdxl/RealVisXL_V5.0_fp16.safetensors`

## Fast Image Model (Apache 2.0)
- **Z-Image Turbo 6B** — https://huggingface.co/Tongyi-MAI/Z-Image-Turbo (~18.2 GB complete snapshot), very fast uncensored stills (~25 s/image on 3090); installed to `models/z-image-turbo`

## Video Upgrade
- **Wan 2.2 TI2V-5B** — https://huggingface.co/Wan-AI/Wan2.2-TI2V-5B (31.5 GB complete snapshot); download already complete at `tools/WanGP/models/Wan2.2-TI2V-5B`
- **WanGP** — https://github.com/deepbeepmeep/WanGP (Gradio UI, Wan 2.2 browser testbed); cloned to `tools/WanGP`

## LTX-2.5 Fast Tier (INT8 quantized)
- **LTX-2.5 22B Distilled Hybrid W4A8-INT8 Transformer** — https://huggingface.co/jameriles/LTX-2.5-22B-Distilled-Hybrid-W4A8-INT8-ConvRot (15.9 GB)
- **Gemma4-12B text encoder W4A8** — (9.9 GB); installed to `D:\AiVidHub-LTX25-verify\LTX-2\models\ltx-2.5\`
- Measured benefit: ~1.95× speedup vs original BF16 (~109 s/step vs 212 s/step)

## Explicit User Exclusions
- **LTX 2.3** — user stated multiple times we are NOT using LTX 2.3; excluded from all stacks
