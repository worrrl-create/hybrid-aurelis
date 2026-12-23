#!/usr/bin/env bash
set -euo pipefail
ROOT="$(cd "$(dirname "$0")/.." && pwd)"
DEST="${1:-$HOME/Desktop}"
STAMP="$(date +%Y%m%d_%H%M%S)"
OUT="$DEST/AURELIS_V8_BACKUP_${STAMP}.tar.gz"
tar -czf "$OUT" -C "$(dirname "$ROOT")" "$(basename "$ROOT")" --exclude=".venv" --exclude="__pycache__" --exclude=".env"
echo "Sauvegarde créée : $OUT"
