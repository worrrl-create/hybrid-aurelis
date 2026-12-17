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
    if copy_token(token):
        print('Jeton copie dans le presse-papiers. Ne copiez rien d autre avant de le coller dans AURELIS.')
    else:
        print('Copie automatique indisponible. Copiez le jeton ci-dessous. Ne le partagez pas et ne photographiez pas la console.')
        print(token)
    print('Ouvrez http://127.0.0.1:8765/ dans votre navigateur (saisissez cette adresse sans la copier).')
    print('Systeme > Connexion MT5 : collez le jeton, puis Connecter MT5.')
    print('Pour associer un iPhone : lancer ACTIVER_IPHONE.bat et creer un code depuis AURELIS PC.')
    uvicorn.run(app,host='127.0.0.1',port=PORT,access_log=False)

if __name__ == '__main__':
    main()
