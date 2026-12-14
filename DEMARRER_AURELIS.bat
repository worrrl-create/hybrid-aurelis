@echo off
cd /d "%~dp0"
set AURELIS_ORIGIN=https://worrrl-create.github.io
set /p AURELIS_TOKEN=Jeton prive (32 caracteres minimum): 
py -3.12 -m pip install -r requirements.txt
if errorlevel 1 goto end
py -3.12 -m uvicorn server:app --host 127.0.0.1 --port 8765
:end
pause
