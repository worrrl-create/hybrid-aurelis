# Guide de décompression et d'utilisation sur Apple (macOS & iPhone / iPad)

## Sur macOS (MacBook / iMac)
1. Télécharger **`AURELIS_GLOBAL_SUITE_APPLE.zip`**.
2. **Double-cliquer** sur le fichier `.zip` dans le **Finder** : l'Utilitaire d'archive crée un dossier unique `AURELIS_GLOBAL_SUITE/`.
3. **Aperçu instantané (sans Terminal)** : double-cliquer sur `AURELIS_V8_Standalone_Preview.html` pour l'ouvrir dans **Safari**.
4. **Vérifier les checksums et exécuter tous les tests** dans Terminal :
   ```bash
   cd ~/Downloads/AURELIS_GLOBAL_SUITE
   chmod +x verify_integrity.sh backup_all.sh AURELIS_V8_Liquid_Glass/scripts/*.sh
   ./verify_integrity.sh
   ```
5. **Lancer le serveur V6.2.3 (port 8799)** ou **V8 (port 8765)** en mode simulation :
   ```bash
   python3 -m venv .venv && source .venv/bin/activate
   pip install -r AURELIS_V6.2.3_GitHub/requirements.txt
   AURELIS_SIM_MODE=true python3 AURELIS_V6.2.3_GitHub/PC/aurelis_server.py
   # ou dans un autre onglet :
   python3 AURELIS_V8_Liquid_Glass/bridge/mt5_bridge_server.py
   ```

## Sur iPhone / iPad
1. Ouvrir l'app **Fichiers** -> toucher `AURELIS_GLOBAL_SUITE_APPLE.zip` : iOS/iPadOS extrait automatiquement le dossier `AURELIS_GLOBAL_SUITE`.
2. Pour utiliser **AURELIS en direct sur iPhone**, suivre `AURELIS_V6.2.3_GitHub/IPHONE/GUIDE_INSTALLATION_IPHONE.md` (Tailscale Serve privé HTTPS + ajout PWA à l'écran d'accueil Safari).
3. Pour compiler les bots `.mq5`, transférer le dossier `MT5_STRATEGIES_XAUUSD/` vers le PC Windows disposant de MetaTrader 5 / MetaEditor (la compilation `.mq5 -> .ex5` nécessite MetaEditor Windows).
