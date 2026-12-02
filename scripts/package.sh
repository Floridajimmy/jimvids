#!/usr/bin/env bash
# Package a JimVids release zip from the jimvids repo root.
# Usage: scripts/package.sh [OUTPUT_ZIP]
set -euo pipefail
REPO="$(cd "$(dirname "$0")/.." && pwd)"
OUT="${1:-/home/ubuntu/jimvids_v0.3.0.zip}"
NAME="jimvids"

WORKDIR="$(mktemp -d)"
trap 'rm -rf "$WORKDIR"' EXIT

echo "==> Staging clean tree..."
# Use git archive for a reproducible snapshot of committed files
git -C "$REPO" archive --format=tar --prefix="$NAME/" HEAD | tar -x -C "$WORKDIR"

# Overlay untracked build artifacts that must ship
if [ -d "$REPO/frontend/dist" ]; then
  mkdir -p "$WORKDIR/$NAME/frontend/dist"
  cp -a "$REPO/frontend/dist/." "$WORKDIR/$NAME/frontend/dist/"
  echo "    + included pre-built frontend/dist"
fi

# Safety exclusions
rm -rf "$WORKDIR/$NAME/.git" "$WORKDIR/$NAME/node_modules" 2>/dev/null || true
find "$WORKDIR/$NAME" -type d \( -name "__pycache__" -o -name ".venv" -o -name "jobs" \) -exec rm -rf {} + 2>/dev/null || true
rm -f "$WORKDIR/$NAME/auth_credentials.json" "$WORKDIR/$NAME/jimvids_config.json" "$WORKDIR/$NAME/.env" "$WORKDIR/$NAME/docs/RUNPOD_KNOWLEDGE.md" 2>/dev/null || true
find "$WORKDIR/$NAME" -name "*.pyc" -delete 2>/dev/null || true

echo "==> Creating $OUT ..."
rm -f "$OUT"
(cd "$WORKDIR" && zip -rq "$OUT" "$NAME")
echo "==> Done: $(ls -lh "$OUT" | awk '{print $5, $9}')"
