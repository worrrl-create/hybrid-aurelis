# HYBRID AURELIS : marche à suivre sur iPhone

Ce guide décrit ce qui est faisable depuis un iPhone, sans PC, et ce qui exige un PC ou un VPS Windows.
Les noms d'applications et les tarifs évoluent : vérifiez-les avant de vous engager.

## 1. Ce qui est faisable sur iPhone

### 1.1 Mettre les fichiers en ligne (GitHub dans Safari)
1. Ouvrez github.com dans Safari, puis le dépôt `worrrl-create/hybrid-aurelis`.
2. Appuyez sur « Add file » → « Upload files ».
3. Sélectionnez les fichiers depuis l'app Fichiers (ou depuis les fichiers téléchargés).
4. Écrivez un message de commit court, puis appuyez sur « Commit changes ».

Règle : tous les fichiers web et les JSON vont à la **racine** du dépôt (projet plat). Les fichiers `.mq5` et `.mqh` ne vont pas sur GitHub Pages.

### 1.2 Éditer un fichier directement sur GitHub
- Ouvrez le fichier, appuyez sur l'icône crayon, modifiez, puis « Commit changes ».
- Alternative : appuyez sur la touche « . » dans le dépôt pour ouvrir l'éditeur web.

### 1.3 Gérer le dépôt avec Git sur iPhone
- Working Copy (app payante) : clone, édition et push complets.
- Utile si vous modifiez souvent plusieurs fichiers à la fois.

### 1.4 Ouvrir le Hub sur iPhone
1. Ouvrez `https://worrrl-create.github.io/hybrid-aurelis/` dans Safari.
2. Appuyez sur le bouton Partager, puis « Sur l'écran d'accueil ».
3. Lancez l'app depuis l'écran d'accueil.

Le mode démo fonctionne sans PC. Le mode Live nécessite un serveur accessible (voir section 3).

### 1.5 Tester le Python (limité)
Des apps comme Pyto ou Pythonista exécutent du Python simple sur iPhone.
- Testable : `benchmarks.py --selftest` (bibliothèque standard uniquement).
- Non testable : tout module qui importe `MetaTrader5`, car la bibliothèque n'existe pas sur iOS.

## 2. Ce qui n'est pas faisable sur iPhone

| Tâche | Pourquoi | Solution |
|---|---|---|
| Compiler les EA MQL5 | MetaEditor existe seulement sous Windows | PC ou VPS Windows |
| Exécuter les EA | L'app MT5 iOS consulte un compte, elle n'exécute pas les EA | PC ou VPS Windows |
| Lancer `aurelis_server.py` | Dépend de `MetaTrader5` (Windows) | PC ou VPS Windows |
| Mode Live MT5 | Nécessite le serveur ci-dessus allumé | PC ou VPS Windows |

## 3. Solution sans PC : VPS Windows

1. Louez un VPS Windows (service cloud payant au mois).
2. Installez MetaTrader 5 et MetaEditor.
3. Compilez et lancez les EA depuis le VPS.
4. Connectez-vous depuis iPhone avec l'app Microsoft Remote Desktop.
5. Pour le Hub en mode Live, exposez le serveur via Tailscale Serve en HTTPS (jamais de port ouvert sur la box).

Avantage : le VPS reste allumé 24 h/24.

## 4. Vérifications à faire quand un PC ou un VPS est disponible

```bash
python -m py_compile benchmarks.py && echo "benchmarks OK"
python -c "import json; json.load(open('aurelis_master_config.json', encoding='utf-8')); print('config OK')"
python benchmarks.py --selftest
grep -RInE "order_send|order_check|positions_close|order_calc_margin" . && echo "ATTENTION" || echo "OK"
```

## 5. Points de sécurité

- Ne mettez jamais de mot de passe MT5, de clé API ou de token dans le dépôt GitHub.
- Le dépôt doit rester en lecture seule côté trading : aucun appel `order_send` dans le code.
- Le mode Live doit passer par HTTPS (Tailscale Serve), jamais par `http://` ni `127.0.0.1`.

## 6. Données à compléter avant tout réglage chiffré

Dans `aurelis_master_config.json`, les champs `TODO_VERIFY` restent à confirmer :
- Type de HWM de la Prop Firm (trailing intraday ou static EOD)
- Heure et fuseau du reset journalier
- Specs de `XAUUSD.x` (tick_size, tick_value, vol_min, vol_step, commission, spread)
- Objectifs Phase 1 et Phase 2

Ne dimensionnez aucun ordre réel avec des valeurs `TODO_VERIFY`.
