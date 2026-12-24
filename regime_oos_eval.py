#!/usr/bin/env python3
"""Évaluation hors-ligne : baseline vs filtre régime HMM + abstention (1B-ter).

Protocole :
- Découpage chronologique unique : train = premières bougies, out-of-sample (OOS) = le reste.
- Scaler et HMM ajustés UNIQUEMENT sur le train. Les features sont causales (aucune fuite future).
- Les probabilités filtrées sont calculées une seule fois sur toute la série, mais la propriété
  de causalité garantit que la valeur à t est identique à un calcul tronqué à t (testé).
- Baseline : signe(close - EMA20) confirmé par le signe de ret_8.
- Filtre : même signal, autorisé seulement si le régime dominant est aligné
  (TREND_UP pour un achat, TREND_DOWN pour une vente) ET max_prob >= seuil.
- Hypothèse de PnL : lot fixe 0.30 (30 $ par 1.00 de mouvement). Sert à comparer, pas à prédire.
- Sans hmmlearn : le filtre utilise le fallback heuristique (engine="heuristic_fallback", non calibré).

Usage :
  python regime_oos_eval.py bougies.csv --train-frac 0.6 --thresholds 0.6 0.7 0.8
  python regime_oos_eval.py --selftest        (données SYNTHÉTIQUES, aucun résultat réel)
"""
from __future__ import annotations

import argparse
import csv
import json
import math
import random
import sys
from datetime import datetime, timedelta
from pathlib import Path
from typing import Any, Dict, List, Optional, Sequence

import numpy as np

from benchmarks import compute_benchmarks
from regime_hmm import (
    FEATURE_NAMES,
    STATES,
    WARMUP,
    causal_features,
    fit_hmm,
    forward_filtered,
    heuristic_probabilities,
)

LOT_USD_PER_POINT = 30.0  # 0.30 lot x 100 $ par 1.00 de mouvement
MIN_SAMPLE = 100


def load_bars(path: Path) -> List[Dict[str, Any]]:
    if path.suffix.lower() == ".json":
        raw = json.loads(path.read_text(encoding="utf-8"))
        return [{"time": str(b["time"]), "close": float(b["close"])} for b in raw]
    bars: List[Dict[str, Any]] = []
    with path.open("r", encoding="utf-8") as fh:
        for row in csv.DictReader(fh):
            bars.append({"time": row.get("time", ""), "close": float(row["close"])})
    return bars


def _ema(values: Sequence[float], period: int) -> np.ndarray:
    out = np.full(len(values), np.nan)
    if len(values) < period:
        return out
    k = 2.0 / (period + 1.0)
    out[period - 1] = sum(values[:period]) / period
    for i in range(period, len(values)):
        out[i] = values[i] * k + out[i - 1] * (1 - k)
    return out


def _metrics(trades: List[Dict[str, Any]], n_eval: int, n_skipped: int) -> Dict[str, Any]:
    res = compute_benchmarks(trades, initial_balance=10000.0, bootstrap_iter=0) if trades else {"error": "no_trades"}
    if "error" in res:
        res = {"n_trades": 0, "win_rate_pct": None, "profit_factor": None,
               "max_drawdown_abs": None, "sharpe_annualized": None, "insufficient_sample": True}
    return {
        "n_trades": res["n_trades"],
        "profit_factor": res.get("profit_factor"),
        "max_drawdown_abs": res.get("max_drawdown_abs"),
        "sharpe_annualized": res.get("sharpe_annualized"),
        "win_rate_pct": res.get("win_rate_pct"),
        "abstention_rate": round(n_skipped / n_eval, 4) if n_eval else None,
        "insufficient_sample": res["n_trades"] < MIN_SAMPLE,
    }


