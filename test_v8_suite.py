"""Tests unitaires — HYBRID AURELIS V8 Liquid Glass."""
from __future__ import annotations

import ast
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from ai_engine.contracts import MarketSnapshot
from ai_engine.modules import (
    BuyModule,
    ExecutionModule,
    PerformanceSupervisorModule,
    PositionModule,
    PredictiveModule,
    RiskGovernorModule,
    SellModule,
)


class TestAurelisV8(unittest.TestCase):
    def test_bridge_read_only_ast(self) -> None:
        banned = {"order_" + "send", "order_" + "check", "positions_" + "close"}
        for py in (ROOT / "bridge").rglob("*.py"):
            tree = ast.parse(py.read_text(encoding="utf-8"))
            for node in ast.walk(tree):
                if isinstance(node, ast.Attribute):
                    self.assertNotIn(node.attr, banned, f"Appel interdit dans {py}")

    def test_ai_pipeline_and_risk_governor(self) -> None:
        snap = MarketSnapshot(
            symbol="XAUUSD", price=2650.0, atr_14=5.5, vwap=2642.0,
            ema_100=2638.0, ema_200=2620.0, donchian_high_24=2652.0,
            donchian_low_24=2630.0, bb_squeeze_ratio=0.90,
            news_pause_active=False, hour_paris=9, minute_paris=30,
            timestamp_iso="2026-12-23T09:30:00+01:00",
        )
        pred = PredictiveModule().predict(snap)
        self.assertEqual(pred.directional_bias, "BUY")
        prop = BuyModule().evaluate(snap, pred)
        self.assertIsNotNone(prop)
        assert prop is not None
        self.assertIsNone(SellModule().evaluate(snap, pred))
        ev = ExecutionModule().validate(snap, prop, 0.25)
        self.assertTrue(ev.approved)
        plan = PositionModule().size(snap, prop, 100.0)
        self.assertGreaterEqual(plan.estimated_lots, 0.01)

        rg = RiskGovernorModule()
        self.assertTrue(rg.govern(prop, 120.0, 40.0, False).allowed)
        self.assertFalse(rg.govern(prop, 120.0, 40.0, True).allowed)
        self.assertTrue(rg.govern(prop, 750.0, 0.0, False).kill_switch_triggered)
        self.assertTrue(rg.govern(prop, 0.0, 140.0, False).kill_switch_triggered)

    def test_supervisor_benchmarks_v25_v28(self) -> None:
        pnl = [49.5, -30.0, 52.1, 44.0, -29.8, 61.3, 47.2, -28.5, 58.0, 51.4, 64.5, 53.0]
        rep = PerformanceSupervisorModule().audit(pnl)
        self.assertIn("V25", rep.benchmark_status)
        self.assertIn("V28", rep.benchmark_status)
        self.assertTrue(rep.benchmark_status["V25"])
        self.assertEqual(rep.best_benchmark_passed, "V28")


if __name__ == "__main__":
    unittest.main()
