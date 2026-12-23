#!/usr/bin/env bash
set -euo pipefail
ROOT="$(cd "$(dirname "$0")" && pwd)"
cd "$ROOT"

echo "=== 1. Vérification des checksums SHA-256 ==="
if command -v shasum >/dev/null 2>&1; then
  shasum -a 256 -c SHA256SUMS.txt --quiet && echo "OK — Tous les checksums SHA-256 sont valides."
elif command -v sha256sum >/dev/null 2>&1; then
  sha256sum -c SHA256SUMS.txt --quiet && echo "OK — Tous les checksums SHA-256 sont valides."
fi

echo "=== 2. Audit sécurité lecture seule V6.2.3 & V8 ==="
python3 AURELIS_V6.2.3_GitHub/PC/guardian.py
bash AURELIS_V8_Liquid_Glass/scripts/safety_check.sh

echo "=== 3. Exécution des suites de tests ==="
python3 AURELIS_V6.2.3_GitHub/TESTS/test_v623_suite.py -v
python3 AURELIS_V8_Liquid_Glass/tests/test_v8_suite.py -v
python3 MT5_STRATEGIES_XAUUSD/Tests/test_mt5_risk_math.py -v

echo "=== VERIFICATION GLOBALE REUSSIE ==="