def run_eval(bars: List[Dict[str, Any]], train_frac: float = 0.6,
             thresholds: Sequence[float] = (0.6, 0.7, 0.8), model=None) -> Dict[str, Any]:
    closes = [b["close"] for b in bars]
    n = len(closes)
    if n < WARMUP + 200:
        raise ValueError(f"Série trop courte : {n} bougies")
    split = int(n * train_frac)

    feats = causal_features(closes)
    ema20 = _ema(closes, 20)

    warnings: List[str] = []
    engine = "heuristic_fallback"
    calibrated = False
    filt_rows: Dict[int, np.ndarray] = {}

    if model is not None:
        engine = "hmm_filtered"
        calibrated = bool(model.oos_validated)
        valid = ~np.isnan(feats).any(axis=1)
        first = int(np.argmax(valid))
        tail = feats[first:]
        X = (tail - model.scaler_mean) / model.scaler_scale
        filt = forward_filtered(X, model.startprob, model.transmat, model.means, model.covs)
        idx = [model.hidden_to_state.index(s) for s in STATES]
        for row_i, t in enumerate(range(first, n)):
            filt_rows[t] = filt[row_i][idx]
    else:
        warnings.append("hmmlearn/modèle absent : filtre basé sur le fallback heuristique (NON calibré).")

    results: Dict[str, Any] = {}

    def eval_strategy(name: str, thr: Optional[float]) -> Dict[str, Any]:
        trades: List[Dict[str, Any]] = []
        n_eval = 0
        n_skipped = 0
        for t in range(max(split, WARMUP), n - 1):
            if math.isnan(ema20[t]) or np.isnan(feats[t]).any():
                continue
            direction = 0
            if closes[t] > ema20[t] and feats[t, 1] > 0:
                direction = 1
            elif closes[t] < ema20[t] and feats[t, 1] < 0:
                direction = -1
            n_eval += 1
            if direction == 0:
                continue  # pas de signal : ce n'est pas une abstention
            if thr is not None:
                if model is not None:
                    probs = filt_rows[t]
                else:
                    ratio = feats[t, 3]
                    hp = heuristic_probabilities(feats[t, 1], ratio, feats[t, 4])
                    probs = np.array([hp[s] for s in STATES])
                state = STATES[int(np.argmax(probs))]
                max_p = float(np.max(probs))
                aligned = (direction == 1 and state == "TREND_UP") or (direction == -1 and state == "TREND_DOWN")
                if max_p < thr or not aligned:
                    n_skipped += 1
                    continue
            pnl = direction * (closes[t + 1] - closes[t]) * LOT_USD_PER_POINT
            date = bars[t]["time"][:10] if len(bars[t]["time"]) >= 10 else None
            trade = {"pnl": pnl}
            if date:
                trade["date"] = date
            trades.append(trade)
        return {"strategy": name, **_metrics(trades, n_eval, n_skipped)}

    results["baseline"] = eval_strategy("baseline_vwap_ema_bb", None)
    for thr in thresholds:
        results[f"regime_filter_{thr:.2f}"] = eval_strategy(f"regime_filter_{thr:.2f}", thr)

    return {
        "protocol": "walk-forward unique, train/OOS chronologique, causal",
        "engine": engine,
        "calibrated": calibrated,
        "n_bars": n,
        "train_bars": split,
        "oos_bars": n - split,
        "lot_assumption": "0.30 lot fixe (30 $ par 1.00 de mouvement)",
        "features": list(FEATURE_NAMES),
        "results": results,
        "warnings": warnings,
    }


def _synthetic_bars(n: int = 4000, seed: int = 7) -> List[Dict[str, Any]]:
    """SYNTHÉTIQUE : régimes alternés, aucune valeur de marché réel."""
    rng = random.Random(seed)
    price = 2600.0
    start = datetime(2026, 1, 5, 1, 30)
    bars: List[Dict[str, Any]] = []
    regime, left = "TREND_UP", 0
    for i in range(n):
        if left <= 0:
            regime = rng.choice(["TREND_UP", "TREND_DOWN", "RANGE", "TREND_UP", "TREND_DOWN"])
            left = rng.randint(80, 300)
        left -= 1
        drift = {"TREND_UP": 0.25, "TREND_DOWN": -0.25, "RANGE": 0.0}[regime]
        price = max(100.0, price + rng.gauss(drift, 2.0))
        bars.append({"time": (start + timedelta(minutes=15 * i)).strftime("%Y-%m-%d %H:%M"), "close": round(price, 2)})
    return bars


def main(argv: Optional[List[str]] = None) -> int:
    parser = argparse.ArgumentParser(description="Évaluation walk-forward baseline vs filtre régime")
    parser.add_argument("input", nargs="?", help="CSV (time,close,...) ou JSON [{time, close}]")
    parser.add_argument("--train-frac", type=float, default=0.6)
    parser.add_argument("--thresholds", type=float, nargs="+", default=[0.6, 0.7, 0.8])
    parser.add_argument("--selftest", action="store_true")
    args = parser.parse_args(argv)

    if args.selftest:
        bars = _synthetic_bars()
        out = run_eval(bars, train_frac=0.6, thresholds=(0.6, 0.7, 0.8), model=None)
        out["DATA"] = "SYNTHETIC : données générées, aucun résultat de marché réel"
        expected_keys = {"baseline", "regime_filter_0.60", "regime_filter_0.70", "regime_filter_0.80"}
        ok = expected_keys.issubset(out["results"].keys()) and out["calibrated"] is False
        out["selftest"] = "OK" if ok else "FAIL"
        print(json.dumps(out, indent=2, ensure_ascii=False))
        return 0

    if not args.input:
        parser.error("fichier d'entrée requis (ou --selftest)")
    bars = load_bars(Path(args.input))
    model = None
    try:
        model = fit_hmm(causal_features([b["close"] for b in bars])[: int(len(bars) * args.train_frac)])
    except ImportError:
        print("[INFO] hmmlearn absent : évaluation avec fallback heuristique.", file=sys.stderr)
    except ValueError as exc:
        print(f"[ERREUR] entraînement impossible : {exc}", file=sys.stderr)
        return 2
    out = run_eval(bars, train_frac=args.train_frac, thresholds=args.thresholds, model=model)
    print(json.dumps(out, indent=2, ensure_ascii=False))
    return 0


if __name__ == "__main__":
    sys.exit(main())
