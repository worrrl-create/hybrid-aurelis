# Guide d'installation iPhone — HYBRID AURELIS V6.2.3

## 1. Préparer le serveur PC (Windows avec MT5)
1. Copier le dossier `AURELIS_V6.2.3_GitHub` sur le PC Windows où tourne MetaTrader 5.
2. Installer les dépendances :
   ```powershell
   pip install -r requirements.txt
   pip install MetaTrader5
   ```
3. Lancer l'audit de sécurité et le serveur :
   ```powershell
   powershell -ExecutionPolicy Bypass -File PC\deploy_windows.ps1
   ```
4. Noter le **code OTP à usage unique (6 chiffres)** affiché dans le terminal.

## 2. Sécuriser l'accès privé via Tailscale
1. Installer Tailscale sur le PC et sur l'iPhone avec le même compte.
2. Vérifier que le PC expose `http://127.0.0.1:8799` via `tailscale serve` (HTTPS privé uniquement au sein de votre tailnet, aucun port ouvert sur Internet).
3. Ne jamais ouvrir le port `8799` sur votre box / routeur public.

## 3. Installer l'application sur iPhone (PWA Safari)
1. Ouvrir Safari sur iPhone et naviguer vers l'URL HTTPS privée Tailscale (`https://<nom-pc>.<tailnet>.ts.net`).
2. Saisir le code OTP à 6 chiffres pour ouvrir une session sécurisée.
3. Toucher l'icône **Partager** -> **Sur l'écran d'accueil** -> **Ajouter**.
4. AURELIS s'ouvre alors en plein écran (style Liquid Glass / Aurora SF).

## Rappel sécurité
- Ce système fonctionne strictement en **lecture seule** (aucune fonction d'ouverture ou de fermeture d'ordre).
- Fuseau horaire synchronisé sur **GMT+1 (`Europe/Paris`)**.
