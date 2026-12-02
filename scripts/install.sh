#!/usr/bin/env bash
set -e
ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
cd "$ROOT"

echo "=== JimVids installer ==="
python3 -m venv .venv 2>/dev/null || true
if [ -d .venv ]; then
  source .venv/bin/activate
fi
pip install --upgrade pip
pip install -r requirements.txt

# Pre-seed config if none exists
if [ ! -f jimvids_config.json ] && [ -f .env.example ]; then
  cp .env.example .env 2>/dev/null || true
fi

# Build frontend if Node is available
if command -v node >/dev/null 2>&1; then
  echo "=== Building frontend ==="
  cd frontend
  npm install --no-fund --no-audit
  npm run build
  cd "$ROOT"
else
  echo "[WARN] Node.js not found — install Node 18+ to build the dashboard UI,"
  echo "       or run 'pip install -r requirements.txt' and use API-only mode."
fi

echo
echo "=== Done! Start JimVids with: ==="
echo "  ./scripts/run.sh            # normal mode"
echo "  ./scripts/run.sh --mock     # simulation mode (no GPU/APIs needed)"
