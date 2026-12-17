@echo off
setlocal
echo AURELIS : acces iPhone prive via Tailscale Serve.
echo Installez Tailscale sur le PC et l'iPhone et connectez-les au meme reseau prive.
echo Ne pas activer Tailscale Funnel ni ouvrir un port sur le routeur.
echo Ce script partage uniquement le serveur local AURELIS au sein de votre tailnet.
echo Annulez avec Ctrl+C si votre tailnet contient des appareils non autorises.
echo Si vous utilisez deja Tailscale Serve sur le port HTTPS 443, verifiez sa configuration avant de continuer.
pause
where tailscale >nul 2>nul
if errorlevel 1 (
  if exist "%ProgramFiles%\Tailscale\tailscale.exe" (
    "%ProgramFiles%\Tailscale\tailscale.exe" serve --bg http://127.0.0.1:8765
    "%ProgramFiles%\Tailscale\tailscale.exe" serve status
  ) else (
    echo Tailscale introuvable. Installez-le depuis https://tailscale.com/download
  )
) else (
  tailscale serve --bg http://127.0.0.1:8765
  tailscale serve status
)
echo Ouvrez l'adresse HTTPS privee affichee sur Safari iPhone.
pause
