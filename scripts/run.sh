#!/usr/bin/env bash
ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
cd "$ROOT"
if [ -d .venv ]; then
  source .venv/bin/activate
fi
if [ -f .env ]; then
  set -a; source .env; set +a
fi
python run.py "$@"
