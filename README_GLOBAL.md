# AURELIS GLOBAL SUITE — Pack Apple Complet (macOS / iOS / Windows MT5)

Archive consolidée regroupant les trois projets sur une base horaire unifiée **GMT+1 (`Europe/Paris`)**, sans aucun secret ni fonction d'exécution d'ordre côté supervision Python.

> **Note importante** : ce pack constitue une reconstruction consolidée et testée à partir des spécifications fonctionnelles et paramètres retenus (V6.2.3, V8 Liquid Glass, S15/S20/Duo v1.42/QUANT v7.3). Vérifiez vos éventuelles personnalisations locales ainsi que le nom exact du symbole broker (`XAUUSD.x`) avant mise en production.

## Contenu de l'archive
1. **`AURELIS_V8_Standalone_Preview.html`** — Aperçu complet **double-clic dans Safari (macOS)** sans serveur (design Liquid Glass, 6 scènes 3D, modules IA, benchmarks V25–V28).
2. **`AURELIS_V6.2.3_GitHub/`** — Supervision MT5 lecture seule (port `8799`), FastAPI REST/SSE, OTP usage unique, Aurora SF Liquid Glass, 6 moteurs 3D (`ORBIT`, `SURGE`, `STRATA`, `SWARM`, `RISK`, `EXECUTION`), Monte Carlo (10 000 itérations), surface de Kelly, guide iPhone et tests.
3. **`AURELIS_V8_Liquid_Glass/`** — Labo multi-actifs (`XAUUSD`, `NAS100`, `BTCUSD`), bridge MT5 lecture seule (port `8765`), 7 contrats IA modulaires, benchmarks `V25–V28`, scripts `safety_check` & `backup` (macOS/Linux + Windows PowerShell) et tests.
4. **`MT5_STRATEGIES_XAUUSD/`** — Bibliothèque partagée `AurelisPropGuard.mqh` + 4 Expert Advisors MQL5 (`S15_VWAP_M15.mq5` Magic `15001`, `S20_Swing_H4.mq5` Magic `20001`, `Duo_Matin_S15_S20_v1.42_NewsOnly.mq5`, `QUANT_v7_3.mq5` Magic `73001`), tous configurés avec :
   - Risque : `30 $ / trade`
   - Drawdown total HWM : `750 $`
   - Cap perte journalière : `140 $`
   - Session Duo Matin : `01:30–14:00 GMT+1`
   - Pause news USD fort impact : `±30 min`
5. **`INSTALL_APPLE.md`**, **`verify_integrity.sh`**, **`backup_all.sh`**, **`SHA256SUMS.txt`**.

## Vérifier l'intégrité sur macOS
```bash
cd AURELIS_GLOBAL_SUITE
chmod +x verify_integrity.sh backup_all.sh AURELIS_V8_Liquid_Glass/scripts/*.sh
./verify_integrity.sh
```
