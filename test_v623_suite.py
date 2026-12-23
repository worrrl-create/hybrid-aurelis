"""Suite de tests unitaires — HYBRID AURELIS V6.2.3."""
from __future__ import annotations

import os
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
PC_DIR = ROOT / "PC"
sys.path.insert(0, str(PC_DIR))

os.environ["AURELIS_SIM_MODE"] = "true"
os.environ["AURELIS_READ_ONLY"] = "true"

import brain_vision
import guardian
from mt5_engine import ReadOnlyMT5Engine


class TestAurelisV623(unittest.TestCase):
    def test_guardian_read_only_clean(self) -> None:
        violations = guardian.scan_python_read_only(PC_DIR)
        self.assertEqual(violations, {}, f"Violations détectées: {violations}")

    def test_monte_carlo_10k(self) -> None:
        res = brain_vision.run_monte_carlo(iterations=10000, trades=100, risk_usd=30.0, seed=7)
        self.assertEqual(res["iterations"], 10000)
        self.assertLessEqual(res["percentiles"]["p5"], res["percentiles"]["p50"])
        self.assertLessEqual(res["percentiles"]["p50"], res["percentiles"]["p95"])
        self.assertGreaterEqual(res["prob_breach_dd_pct"], 0.0)
        self.assertLessEqual(res["prob_breach_dd_pct"], 100.0)

    def test_kelly_surface(self) -> None:
        k = brain_vision.compute_kelly_surface()
        self.assertEqual(len(k["kelly_quarter_pct"]), len(k["win_rates"]))
        # Pour W=0.60, RR=2.0 -> Kelly = 0.6 - 0.4/2 = 0.40 -> quart = 10.0%
        self.assertAlmostEqual(k["kelly_quarter_pct"][4][4], 10.0, places=2)

    def test_hwm_metrics(self) -> None:
        m = brain_vision.compute_hwm_metrics([10000, 10300, 10150], daily_loss_cap=140.0, total_dd_limit=750.0)
        self.assertEqual(m["hwm"], 10300.0)
        self.assertEqual(m["drawdown"], 150.0)
        self.assertAlmostEqual(m["dd_used_pct"], 20.0, places=2)
        self.assertEqual(m["dd_remaining"], 600.0)

    def test_engine_simulation_snapshot_candles_history(self) -> None:
        eng = ReadOnlyMT5Engine()
        snap = eng.get_snapshot("XAUUSD.x")
        self.assertTrue(snap["read_only"])
        self.assertEqual(snap["account"]["dd_limit_usd"], 750.0)
        self.assertEqual(snap["account"]["daily_loss_cap_usd"], 140.0)
        self.assertIn("GMT+1", snap["session"]["timezone"])
        candles = eng.get_candles("XAUUSD.x", "M15", 50)
        self.assertEqual(len(candles["candles"]), 50)
        hist = eng.get_history(5)
        self.assertEqual(len(hist["trades"]), 5)


if __name__ == "__main__":
    unittest.main()
