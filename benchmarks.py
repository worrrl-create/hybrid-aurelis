#!/usr/bin/env python3
"""
benchmarks.py : métriques de performance pour HYBRID AURELIS (sous-lot 1A).

Corrections par rapport à la version de l'archive :
- Sharpe annualisé sur RENDEMENTS JOURNALIERS (et non par trade) :
  mean(r_jour) / std(r_jour) * sqrt(252), avec les jours sans trade (jours ouvrés) comptés à 0.
- Le t-statistic (mean / std * sqrt(N)) est retourné SÉPARÉMENT sous t_stat_mean_pnl.
  Il mesure la significativité, pas la qualité.
- SQN, Recovery Factor, Ulcer Index, PF hors top 5 % des trades,
  IC 95 % bootstrap, drapeau insufficient_sample si N < min_sample.
- Seul --selftest utilise des données synthétiques, clairement étiquetées.

Hypothèse explicite : entre la première et la dernière date, les jours ouvrés (lundi-vendredi)
sans trade valent 0. Désactivable avec fill_weekdays=False.

Dépendances : bibliothèque standard uniquement.

Format d'entrée (JSON) : liste d'objets
    {"pnl": float, "date": "YYYY-MM-DD" (optionnel mais requis pour le Sharpe), "r": float (optionnel)}
"""

from __future__ import annotations

import argparse
import datetime as _dt
import json
import math
import random
import sys
from pathlib import Path
from typing import Callable, Dict, List, Optional, Sequence

_HERE = Path(__file__).resolve().parent

ANNUALIZATION_DAYS = 252
DEFAULT_REFERENCE_BALANCE = 10000.0
DEFAULT_MIN_SAMPLE = 100
DEFAULT_BOOTSTRAP_ITER = 2000
DEFAULT_BOOTSTRAP_CONF = 0.95
DEFAULT_TOP_EXCLUSION_PCT = 0.05


def _mean(values: Sequence[float]) -> float:
    return sum(values) / len(values)


def _std(values: Sequence[float]) -> float:
    """Écart-type échantillon (ddof=1). 0.0 si moins de 2 valeurs."""
    n = len(values)
    if n < 2:
        return 0.0
    m = _mean(values)
    return math.sqrt(sum((v - m) ** 2 for v in values) / (n - 1))


def _parse_date(value: object) -> _dt.date:
    """Accepte 'YYYY-MM-DD', 'YYYY-MM-DD HH:MM' (format MT5) et les ISO avec 'T'."""
    text = str(value).strip()
    # Format MT5 à points : "2026.12.23" ou "2026.12.23 11:15:00"
    if len(text) >= 10 and text[4] == "." and text[7] == ".":
        text = text[:4] + "-" + text[5:7] + "-" + text[8:]
    if len(text) == 10:
        return _dt.date.fromisoformat(text)
    return _dt.datetime.fromisoformat(text.replace("Z", "+00:00")).date()


def equity_curve(pnls: Sequence[float], initial_balance: float = 0.0) -> List[float]:
    curve: List[float] = []
    running = initial_balance
    for p in pnls:
        running += p
        curve.append(running)
    return curve


def max_drawdown_abs(pnls: Sequence[float]) -> float:
    """Drawdown maximal absolu sur la courbe de PnL cumulé."""
    peak = 0.0
    cum = 0.0
    max_dd = 0.0
    for p in pnls:
        cum += p
        if cum > peak:
            peak = cum
        dd = peak - cum
        if dd > max_dd:
            max_dd = dd
    return max_dd


def ulcer_index(pnls: Sequence[float], initial_balance: float) -> Optional[float]:
    """Ulcer Index sur la courbe d'équité, drawdown en % du solde de référence."""
    if not pnls or initial_balance <= 0:
        return None
    equity = equity_curve(pnls, initial_balance)
    peak = initial_balance  # le pic initial est le solde de référence : les premières pertes comptent
    squares: List[float] = []
    for e in equity:
        if e > peak:
            peak = e
        dd_pct = (peak - e) / initial_balance * 100.0
        squares.append(dd_pct * dd_pct)
    return math.sqrt(sum(squares) / len(squares))


