"""Simulation Monte Carlo rapide pour courbes d'équité XAUUSD."""
import random

def run_monte_carlo(balance: float = 10000.0, risk_usd: float = 30.0, win_rate: float = 0.54, rr: float = 1.6,
                    trades: int = 100, iterations: int = 1000, seed: int = 42) -> dict:
    rng = random.Random(seed)
    finals = []
    max_dds = []
    for _ in range(iterations):
        eq = balance
        peak = balance
        max_dd = 0.0
        for _ in range(trades):
            if rng.random() < win_rate:
                eq += risk_usd * rr
            else:
                eq -= risk_usd
            if eq > peak:
                peak = eq
            dd = peak - eq
            if dd > max_dd:
                max_dd = dd
        finals.append(eq)
        max_dds.append(max_dd)
    finals.sort()
    max_dds.sort()
    return {
        "iterations": iterations,
        "median_equity": round(finals[len(finals) // 2], 2),
        "p05_equity": round(finals[int(len(finals) * 0.05)], 2),
        "p95_equity": round(finals[int(len(finals) * 0.95)], 2),
        "p95_max_dd": round(max_dds[int(len(max_dds) * 0.95)], 2),
    }
