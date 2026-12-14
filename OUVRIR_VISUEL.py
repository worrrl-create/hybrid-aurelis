"""Preview the WEB directory locally, with no MT5 import and no credentials."""
from functools import partial
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
import webbrowser

web = Path(__file__).resolve().parent.parent / 'WEB'
if not (web / 'index.html').is_file():
    raise SystemExit('Dossier WEB manquant. Extraire toute l\'archive.')
handler = partial(SimpleHTTPRequestHandler, directory=str(web))
try:
    with ThreadingHTTPServer(('127.0.0.1', 8766), handler) as server:
        print('AURELIS V3.1 - Apercu visuel uniquement (simulation)')
        print('http://127.0.0.1:8766/ - Ctrl+C pour arreter')
        webbrowser.open('http://127.0.0.1:8766/')
        server.serve_forever()
except KeyboardInterrupt:
    pass
except OSError as exc:
    print('Impossible de demarrer sur le port 8766 :', exc)
    print('Si une ancienne previsualisation est ouverte, arretez-la.')
