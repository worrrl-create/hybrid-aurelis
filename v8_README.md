# HYBRID AURELIS V8 — Liquid Glass

Laboratoire de recherche quantitative multi-actifs (`XAUUSD`, `NAS100`, `BTCUSD`) doté d'une interface Apple-inspired Liquid Glass, de 6 scènes interactives 3D, d'un bridge Python MT5 strictement lecture seule (port `8765`), de 7 contrats IA modulaires et de benchmarks `V25–V28`.

## Lancer le serveur bridge (mode simulation macOS / Linux)
```bash
pip install -r requirements.txt
python3 bridge/mt5_bridge_server.py
```
Ouvrir `http://127.0.0.1:8765`.
