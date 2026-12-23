# Stratégies MetaTrader 5 — XAUUSD.x (GMT+1 Paris)

| Fichier | Magic | Timeframe | Risque / trade | Logique principale |
| :--- | :---: | :---: | :---: | :--- |
| `Experts/S15_VWAP_M15.mq5` | `15001` | `M15` | `30 $` | Croisement VWAP journalier + EMA 100 + ATR 14 (`01:30–14:00 GMT+1`) |
| `Experts/S20_Swing_H4.mq5` | `20001` | `H4` | `30 $` | Breakout swing + ATR 14 |
| `Experts/Duo_Matin_S15_S20_v1.42_NewsOnly.mq5` | `15001 / 20001` | `M15 + H4` | `30 $` | Combinaison S15 + S20 + session `01:30–14:00 GMT+1` + filtre news ±30 min |
| `Experts/QUANT_v7_3.mq5` | `73001` | `H1` | `30 $` | Donchian 24 + EMA 200 + Bollinger Squeeze + ATR 14 |

## Protections Prop Firm communes (`Include/AurelisPropGuard.mqh`)
- **Drawdown total High Water Mark (HWM)** : `750 $`
- **Cap de perte journalière** : `140 $`
- **Filtre news USD à fort impact** : pause `30 min` avant et `30 min` après (via `CalendarValueHistory`)
- **Fuseau horaire** : aligné sur **GMT+1 (`Europe/Paris`)**

## Vérification importante avant compte réel
Toujours **tester sur compte démo** et vérifier le nom exact du symbole chez votre broker (`XAUUSD.x`, `XAUUSD`, etc.) ainsi que le `tick_value` / fuseau serveur dans MetaEditor avant compilation (`F7`).
