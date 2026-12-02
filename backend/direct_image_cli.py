"""Standalone direct AI image generator — no ComfyUI required.
Supports FLUX, local SDXL checkpoints (Juggernaut XL, CyberRealistic Pony, RealVisXL),
and Z-Image Turbo on your GPU.
"""
from __future__ import annotations
import argparse
import sys
from pathlib import Path

MODEL_IDS = {
    "flux-schnell": "black-forest-labs/FLUX.1-schnell",
    "sdxl-turbo": "stabilityai/sdxl-turbo",
    "sdxl-base": "stabilityai/stable-diffusion-xl-base-1.0",
    "z-image-turbo": "Tongyi-MAI/Z-Image-Turbo",
    "juggernaut-xl": None,
    "cyberrealistic-pony": None,
    "realvisxl": None,
}
SDXL_CKPT_NAMES = {
    "juggernaut-xl": ("juggernaut",),
    "cyberrealistic-pony": ("cyberrealistic", "pony"),
    "realvisxl": ("realvisxl",),
}
DEFAULT_STEPS = {"flux-schnell": 4, "sdxl-turbo": 1, "sdxl-base": 25, "z-image-turbo": 4, "juggernaut-xl": 30, "cyberrealistic-pony": 30, "realvisxl": 30}


def find_sdxl_checkpoint(name_key: str, sdxl_dir: Path | None) -> Path | None:
    subs = SDXL_CKPT_NAMES.get(name_key, (name_key,))
    if sdxl_dir and sdxl_dir.exists():
        for f in sdxl_dir.iterdir():
            if f.suffix.lower() == ".safetensors" and all(s in f.name.lower() for s in subs):
                return f
    return None


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--prompt", required=True)
    ap.add_argument("--negative-prompt", default="")
    ap.add_argument("--output", required=True)
    ap.add_argument("--model", default="flux-schnell")
    ap.add_argument("--width", type=int, default=1280)
    ap.add_argument("--height", type=int, default=720)
    ap.add_argument("--steps", type=int, default=None)
    ap.add_argument("--guidance", type=float, default=None)
    ap.add_argument("--seed", type=int, default=None)
    args = ap.parse_args()

    import torch
    device = "cuda" if torch.cuda.is_available() else "cpu"
    try:
        from diffusers import DiffusionPipeline
    except ImportError:
        print("ERROR: diffusers not installed. Run: pip install diffusers accelerate transformers", file=sys.stderr)
        sys.exit(2)

    mid = MODEL_IDS.get(args.model, args.model)
    steps = args.steps if args.steps is not None else DEFAULT_STEPS.get(args.model, 25)

    base = Path(__file__).resolve().parent.parent
    sdxl_dir = base / "models" / "sdxl"
    ckpt = find_sdxl_checkpoint(args.model, sdxl_dir) if args.model in SDXL_CKPT_NAMES else None

    # SDXL checkpoint (.safetensors)
    if ckpt or args.model.startswith("sdxl-checkpoint:"):
        path = ckpt or Path(args.model.split("sdxl-checkpoint:", 1)[1])
        from diffusers import StableDiffusionXLPipeline
        dtype = torch.float16 if device == "cuda" else torch.float32
        pipe = StableDiffusionXLPipeline.from_single_file(str(path), torch_dtype=dtype, use_safetensors=True)
        is_sdxl = True
    elif args.model in ("sdxl-turbo", "sdxl-base"):
        from diffusers import AutoPipelineForText2Image
        pipe = AutoPipelineForText2Image.from_pretrained(
            mid, torch_dtype=torch.float16 if device == "cuda" else torch.float32, variant="fp16")
        is_sdxl = True
    elif args.model == "z-image-turbo":
        local = base / "models" / "z-image-turbo"
        src = str(local) if (local / "model_index.json").exists() else mid
        pipe = DiffusionPipeline.from_pretrained(src, torch_dtype=torch.bfloat16 if device == "cuda" else torch.float32)
        is_sdxl = False
    else:
        pipe = DiffusionPipeline.from_pretrained(
            mid, torch_dtype=torch.bfloat16 if device == "cuda" else torch.float32)
        is_sdxl = False

    pipe = pipe.to(device)
    for fn in ("enable_attention_slicing", "enable_model_cpu_offload"):
        try:
            getattr(pipe, fn)()
        except Exception:
            pass

    gen = torch.Generator(device=device)
    if args.seed is not None:
        gen.manual_seed(args.seed)
    kwargs = dict(prompt=args.prompt, width=args.width, height=args.height,
                  num_inference_steps=steps, generator=gen)
    if is_sdxl:
        kwargs["guidance_scale"] = args.guidance if args.guidance is not None else 6.0
        if args.negative_prompt:
            kwargs["negative_prompt"] = args.negative_prompt
    result = pipe(**kwargs)
    image = result.images[0]
    out = Path(args.output)
    out.parent.mkdir(parents=True, exist_ok=True)
    image.save(out)
    print(f"SAVED {out}")


if __name__ == "__main__":
    main()
