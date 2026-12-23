"""HYBRID AURELIS V6.2.3 — Moteur quantitatif (Monte Carlo 10k, surface de Kelly, HWM)."""
from __future__ import annotations

import math
from typing import Dict, List
import numpy as np


def compute_hwm_metrics(equity_curve: List[float], daily_loss_cap: float = 140.0, total_dd_limit: float = 750.0) -> Dict[str, float]:
    """Calcule le High Water Mark (HWM) et la marge de sécurité Prop Firm."""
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
    rr_ratio: float = 1.65,
    risk_usd: float = 30.0,
    trades: int = 120,
    iterations: int = 10000,
    starting_equity: float = 10000.0,
    dd_limit: float = 750.0,
    seed: int = 42,
) -> Dict[str, object]:
    """Simulation vectorisée Monte Carlo (10 000 itérations par défaut)."""
    if not (0.01 <= win_rate <= 0.99):
        raise ValueError("win_rate doit être compris entre 0.01 et 0.99")
    if rr_ratio <= 0 or risk_usd <= 0 or trades <= 0 or iterations <= 0:
        raise ValueError("Les paramètres numériques doivent être strictement positifs")

    rng = np.random.default_rng(seed)
    wins = rng.random((iterations, trades)) < win_rate
    pnl = np.where(wins, risk_usd * rr_ratio, -risk_usd)
    curves = starting_equity + np.cumsum(pnl, axis=1)
    curves_with_start = np.concatenate([np.full((iterations, 1), starting_equity), curves], axis=1)

    running_max = np.maximum.accumulate(curves_with_start, axis=1)
    drawdowns = running_max - curves_with_start
    max_dd = np.max(drawdowns, axis=1)
    final_equity = curves[:, -1]

    ruin_prob = float(np.mean(max_dd >= dd_limit)) * 100.0
    p5, p25, p50, p75, p95 = [float(x) for x in np.percentile(final_equity, [5, 25, 50, 75, 95])]

    # 5 trajectoires représentatives sous-échantillonnées pour affichage frontend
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
        "prob_breach_dd_pct": round(ruin_prob, 2),
        "dd_limit": round(dd_limit, 2),
        "sample_paths": sample_paths,
    }


def compute_kelly_surface(
    win_rates: List[float] | None = None,
    rr_ratios: List[float] | None = None,
) -> Dict[str, object]:
    """Calcule la fraction de Kelly complète et le quart-Kelly (recommandé Prop Firm)."""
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