def profit_factor(pnls: Sequence[float]) -> Optional[float]:
    gains = sum(p for p in pnls if p > 0)
    losses = -sum(p for p in pnls if p < 0)
    if losses == 0:
        return None  # PF infini : non représentatif
    return gains / losses


def profit_factor_excluding_top(pnls: Sequence[float], pct: float = DEFAULT_TOP_EXCLUSION_PCT) -> Optional[float]:
    """PF après retrait des meilleurs trades (test de dépendance aux outliers)."""
    if not pnls:
        return None
    k = max(1, math.ceil(len(pnls) * pct))
    trimmed = sorted(pnls, reverse=True)[k:]
    if not trimmed:
        return None
    return profit_factor(trimmed)


def daily_series(
    trades: Sequence[dict],
    initial_balance: float,
    fill_weekdays: bool = True,
) -> Optional[List[float]]:
    """
    Rendements journaliers = PnL du jour / solde de référence.
    Si fill_weekdays : les jours ouvrés sans trade entre la première et la dernière date valent 0.
    Retourne None si des dates manquent ou si le solde est invalide.
    """
    if initial_balance <= 0:
        return None
    if not trades or not all("date" in t for t in trades):
        return None

    by_day: Dict[_dt.date, float] = {}
    for t in trades:
        d = _parse_date(t["date"])
        by_day[d] = by_day.get(d, 0.0) + float(t["pnl"])

    first, last = min(by_day), max(by_day)
    if not fill_weekdays:
        return [by_day[d] / initial_balance for d in sorted(by_day)]

    series: List[float] = []
    cursor = first
    one_day = _dt.timedelta(days=1)
    while cursor <= last:
        if cursor.weekday() < 5:  # lundi=0 ... vendredi=4
            series.append(by_day.get(cursor, 0.0) / initial_balance)
        cursor += one_day
    return series


def sharpe_annualized(
    daily_returns: Sequence[float],
    annualization: int = ANNUALIZATION_DAYS,
    risk_free_daily: float = 0.0,
) -> Optional[float]:
    """Sharpe annualisé : mean(excès) / std(excès) * sqrt(annualization)."""
    if len(daily_returns) < 2:
        return None
    excess = [r - risk_free_daily for r in daily_returns]
    sd = _std(excess)
    if sd == 0:
        return None
    return _mean(excess) / sd * math.sqrt(annualization)


def sqn(r_multiples: Sequence[float]) -> Optional[float]:
    """System Quality Number (Van Tharp) : sqrt(N) * mean(R) / std(R)."""
    n = len(r_multiples)
    if n < 2:
        return None
    sd = _std(r_multiples)
    if sd == 0:
        return None
    return math.sqrt(n) * _mean(r_multiples) / sd


def t_statistic(values: Sequence[float]) -> Optional[float]:
    """t-stat de la moyenne : mean / (std / sqrt(N)). Mesure la significativité, pas la qualité."""
    n = len(values)
    if n < 2:
        return None
    sd = _std(values)
    if sd == 0:
        return None
    return _mean(values) / (sd / math.sqrt(n))


def recovery_factor(pnls: Sequence[float]) -> Optional[float]:
    dd = max_drawdown_abs(pnls)
    if dd == 0:
        return None
    return sum(pnls) / dd


def bootstrap_ci(
    values: Sequence[float],
    stat_fn: Callable[[Sequence[float]], Optional[float]],
    n_iter: int = DEFAULT_BOOTSTRAP_ITER,
    confidence: float = DEFAULT_BOOTSTRAP_CONF,
    seed: Optional[int] = None,
) -> Optional[Dict[str, float]]:
    """IC bootstrap percentile. seed=None = aléatoire, seed fixe = reproductible."""
    n = len(values)
    if n < 2:
        return None
    rng = random.Random(seed)
    samples: List[float] = []
    for _ in range(n_iter):
        resample = [values[rng.randrange(n)] for _ in range(n)]
        s = stat_fn(resample)
        if s is not None and math.isfinite(s):
            samples.append(s)
    if len(samples) < 2:
        return None
    samples.sort()
    alpha = (1.0 - confidence) / 2.0
    lo = samples[int(alpha * (len(samples) - 1))]
    hi = samples[int((1.0 - alpha) * (len(samples) - 1))]
    return {"low": lo, "high": hi, "confidence": confidence, "iterations": len(samples)}


