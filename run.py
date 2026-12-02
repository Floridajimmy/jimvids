"""Single-command JimVids launcher."""
from __future__ import annotations

import argparse
import os
import sys
import webbrowser
from pathlib import Path

BASE = Path(__file__).resolve().parent
os.chdir(BASE)

BANNER = r"""
          ██╗██╗███╗   ███╗██╗   ██╗██╗██████╗ ███████╗
          ██║██║████╗ ████║██║   ██║██║██╔══██╗██╔════╝
          ██║██║██╔████╔██║██║   ██║██║██║  ██║███████╗
     ██╗  ██║██║██║╚██╔╝██║╚██╗ ██╔╝██║██║  ██║╚════██║
     ╚█████╔╝██║██║ ╚═╝ ██║ ╚████╔╝ ██║██████╔╝███████║
      ╚════╝ ╚═╝╚═╝     ╚═╝  ╚═══╝  ╚═╝╚═════╝ ╚══════╝
       Local Faceless-Video Factory • ComfyUI + LTX 2.5 + Qwen + ElevenLabs
"""


def main():
    parser = argparse.ArgumentParser(description="JimVids local video factory")
    parser.add_argument("--mock", action="store_true", help="Force mock/simulation mode (no GPU needed)")
    parser.add_argument("--no-mock", "--real", action="store_true", dest="real", help="Force real rendering mode (clears any stored mock preference)")
    parser.add_argument("--host", default=None)
    parser.add_argument("--port", type=int, default=None)
    parser.add_argument("--reload", action="store_true", help="Auto-reload on code change")
    parser.add_argument("--no-browser", action="store_true")
    # Filter empty-string arguments PowerShell splats when no flags are given
    argv = [a for a in sys.argv[1:] if a.strip()]
    args = parser.parse_args(argv)

    from backend.config import load_config, save_config

    if args.real:
        save_config({"mock_mode": False})
    elif args.mock:
        save_config({"mock_mode": True})

    cfg = load_config()
    host = args.host or cfg.get("host", "0.0.0.0")
    port = args.port or cfg.get("port", 8000)

    print(BANNER)
    print(f"  Dashboard:     http://127.0.0.1:{port}")
    print(f"  API docs:      http://127.0.0.1:{port}/docs")
    print(f"  ComfyUI:       {cfg['comfyui_url']}")
    print(f"  Local LLM:     {cfg['llm_api_base']} ({cfg['llm_model']})")
    print(f"  ElevenLabs:    {'configured' if cfg.get('elevenlabs_api_key') else 'NOT SET (mock audio)'}")
    print(f"  Mock mode:     {cfg.get('mock_mode', False)} {'<-- SIMULATION (turn off in Settings or pass --no-mock)' if cfg.get('mock_mode') else ''}")
    print()

    if not args.no_browser and sys.stdout.isatty():
        try:
            webbrowser.open(f"http://127.0.0.1:{port}")
        except Exception:
            pass

    import uvicorn

    uvicorn.run("backend.app:app", host=host, port=port, reload=args.reload)


if __name__ == "__main__":
    main()
