#!/usr/bin/env bash
set -euo pipefail
ROOT="$(cd "$(dirname "$0")" && pwd)"
DEST="${1:-$HOME/Desktop}"
STAMP="$(date +%Y%m%d_%H%M%S)"
OUT="$DEST/AURELIS_GLOBAL_SUITE_BACKUP_${STAMP}.zip"
(cd "$(dirname "$ROOT")" && zip -r "$OUT" "$(basename "$ROOT")" -x "*.venv/*" "*/__pycache__/*" "*.env" "*/.DS_Store")
echo "Sauvegarde créée : $OUT"