def _mean_or_none(values: Sequence[float]) -> Optional[float]:
    return _mean(values) if values else None


def _round(x: Optional[float], nd: int = 4) -> Optional[float]:
    if x is None or not math.isfinite(x):
        return None
    return round(x, nd)


def _round_ci(ci: Optional[dict]) -> Optional[dict]:
    if ci is None:
        return None
    return {
        "low": _round(ci["low"]),
        "high": _round(ci["high"]),
        "confidence": ci["confidence"],
        "iterations": ci["iterations"],
    }


def compute_benchmarks(
    trades: Sequence[dict],
    initial_balance: float = 10000.0,
    min_sample: int = DEFAULT_MIN_SAMPLE,
    seed: Optional[int] = None,
    bootstrap_iter: int = DEFAULT_BOOTSTRAP_ITER,
    fill_weekdays: bool = True,
) -> dict:
    if not trades:
        return {"error": "no_trades", "n_trades": 0}

    pnls = [float(t["pnl"]) for t in trades]
    r_values = [float(t["r"]) for t in trades if t.get("r") is not None]
    n = len(pnls)
    wins = [p for p in pnls if p > 0]
    dd_abs = max_drawdown_abs(pnls)

    warnings: List[str] = []
    d_returns = daily_series(trades, initial_balance, fill_weekdays=fill_weekdays)
    if d_returns is None:
        warnings.append("dates_missing_or_invalid: Sharpe annualisé non calculé.")
    if r_values and len(r_values) != n:
        warnings.append("r_partial: SQN calculé sur un sous-ensemble de trades.")

    sharpe = sharpe_annualized(d_returns) if d_returns else None
    ci_sharpe = bootstrap_ci(d_returns, sharpe_annualized, bootstrap_iter, seed=seed) if d_returns else None
    ci_mean_pnl = bootstrap_ci(pnls, _mean_or_none, bootstrap_iter, seed=seed)

    insufficient = n < min_sample
    if insufficient:
        warnings.append(f"insufficient_sample: N={n} < {min_sample}. Ne pas conclure.")

    return {
        "n_trades": n,
        "insufficient_sample": insufficient,
        "net_pnl": round(sum(pnls), 2),
        "win_rate_pct": round(len(wins) / n * 100.0, 2),
        "profit_factor": _round(profit_factor(pnls)),
        "profit_factor_excl_top5pct": _round(profit_factor_excluding_top(pnls)),
        "max_drawdown_abs": round(dd_abs, 2),
        "max_drawdown_pct_of_reference": _round(dd_abs / initial_balance * 100.0 if initial_balance > 0 else None),
        "recovery_factor": _round(recovery_factor(pnls)),
        "ulcer_index_pct": _round(ulcer_index(pnls, initial_balance)),
        "sharpe_annualized": _round(sharpe),
        "sharpe_ci95": _round_ci(ci_sharpe),
        "daily_observations": len(d_returns) if d_returns else 0,
        "sqn": _round(sqn(r_values)) if r_values else None,
        "t_stat_mean_pnl": _round(t_statistic(pnls)),
        "mean_pnl_ci95": _round_ci(ci_mean_pnl),
        "annualization_days": ANNUALIZATION_DAYS,
        "fill_weekdays": fill_weekdays,
        "reference_balance": initial_balance,
        "warnings": warnings,
    }


