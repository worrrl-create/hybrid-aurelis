#!/usr/bin/env bash
set -euo pipefail
ROOT="$(cd "$(dirname "$0")/.." && pwd)"
echo "=== Audit sécurité lecture seule AURELIS V8 ==="
FORBIDDEN="order_""send|order_""check|positions_""close"
if grep -rnE "$FORBIDDEN" "$ROOT/bridge" "$ROOT/ai_engine" --include="*.py"; then
  echo "ECHEC : appel d'exécution d'ordre détecté !"
  exit 1
fi
echo "OK — Bridge & AI Engine strictement lecture seule."
