# HYBRID AURELIS V6.2.3

Application de supervision MetaTrader 5 strictement **lecture seule** avec interface **Aurora SF Liquid Glass**, 6 moteurs 3D (`ORBIT`, `SURGE`, `STRATA`, `SWARM`, `RISK`, `EXECUTION`), outils quantitatifs (Monte Carlo 10 000 itérations, surface de Kelly, High Water Mark) et authentification OTP.

## Architecture
- `PC/` : serveur FastAPI (`aurelis_server.py`, port `8799`), connecteur MT5 lecture seule (`mt5_engine.py`), moteur quantitatif (`brain_vision.py`), audit sécurité (`guardian.py`), script Windows (`deploy_windows.ps1`).
- `WEB/` : interface PWA Aurora SF Liquid Glass (`index.html`, `styles.css`, `chart.js`, `brain3d.js`, `app.js`, `manifest.json`).
- `IPHONE/` : procédure d'installation Tailscale Serve + PWA écran d'accueil iOS.
- `TESTS/` : suite `unittest` vérifiant les calculs et la sécurité lecture seule.

## Lancement rapide (macOS / Linux / mode simulation)
```bash
python3 -m venv .venv && source .venv/bin/activate
pip install -r requirements.txt
AURELIS_SIM_MODE=true python3 PC/aurelis_server.py
```
Ouvrir `http://127.0.0.1:8799` et saisir le code OTP à 6 chiffres affiché dans le terminal.
