"""Start dedicated demo bridge with a fresh session token; no trading login or orders."""
import os, secrets, socket, subprocess
from pathlib import Path

TERMINAL = Path(r'C:\Program Files\MetaTrader 5\terminal64.exe')
PORT = 8765

def new_token():
    return secrets.token_hex(32)

def copy_token(token):
    # Pass the secret via stdin, not in command-line arguments or a file.
    script = "$ErrorActionPreference='Stop'; $t=[Console]::In.ReadToEnd(); Set-Clipboard -Value $t; if ((Get-Clipboard -Raw) -cne $t) { exit 1 }"
    try:
        result = subprocess.run(['powershell.exe', '-NoLogo', '-NoProfile', '-NonInteractive', '-Command', script],
                                input=token, text=True, capture_output=True, timeout=10, check=False)
        return result.returncode == 0
    except (OSError, subprocess.SubprocessError):
        return False

def read_login():
    while True:
        login = input('Numero du compte MetaQuotes-Demo (pas GFT) : ').strip()
        if login.isascii() and login.isdecimal() and len(login) <= 20 and int(login)>0:
            return login
        print('Numero invalide : saisissez uniquement les chiffres du compte demo.')

def open_window(code):
    import time, webbrowser
    url=f'http://127.0.0.1:{PORT}/#pair='+code
    for _ in range(100):
        try:
            with socket.create_connection(('127.0.0.1',PORT),timeout=.3): break
        except OSError: time.sleep(.1)
    else:
        print('Serveur indisponible.')
        return
    for key in ('ProgramFiles(x86)','ProgramFiles','LOCALAPPDATA'):
        if not os.getenv(key): continue
        exe=Path(os.environ[key])/'Microsoft/Edge/Application/msedge.exe'
        if exe.is_file():
            try:
                subprocess.Popen([str(exe),'--app='+url])
                return
            except OSError: pass
    webbrowser.open(url)

def main():
    import uvicorn
    from fastapi import HTTPException
    if not TERMINAL.is_file():
        raise SystemExit('Terminal demo introuvable : '+str(TERMINAL)+'. Aucun autre terminal ne sera utilise.')
    if not (Path(__file__).resolve().parent.parent/'WEB'/'index.html').is_file():
        raise SystemExit('Dossier WEB manquant. Conserver les dossiers PC et WEB ensemble.')
    with socket.socket() as test:
        if test.connect_ex(('127.0.0.1',PORT))==0:
            raise SystemExit('Port 8765 deja utilise. Arretez uniquement l ancien serveur AURELIS (Ctrl+C).')
    print('AURELIS V6.2.3 - Demo Auto - affichage corrige')
    print('Terminal choisi : '+str(TERMINAL))
    login=read_login()
    token=new_token()
    os.environ['AURELIS_TOKEN']=token
    os.environ['AURELIS_DEMO_LOGIN']=login
    from server import app, verify_demo
    try:
        verify_demo()
    except HTTPException as e:
        raise SystemExit('Connexion refusee : '+str(e.detail))
    print('OK : terminal choisi et compte MetaQuotes-Demo verifies. Lecture seule.')
    print('Jeton de session genere automatiquement (64 caracteres).')
    import threading
    from server import pair_code
    code=pair_code('Bearer '+token)['code']
    print('Ouverture automatique AURELIS. Gardez cette console ouverte.')
    if copy_token(token):
        print('Secours uniquement : ouvrez http://127.0.0.1:8765/ puis Systeme > Connexion MT5 > Ctrl+V > Connecter MT5.')
    threading.Thread(target=open_window,args=(code,),daemon=True).start()
    print('Pour associer un iPhone : lancer ACTIVER_IPHONE.bat et creer un code depuis AURELIS PC.')
    uvicorn.run(app,host='127.0.0.1',port=PORT,access_log=False)

if __name__ == '__main__':
    main()
