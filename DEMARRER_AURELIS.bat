@echo off
cd /d "%~dp0"
py -3.12 -c "import fastapi,uvicorn,MetaTrader5" >nul 2>&1
if errorlevel 1 (
  py -3.12 -m pip install -r requirements.txt
  if errorlevel 1 goto end
)
py -3.12 LANCER_MT5.py
:end
pause