def load_benchmarks(path: Optional[Path] = None) -> List[Dict[str, object]]:
    """Charge les benchmarks V25-V28. Retourne [] si le fichier est absent (jamais de crash)."""
    candidates = [Path(path)] if path else [
        _HERE / "benchmarks_v25_v28.json",
        _HERE.parent / "data" / "benchmarks_v25_v28.json",
    ]
    for candidate in candidates:
        if candidate.is_file():
            raw = json.loads(candidate.read_text(encoding="utf-8"))
            return list(raw.get("benchmarks", []))
    return []


def compute_stats(pnl_series: Sequence[float]) -> Dict[str, Optional[float]]:
    """
    Ancien format conservé. Sans dates, le Sharpe vaut None (non calculable proprement).
    win_rate est une fraction (0..1). profit_factor vaut None s'il n'y a aucune perte.
    """
    if not pnl_series:
        return {"trades": 0.0, "win_rate": 0.0, "profit_factor": 0.0,
                "max_dd_usd": 0.0, "sharpe": None, "total_pnl": 0.0}
    res = compute_benchmarks(
        [{"pnl": float(p)} for p in pnl_series],
        initial_balance=DEFAULT_REFERENCE_BALANCE,
        bootstrap_iter=0,
    )
    return {
        "trades": float(res["n_trades"]),
        "win_rate": round(res["win_rate_pct"] / 100.0, 4),
        "profit_factor": res["profit_factor"],
        "max_dd_usd": res["max_drawdown_abs"],
        "sharpe": None,
        "total_pnl": res["net_pnl"],
    }


def _selftest() -> int:
    """Données SYNTHÉTIQUES uniquement. Ce ne sont pas des résultats de backtest."""
    rng = random.Random(1)
    base = _dt.date(2026, 1, 5)  # lundi
    synthetic: List[dict] = []
    for i in range(150):
        day = base + _dt.timedelta(days=i)
        if day.weekday() >= 5:
            continue
        pnl = rng.gauss(2.0, 25.0)
        synthetic.append({"pnl": pnl, "date": day.isoformat(), "r": pnl / 30.0})

    result = compute_benchmarks(synthetic, initial_balance=10000.0, seed=42, bootstrap_iter=300)
    assert result["n_trades"] == len(synthetic)
    assert result["sharpe_annualized"] is not None
    assert result["daily_observations"] >= len(synthetic)
    assert math.isfinite(result["sqn"])
    assert "t_stat_mean_pnl" in result and "sharpe_annualized" in result
    print(json.dumps({
        "selftest": "OK",
        "note": "données synthétiques, aucune valeur de backtest réelle",
    }, indent=2))
    return 0


def main(argv: Optional[List[str]] = None) -> int:
    parser = argparse.ArgumentParser(description="Benchmarks statistiques HYBRID AURELIS")
    parser.add_argument("input", nargs="?", help="Fichier JSON : liste de trades {pnl, date, r?}")
    parser.add_argument("--balance", type=float, default=10000.0, help="Solde de référence (défaut 10000)")
    parser.add_argument("--min-sample", type=int, default=DEFAULT_MIN_SAMPLE)
    parser.add_argument("--seed", type=int, default=None, help="Graine bootstrap (reproductibilité)")
    parser.add_argument("--bootstrap-iter", type=int, default=DEFAULT_BOOTSTRAP_ITER)
    parser.add_argument("--no-fill-weekdays", action="store_true",
                        help="Ne pas compter les jours ouvrés sans trade comme 0")
    parser.add_argument("--selftest", action="store_true")
    args = parser.parse_args(argv)

    if args.selftest:
        return _selftest()
    if not args.input:
        parser.error("fichier d'entrée requis (ou --selftest)")

    with open(args.input, "r", encoding="utf-8") as fh:
        trades = json.load(fh)
    if not isinstance(trades, list):
        print(json.dumps({"error": "input_must_be_list"}))
        return 2

    result = compute_benchmarks(
        trades,
        initial_balance=args.balance,
        min_sample=args.min_sample,
        seed=args.seed,
        bootstrap_iter=args.bootstrap_iter,
        fill_weekdays=not args.no_fill_weekdays,
    )
    print(json.dumps(result, indent=2, ensure_ascii=False))
    return 0


if __name__ == "__main__":
    sys.exit(main())
