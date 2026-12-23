# HYBRID AURELIS V6.2.3 — Déploiement Windows (PC MT5) + Tailscale Serve privé
$ErrorActionPreference = "Stop"

Write-Host "=== HYBRID AURELIS V6.2.3 — Audit lecture seule ===" -ForegroundColor Cyan
python PC\guardian.py

Write-Host "=== Configuration environnement ===" -ForegroundColor Cyan
$env:AURELIS_READ_ONLY = "true"
$env:AURELIS_HOST = "127.0.0.1"
$env:AURELIS_PORT = "8799"
$env:AURELIS_TIMEZONE = "Europe/Paris"

if (Get-Command tailscale -ErrorAction SilentlyContinue) {
    Write-Host "Activation Tailscale Serve privé vers http://127.0.0.1:8799 ..." -ForegroundColor Green
    tailscale serve --bg http://127.0.0.1:8799
} else {
    Write-Host "Tailscale non détecté : accès local uniquement sur http://127.0.0.1:8799" -ForegroundColor Yellow
}

Write-Host "Démarrage serveur FastAPI (notez le code OTP affiché ci-dessous)..." -ForegroundColor Cyan
python PC\aurelis_server.py
