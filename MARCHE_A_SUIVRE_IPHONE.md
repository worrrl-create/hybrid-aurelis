# HYBRID AURELIS : marche à suivre sur iPhone (sans PC)

## Ce que l'iPhone peut faire
- Mettre à jour le dépôt GitHub `worrrl-create/hybrid-aurelis`.
- Consulter le Hub en mode démo sur GitHub Pages.
- Lire et éditer les fichiers de configuration et de documentation.
- Exécuter `benchmarks.py --selftest` avec une app Python (Pyto ou Pythonista), sans les modules MT5.

## Ce que l'iPhone ne peut pas faire
- Compiler les EA MQL5 (MetaEditor, Windows uniquement).
- Exécuter les EA ou lancer `aurelis_server.py` en mode Live MT5.

## 1. Mettre les fichiers en ligne depuis Safari
1. Ouvrez github.com dans Safari et connectez-vous.
2. Ouvrez le dépôt `hybrid-aurelis`.
3. Appuyez sur « Add file » puis « Upload files ».
4. Sélectionnez les fichiers depuis l'app Fichiers.
5. Ajoutez un message de commit, puis « Commit changes ».

Les fichiers doivent être à la **racine** du dépôt, pas dans un sous-dossier.

## 2. Éditer un fichier
- Option simple : dans le dépôt, ouvrez le fichier, puis appuyez sur le crayon.
- Option complète : Working Copy (client Git iOS, payant).

## 3. Vérifier le Hub
Ouvrez `https://worrrl-create.github.io/hybrid-aurelis/` dans Safari.
Pour l'ajouter à l'écran d'accueil : bouton Partager, puis « Sur l'écran d'accueil ».
Le mode démo doit fonctionner sans PC.

## 4. Vérifier les liens
- Les chemins doivent commencer par `./` (jamais `/`).
- Aucun appel d'ordre MT5 ne doit apparaître dans le code.

## 5. Pour la suite (PC ou VPS Windows)
- Compilation et test des EA : nécessite MetaEditor sur Windows.
- Mode Live MT5 : nécessite `aurelis_server.py` sur une machine allumée, accessible via Tailscale HTTPS.
- Option sans PC : un VPS Windows loué, pilotable depuis iPhone par Microsoft Remote Desktop. Vérifiez les tarifs avant de vous engager.

## Données à renseigner avant tout réglage chiffré
Dans `aurelis_master_config.json`, les champs `TODO_VERIFY` :
- type de HWM de la Prop Firm (trailing intraday ou static EOD)
- heure et fuseau du reset journalier
- specs de `XAUUSD.x` (tick_size, tick_value, vol_min, vol_step, commission, spread)
- objectifs Phase 1 et Phase 2
