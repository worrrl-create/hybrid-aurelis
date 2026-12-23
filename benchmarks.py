"""Évaluation statistique des séries PnL contre les benchmarks V25–V28."""
from __future__ import annotations

import json
import math
from pathlib import Path
from typing import Dict, List

DEFAULT_BENCHMARK_PATH = Path(__file__).resolve().parent.parent / "data" / "benchmarks_v25_v28.json"


def load_benchmarks(path: Path | None = None) -> List[Dict[str, object]]:
    target = path or DEFAULT_BENCHMARK_PATH
    raw = json.loads(target.read_text(encoding="utf-8"))
    return list(raw["benchmarks"])


def compute_stats(pnl_series: List[float]) -> Dict[str, float]:
    if not pnl_series:
        return {"trades": 0.0, "win_rate": 0.0, "profit_factor": 0.0, "max_dd_usd": 0.0, "sharpe": 0.0, "total_pnl": 0.0}
    wins = [x for x in pnl_series if x > 0]
    losses = [abs(x) for x in pnl_series if x < 0]
    gross_win = sum(wins)
    gross_loss = sum(losses)
    pf = gross_win / gross_loss if gross_loss > 0 else (9.99 if gross_win > 0 else 0.0)
    win_rate = len(wins) / len(pnl_series)

    eq = 0.0
    hwm = 0.0
    max_dd = 0.0
    for x in pnl_series:
        eq += x
        hwm = max(hwm, eq)
        max_dd = max(max_dd, hwm - eq)

    mean = sum(pnl_series) / len(pnl_series)
    var = sum((x - mean) ** 2 for x in pnl_series) / max(1, len(pnl_series) - 1)
    std = math.sqrt(var)
    sharpe = (mean / std) * math.sqrt(len(pnl_series)) if std > 1e-9 else 0.0

    return {
        "trades": float(len(pnl_series)),
        "win_rate": round(win_rate, 4),
        "profit_factor": round(pf, 3),
        "max_dd_usd": round(max_dd, 2),
        "sharpe": round(sharpe, 3),
        "total_pnl": round(eq, 2),
    }
