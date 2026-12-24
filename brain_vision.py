"""HYBRID AURELIS V6.2.3 — Moteur quantitatif (Monte Carlo, surface de Kelly, HWM).

Sous-lot 1B :
- seed=None par défaut : chaque appel tire un nouveau Monte Carlo. La graine utilisée est renvoyée
  (seed_used) pour pouvoir reproduire un résultat précis.
- Valeurs par défaut issues de aurelis_master_config.json (account).
- Probabilité de breach calculée sur le drawdown intra-trajectoire (HWM), pas seulement sur l'équité finale.
"""
from __future__ import annotations

import secrets
from typing import Dict, List, Optional

import numpy as np

from aurelis_config import account_settings

DEFAULT_RR_RATIO = 1.65  # paramètre de simulation, non confirmé par un backtest


def compute_hwm_metrics(
    equity_curve: List[float],
    daily_loss_cap: Optional[float] = None,
    total_dd_limit: Optional[float] = None,
) -> Dict[str, float]:
    """Calcule le High Water Mark (HWM) et la marge restante avant la limite Prop Firm."""
    acc = account_settings()
    daily_loss_cap = acc["daily_loss_cap_usd"] if daily_loss_cap is None else daily_loss_cap
    total_dd_limit = acc["hwm_max_usd"] if total_dd_limit is None else total_dd_limit

    if not equity_curve:
        return {
            "equity": 0.0,
            "hwm": 0.0,
            "drawdown": 0.0,
            "dd_used_pct": 0.0,
            "dd_remaining": total_dd_limit,
            "daily_loss_cap": daily_loss_cap,
        }
    arr = np.asarray(equity_curve, dtype=float)
    hwm = float(np.max(arr))
    equity = float(arr[-1])
    drawdown = max(0.0, hwm - equity)
    dd_used_pct = (drawdown / total_dd_limit * 100.0) if total_dd_limit > 0 else 0.0
    return {
        "equity": round(equity, 2),
        "hwm": round(hwm, 2),
        "drawdown": round(drawdown, 2),
        "dd_used_pct": round(dd_used_pct, 2),
        "dd_remaining": round(max(0.0, total_dd_limit - drawdown), 2),
        "daily_loss_cap": round(daily_loss_cap, 2),
    }


def run_monte_carlo(
    win_rate: float = 0.54,
    rr_ratio: float = DEFAULT_RR_RATIO,
    risk_usd: Optional[float] = None,
    trades: int = 120,
    iterations: int = 10000,
    starting_equity: Optional[float] = None,
    dd_limit: Optional[float] = None,
    seed: Optional[int] = None,
) -> Dict[str, object]:
    """
    Simulation vectorisée. seed=None : nouveau tirage à chaque appel (seed_used renvoyée).
    Le résultat n'est PAS une preuve de performance : il dépend des paramètres saisis.
    """
    acc = account_settings()
    risk_usd = acc["risk_per_trade_usd"] if risk_usd is None else risk_usd
    starting_equity = acc["reference_balance_usd"] if starting_equity is None else starting_equity
    dd_limit = acc["hwm_max_usd"] if dd_limit is None else dd_limit

    if not (0.01 <= win_rate <= 0.99):
        raise ValueError("win_rate doit être compris entre 0.01 et 0.99")
    if rr_ratio <= 0 or risk_usd <= 0 or trades <= 0 or iterations <= 0:
        raise ValueError("Les paramètres numériques doivent être strictement positifs")

    seed_used = secrets.randbits(32) if seed is None else int(seed)
    rng = np.random.default_rng(seed_used)
    wins = rng.random((iterations, trades)) < win_rate
    pnl = np.where(wins, risk_usd * rr_ratio, -risk_usd)
    curves = starting_equity + np.cumsum(pnl, axis=1)
    curves_with_start = np.concatenate([np.full((iterations, 1), starting_equity), curves], axis=1)

    running_max = np.maximum.accumulate(curves_with_start, axis=1)
    drawdowns = running_max - curves_with_start
    max_dd = np.max(drawdowns, axis=1)
    final_equity = curves[:, -1]

    breach_prob = float(np.mean(max_dd >= dd_limit)) * 100.0
    p5, p25, p50, p75, p95 = [float(x) for x in np.percentile(final_equity, [5, 25, 50, 75, 95])]

    step = max(1, trades // 40)
    sample_idx = np.argsort(final_equity)[[int(iterations * q) for q in (0.05, 0.25, 0.50, 0.75, 0.95)]]
    sample_paths = np.round(curves_with_start[sample_idx, ::step], 2).tolist()

    return {
        "iterations": iterations,
        "trades": trades,
        "win_rate": round(win_rate, 4),
        "rr_ratio": round(rr_ratio, 4),
        "risk_usd": round(risk_usd, 2),
        "expectancy_usd": round(risk_usd * (win_rate * rr_ratio - (1.0 - win_rate)), 2),
        "percentiles": {
            "p5": round(p5, 2),
            "p25": round(p25, 2),
            "p50": round(p50, 2),
            "p75": round(p75, 2),
            "p95": round(p95, 2),
        },
        "max_dd_p95": round(float(np.percentile(max_dd, 95)), 2),
        "max_dd_median": round(float(np.median(max_dd)), 2),
        "prob_breach_dd_pct": round(breach_prob, 2),
        "dd_limit": round(dd_limit, 2),
        "seed_used": seed_used,
        "sample_paths": sample_paths,
    }


def compute_kelly_surface(
    win_rates: Optional[List[float]] = None,
    rr_ratios: Optional[List[float]] = None,
) -> Dict[str, object]:
    """Fraction de Kelly complète et quart-Kelly (grille indicative, pas une recommandation)."""
    w_grid = win_rates or [0.40, 0.45, 0.50, 0.55, 0.60, 0.65]
    r_grid = rr_ratios or [1.0, 1.25, 1.5, 1.75, 2.0, 2.5]

    matrix_full: List[List[float]] = []
    matrix_quarter: List[List[float]] = []
    for w in w_grid:
        row_full = []
        row_q = []
        for r in r_grid:
            k = w - (1.0 - w) / r
            k_clamped = max(0.0, min(1.0, k))
            row_full.append(round(k_clamped * 100.0, 2))
            row_q.append(round(k_clamped * 25.0, 2))
        matrix_full.append(row_full)
        matrix_quarter.append(row_q)

    return {
        "win_rates": w_grid,
        "rr_ratios": r_grid,
        "kelly_full_pct": matrix_full,
        "kelly_quarter_pct": matrix_quarter,
    }
