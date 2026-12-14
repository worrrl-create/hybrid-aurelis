"""Launch read-only bridge; secret is kept in process environment only."""
import getpass, os, socket
import uvicorn
from pathlib import Path

if not (Path(__file__).resolve().parent.parent / 'WEB' / 'index.html').is_file():
    raise SystemExit('Dossier WEB manquant. Extraire toute l\'archive.')
with socket.socket() as test:
    if test.connect_ex(('127.0.0.1', 8765)) == 0:
        raise SystemExit('Port 8765 deja utilise. Arretez l\'ancien serveur AURELIS (Ctrl+C).')
token = getpass.getpass('Jeton prive (32 caracteres minimum): ').strip()
if len(token) < 32:
    raise SystemExit('Jeton trop court.')
os.environ['AURELIS_TOKEN'] = token
os.environ.setdefault('AURELIS_ORIGIN', 'http://127.0.0.1:8765')
print('Mode local, lecture seule. Utilisez MetaQuotes-Demo pendant les tests.')
uvicorn.run('server:app', host='127.0.0.1', port=8765)
